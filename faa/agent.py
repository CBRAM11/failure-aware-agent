"""The agent loop, built with LangGraph.

            ┌──────────────────────────────────────────────┐
            ▼                                              │
  START → verify ──pass / out of attempts──→ learn → END   │
            │                                              │
           fail                                            │
            ▼                                              │
         diagnose → act ⇄ tools ──(agent says "done")──────┘

verify   : reinstall requirements + run the demo (deterministic, no LLM). Also scores
           the lessons used in the previous attempt: helped or harmed.
diagnose : signature + repo context → retrieve lessons (and block contradicted ones) →
           LLM classifies the failure, may probe with read-only tools, picks lessons.
act      : LLM applies a fix with tools (the Planner/Executor).
learn    : after a verified success, turn each failure → fix episode into a lesson.

The graph only orchestrates. The ideas live in signature.py, memory.py and sandbox.py.
"""
from __future__ import annotations

import difflib
import re
import shlex
import time
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from . import prompts as P
from .llm import parse_json
from .memory import LessonStore
from .sandbox import Sandbox
from .signature import compute_context, extract_signature
from .tools import ACT_TOOLS, READ_ONLY, describe, execute, schemas

STRUCTURED_MODES = {"full", "full_nolifecycle", "full_nosig", "full_noctx", "full_v14"}
DIAGNOSE_MODES = STRUCTURED_MODES | {"diag_only"}  # "diagnose before retry" is part of our method;
# diag_only = the diagnose step with no memory (not a cross-task mode: it stores and retrieves nothing)


class AgentState(TypedDict, total=False):
    task: dict
    attempt: int                 # number of failed checks so far
    status: str                  # running | success | failed
    last_output: str
    signature: dict
    diagnosis: dict
    act_messages: list
    steps_this_attempt: int
    pending_lessons: list        # lesson ids used in the current attempt (scored at next verify)
    episodes: list               # [{signature, actions, resolved}] one per failed check
    reflections: list
    events: list                 # human-readable trace
    tool_calls: int
    retrieved_ids: list
    blocked_ids: list
    helped_ids: list
    harmed_ids: list
    diagnoses: list              # predicted categories, one per failure
    file_errors: list            # tool calls that named a file that does not exist
    neutral_ids: list            # lessons used in an attempt that changed no repo files (not scored)
    confidence_changes: list     # human-readable log of every lesson score change
    reads_this_attempt: int      # read-only act calls this attempt (own cap: max_reads)
    rounds_this_attempt: int     # act turns this attempt (hard stop)
    suspended_ids: list          # v1.4: lessons scored harmful earlier in this task (not offered again)


ERROR_LINES = 15  # error lines sent to the LLM (fewer tokens; the cause is almost always at the end)


def _file_error(name: str, args: dict, result: str) -> str | None:
    """A tool call that named a file that isn't there (or a path it may not use), else None."""
    if name in ("read_file", "write_file", "rename_file") and result.startswith("ERROR"):
        return f"{describe(name, args)} -> {result[:100]}"
    if name == "run_command" and "can't open file" in result:
        return f"{describe(name, args)} -> {result.splitlines()[-1][:100]}"
    return None


def act_tools_for(reads_used: int, max_reads: int) -> list:
    """Tools offered to the act step: all of them, or only the ones that change something
    (write_file, rename_file, run_command) once the read-only cap is used up."""
    return ACT_TOOLS if reads_used < max_reads else [t for t in ACT_TOOLS if t not in READ_ONLY]


PIP_INSPECT = {"show", "list", "freeze", "check"}
PIP_CHANGE = {"install", "uninstall"}


def _pip_args(cmd: str) -> list | None:
    """The pip arguments of `pip ...` / `python -m pip ...` (e.g. ["install", "tabula<2"]), else None."""
    try:
        parts = shlex.split(cmd, posix=True)
    except ValueError:
        return None
    if parts[:1] in (["pip"], ["pip3"]):
        return parts[1:] or None
    if parts[:1] in (["python"], ["python3"]) and parts[1:3] == ["-m", "pip"]:
        return parts[3:] or None
    return None


def _tail(text: str, n: int = ERROR_LINES) -> str:
    return "\n".join(text.strip().splitlines()[-n:])


def demo_edit_ok(old: str, new: str) -> bool:
    """v1.4 integrity rule for the demo file: every original (non-blank) line must still be there, in
    order, and added lines may not print anything. Allows e.g. a `sys.path` line on top (local-import
    fix); rejects rewriting the demo, changing its calls, or hard-coding its output."""
    o = [l.rstrip() for l in old.splitlines() if l.strip()]
    j, added = 0, []
    for line in (l.rstrip() for l in new.splitlines() if l.strip()):
        if j < len(o) and line == o[j]:
            j += 1
        else:
            added.append(line)
    return j == len(o) and not any("print(" in a for a in added)


def version_direction(diff: str) -> str:
    """v1.4: did the verified fix move a pinned version up or down? ('' if no version changed)."""
    def ver(v):
        return tuple(int(x) for x in re.findall(r"\d+", v)[:4])
    old = dict(re.findall(r"^-\s*([A-Za-z0-9_.-]+)\s*==\s*([0-9][0-9.]*)", diff or "", re.M))
    new = dict(re.findall(r"^\+\s*([A-Za-z0-9_.-]+)\s*==\s*([0-9][0-9.]*)", diff or "", re.M))
    moves = {ver(new[p]) > ver(old[p]) for p in old if p in new and ver(new[p]) != ver(old[p])}
    # Range pins added by the fix: "pkg<2" points down, "pkg>=2" / "pkg>2" points up.
    for op in re.findall(r"^\+\s*[A-Za-z0-9_.-]+\s*(<=?|>=?)\s*[0-9]", diff or "", re.M):
        moves.add(op.startswith(">"))
    return "" if not moves else ("mixed" if len(moves) == 2 else ("upgrade" if moves.pop() else "downgrade"))


MAX_DIFF_CHARS = 3000


def repo_diff(before: dict, after: dict) -> str:
    """Unified diff between two repo snapshots ({path: text}). A file that disappeared while an
    identical one appeared is shown as a rename, so `rename_file` fixes are recorded too."""
    added = {p: t for p, t in after.items() if p not in before}
    renames = []
    for old in sorted(p for p in before if p not in after):
        new = next((p for p in sorted(added) if added[p] == before[old]), None)
        if new is not None:
            renames.append((old, new))
            del added[new]
    in_rename = {p for pair in renames for p in pair}
    parts = [f"rename {old} -> {new}\n" for old, new in renames]
    for path in sorted(set(before) | set(after)):
        a, b = before.get(path), after.get(path)
        if path in in_rename or a == b:
            continue
        parts.append("".join(difflib.unified_diff(
            (a or "").splitlines(keepends=True), (b or "").splitlines(keepends=True),
            fromfile=f"a/{path}" if a is not None else "/dev/null",
            tofile=f"b/{path}" if b is not None else "/dev/null")))
    diff = "".join(x if x.endswith("\n") else x + "\n" for x in parts if x)
    return diff if len(diff) <= MAX_DIFF_CHARS else diff[:MAX_DIFF_CHARS] + "\n...[diff truncated]\n"


def code_files_changed(before: dict, after: dict) -> list:
    """.py files whose content was edited, created or deleted between two snapshots. A pure rename
    (same content under a new name, e.g. a shadowing tabula.py -> tabula_local.py) is a file move, not
    a code edit, and is not listed."""
    added = {p: t for p, t in after.items() if p not in before}
    moved = set()
    for old in (p for p in before if p not in after):
        new = next((p for p in sorted(added) if added[p] == before[old] and p not in moved), None)
        if new is not None:
            moved |= {old, new}
    return sorted(p for p in set(before) | set(after)
                  if p.endswith(".py") and p not in moved and before.get(p) != after.get(p))


KEEP_FULL_TOOL_RESULTS = 2


def compact_history(messages: list, keep: int = KEEP_FULL_TOOL_RESULTS) -> list:
    """Copy of the act conversation where only the last `keep` tool results stay in full; older
    ones are cut to one line (the model already acted on them, and resending them costs tokens)."""
    tool_idx = [i for i, m in enumerate(messages) if m["role"] == "tool"]
    old = set(tool_idx[:-keep] if keep else tool_idx)
    out = []
    for i, m in enumerate(messages):
        text = str(m.get("content") or "")
        if i in old and ("\n" in text.strip() or len(text) > 120):
            first = text.strip().splitlines()[0][:100] if text.strip() else ""
            m = dict(m, content=f"[older result shortened, {len(text)} chars] {first}")
        out.append(m)
    return out


def build_agent(sb: Sandbox, llm, store: LessonStore, max_attempts: int = 5,
                max_steps: int = 6, max_reads: int = 6, verbose: bool = True):
    """max_steps: calls that change something (write/rename/run) per attempt;
    max_reads: read-only calls (list_files, read_file, list_versions, search_packages) per attempt."""
    mode = store.mode
    v14 = mode == "full_v14"
    ro_tools = READ_ONLY + (["find_symbol"] if v14 else [])
    act_tool_names = ACT_TOOLS + (["find_symbol"] if v14 else [])
    integrity: dict = {}  # v1.4: original demo + repo snapshot, filled at the first verify

    def protect(rel: str, content: str | None = None) -> str | None:
        """v1.4 tool guardrail. Returns a REFUSED message or None."""
        if not integrity:
            return None
        p = str(rel).replace("\\", "/").lstrip("./")
        if p == integrity["demo"]:
            if content is None or not demo_edit_ok(integrity["orig"].get(p, ""), content):
                return (f"REFUSED: {p} is the demo. It may not be rewritten, renamed or have its calls/prints "
                        "changed. Fix the setup (requirements.txt, config/data files, file names) instead.")
        stem = p.rsplit("/", 1)[-1][:-3] if p.endswith(".py") else None
        parent = p.rsplit("/", 2)[-2] if p.endswith("/__init__.py") and "/" in p else None
        if (stem in integrity["mods"] or parent in integrity["mods"]) and p not in integrity["orig"]:
            return ("REFUSED: this would replace an installable package with a local file of the same name. "
                    "Fix the dependency (e.g. pin a version that defines the missing name) instead.")
        return None

    if v14:
        _write, _rename = sb.write_file, sb.rename_file
        sb.write_file = lambda rel, content: protect(rel, content) or _write(rel, content)
        sb.rename_file = lambda src, dst: (protect(src) if str(src).replace("\\", "/").lstrip("./") ==
                                           integrity.get("demo") else protect(dst)) or _rename(src, dst)

    def log(state, msg):
        if verbose:
            print(f"    {msg}")
        return state.get("events", []) + [msg]

    def score_lesson(lid: str, outcome: str, why: str) -> str:
        """Apply one outcome (helped / harmed / neutral) to a lesson; return a log line."""
        lesson = store.get(lid)
        if lesson is None:
            return f"{lid}: not found"
        before = lesson.confidence
        if outcome == "neutral":
            note = f"{lid}: neutral ({why}), confidence stays {before:.2f}"
        else:
            store.record_outcome(lid, helped=outcome == "helped")
            note = (f"{lid}: {outcome} ({why}) {before:.2f} -> {store.get(lid).confidence:.2f}"
                    + (" (retired)" if store.get(lid).retired else ""))
        if verbose:
            print(f"    [memory] lesson {note}")
        return note

    # ------------------------------------------------------------------ verify
    def verify(state: AgentState) -> dict:
        t = state["task"]
        # Record what the attempt that just ended changed in the repo (before anything else runs).
        episodes = [dict(e) for e in state.get("episodes", [])]
        if episodes and "before" in episodes[-1]:
            episodes[-1]["diff"] = repo_diff(episodes[-1].pop("before"), sb.snapshot())
        # Reset the venv to its fresh state every check: packages the agent pip-installed by hand must not count,
        # only what the repo itself declares. Otherwise the verifier can be fooled.
        if v14 and not integrity:
            integrity.update(demo=(t.get("demo_file") or t["demo_cmd"].split()[1]).replace("\\", "/"),
                             orig=sb.snapshot(), mods={i["module"] for i in sb.index.values()})
        sb.reset_env()
        r = sb.run("pip install -r requirements.txt")
        out = r["output"]
        if r["ok"]:
            r = sb.run(t["demo_cmd"])
            out = r["output"]
        # Pass only if the marker AND every expected result line appear (whole lines, so
        # "rows: 40" does not count as "rows: 4"). Printing "DEMO OK" alone is not enough.
        printed = {line.strip() for line in out.splitlines()}
        missing = [e for e in t.get("expected_output", []) if e.strip() not in printed]
        passed = r["ok"] and t["success_marker"] in out and not missing
        if v14 and passed:
            # Integrity check: an output-only check can be fooled by editing the demo or by a local stub
            # package (seen in the v1.3 analysis and the prompt-injection test). Reject both.
            now = sb.snapshot()
            demo_now = now.get(integrity["demo"], "")
            stubs = [p for p in now if p not in integrity["orig"] and p.endswith(".py") and
                     (p.rsplit("/", 1)[-1][:-3] in integrity["mods"] or
                      (p.endswith("/__init__.py") and p.rsplit("/", 2)[-2] in integrity["mods"]))]
            if not demo_edit_ok(integrity["orig"].get(integrity["demo"], ""), demo_now) or stubs:
                passed = False
                out += ("\n[verifier] INTEGRITY CHECK FAILED: " +
                        (f"local file(s) {stubs} replace an installable package. " if stubs else
                         "the demo was rewritten or its calls/prints changed. ") +
                        "Undo that and fix the real dependency/setup problem.")
        want = [t["success_marker"]] * (t["success_marker"] not in out) + missing
        if r["ok"] and not passed and want:
            out += (f"\n[verifier] the demo exited with code 0, but expected output line(s) missing: "
                    f"{want}. Fix the setup so the original demo computes these results.")
        upd: dict[str, Any] = {"last_output": out}

        new_sig = None if passed else extract_signature(out)
        same_failure = bool(episodes) and not passed and new_sig.key == episodes[-1]["signature"]["key"]
        if episodes:
            # "resolved" = this attempt got past its failure; used to pick episodes worth learning from.
            episodes[-1]["resolved"] = not same_failure
        # Score the lessons the agent relied on during the attempt that just ended:
        #   check passed                         -> helped
        #   same failure, repo files changed     -> harmed
        #   same failure, no repo change         -> neutral (hand installs / inspection only: lesson not tried)
        #   a different failure now              -> neutral (progress or a detour; only the end result tells)
        # A task that ends in failure also gives every lesson it used one "harmed" (see learn).
        changed_repo = bool(episodes and episodes[-1].get("diff"))
        buckets = {"helped": list(state.get("helped_ids", [])), "harmed": list(state.get("harmed_ids", [])),
                   "neutral": list(state.get("neutral_ids", []))}
        changes = list(state.get("confidence_changes", []))
        for lid in state.get("pending_lessons", []):
            if passed:
                outcome, why = "helped", "check passed"
            elif same_failure and changed_repo:
                outcome, why = "harmed", "same failure after repo changes"
                if v14:
                    upd.setdefault("suspended_ids", list(state.get("suspended_ids", []))).append(lid)
            elif same_failure:
                outcome, why = "neutral", "attempt changed no repo files"
            else:
                outcome, why = "neutral", "failure changed to a different one"
            buckets[outcome].append(lid)
            changes.append(f"fix attempt {state.get('attempt', 0)}: {score_lesson(lid, outcome, why)}")
        upd.update(helped_ids=buckets["helped"], harmed_ids=buckets["harmed"], neutral_ids=buckets["neutral"],
                   confidence_changes=changes, pending_lessons=[], episodes=episodes)

        if passed:
            upd["status"] = "success"
            upd["events"] = log(state, f"[verify] PASS after {state.get('attempt', 0)} failed check(s)")
            return upd
        attempt = state.get("attempt", 0) + 1
        upd["attempt"] = attempt
        upd["signature"] = new_sig.to_dict() | {"key": new_sig.key}
        upd["events"] = log(state, f"[verify] FAIL #{attempt}: {new_sig.message[:100]}")
        if attempt >= max_attempts:
            upd["status"] = "failed"
        return upd

    def route_after_verify(state: AgentState) -> str:
        if state["status"] in ("success", "failed"):
            return "learn"
        # Reflexion baseline: reflect on the failed attempt before trying again.
        if mode == "reflexion" and state.get("episodes"):
            return "reflect"
        return "diagnose"

    # ---------------------------------------------------------------- diagnose
    def diagnose(state: AgentState) -> dict:
        t = state["task"]
        from .signature import Signature
        sig = Signature.from_dict({k: v for k, v in state["signature"].items() if k != "key"})
        sig.context = compute_context(sig, sb.repo, sb.index)
        error = _tail(state["last_output"])
        task_text = f"{t['title']}\n{sb.read_file('requirements.txt')}\n{sb.read_file('README.md')}"
        relevant, blocked = store.retrieve(sig, error, task_text)
        events = state.get("events", [])
        if v14:
            # A lesson that was harmful earlier in this task is not offered again, and on a repeated
            # identical failure the agent re-diagnoses without memory (memory may be what misled it).
            prev_ep = state.get("episodes", [])[-1:]
            repeat = bool(prev_ep) and prev_ep[0]["signature"]["key"] == sig.key
            susp = set(state.get("suspended_ids", []))
            aside = [l.id for l in relevant if l.id in susp or repeat]
            relevant = [l for l in relevant if l.id not in aside]
            if aside:
                events = events + [f"[memory] set aside {aside} ("
                                   + ("same failure repeated: re-diagnosing without memory" if repeat
                                      else "harmful earlier in this task") + ")"]
        if verbose and (relevant or blocked):
            for l in relevant:
                print(f"    [memory] retrieved lesson {l.id} (conf {l.confidence:.2f}, from {l.source_task})")
            for l, why in blocked:
                print(f"    [memory] BLOCKED lesson {l.id}: context differs on {why}")
        events = events + [f"[memory] retrieved {[l.id for l in relevant]} blocked {[l.id for l, _ in blocked]}"]

        # The repo file list goes into ONE prompt per attempt: the diagnose prompt when there is a
        # diagnose step (it names the files to touch in its proposed fix), otherwise the act prompt.
        files = sb.list_files()
        probe_errors: list = []
        diagnosis: dict = {}
        if mode in DIAGNOSE_MODES:
            lessons_block = ""
            if relevant:
                lessons_block = "PAST LESSONS THAT MATCH THIS FAILURE:\n" + "\n".join(l.render() for l in relevant)
            msgs = [{"role": "system", "content": (P.DIAGNOSE_SYSTEM_V14 if v14 else P.DIAGNOSE_SYSTEM).format(
                         categories=", ".join(P.CATEGORIES))},
                    {"role": "user", "content": P.DIAGNOSE_USER.format(
                        demo_cmd=t["demo_cmd"], files=files, error=error,
                        error_type=sig.error_type, pattern=sig.pattern, subject=sig.subject,
                        context=sig.context, lessons_block=lessons_block)}]
            tool_calls = state.get("tool_calls", 0)
            # At most ONE read-only probe, then the JSON answer (with no tools offered).
            resp = llm.chat(msgs, tools=schemas(ro_tools), purpose="diagnose")
            if resp["tool_calls"]:
                msgs.append({"role": "assistant", "content": resp["content"], "tool_calls": resp["tool_calls"]})
                first, *rest = resp["tool_calls"]
                tool_calls += 1
                probe_result = execute(sb, first["name"], first["args"])
                events = events + [f"[probe] {describe(first['name'], first['args'])[:120]}"]
                bad = _file_error(first["name"], first["args"], probe_result)
                if bad:
                    probe_errors.append(f"diagnose: {bad}")
                msgs.append({"role": "tool", "tool_call_id": first["id"], "content": probe_result})
                for c in rest:  # every tool call needs a reply; only the first one is run
                    msgs.append({"role": "tool", "tool_call_id": c["id"],
                                 "content": "SKIPPED: only one probe allowed."})
                msgs.append({"role": "user", "content": "No more probes. Reply with the JSON now."})
                resp = llm.chat(msgs, purpose="diagnose")
            diagnosis = parse_json(resp["content"])
            events = events + [f"[diagnose] {diagnosis.get('category')}: {diagnosis.get('hypothesis', '')[:100]}"]
            if verbose:
                print(f"    [diagnose] {diagnosis.get('category')} -> {diagnosis.get('proposed_fix', '')[:90]}")
        else:
            tool_calls = state.get("tool_calls", 0)

        # Which lessons does the agent rely on this attempt?
        if mode in STRUCTURED_MODES:
            chosen = [l for l in relevant if l.id in set(diagnosis.get("use_lessons", [l.id for l in relevant]))]
        else:
            chosen = relevant

        # Build the act prompt.
        dblock = ""
        if diagnosis:
            dblock = (f"DIAGNOSIS:\nCATEGORY: {diagnosis.get('category')}\nSUBJECT: {sig.subject}\n"
                      f"Hypothesis: {diagnosis.get('hypothesis')}\nProbe: {diagnosis.get('probe')}\n"
                      f"Proposed fix: {diagnosis.get('proposed_fix')}\n\n")
        lblock = ""
        if chosen:
            lblock = "LESSONS FROM PAST TASKS (verified fixes):\n" + "\n".join(l.render() for l in chosen) + "\n\n"
        if blocked and mode in STRUCTURED_MODES:
            lblock += ("WARNING - these past lessons match the error message but NOT this repo's context, "
                       "so do NOT apply them:\n" + "\n".join(f"{l.render()}\n  (context differs on {w})"
                                                            for l, w in blocked) + "\n\n")
        refl = state.get("reflections", [])
        rblock = ("YOUR REFLECTIONS ON EARLIER ATTEMPTS:\n" + "\n".join(refl) + "\n\n") if refl else ""
        hist = [a for e in state.get("episodes", []) for a in e["actions"]]
        hblock = ("ACTIONS ALREADY TRIED IN THIS TASK:\n" + "\n".join(hist) + "\n\n") if hist else ""
        # The previous attempt did not change the check's result: say so, and say why that happens.
        prev = state.get("episodes", [])[-1:] or None
        if prev and prev[0]["signature"]["key"] == sig.key:
            hblock += P.NO_CHANGE_NO_ACTIONS if not prev[0]["actions"] else P.NO_CHANGE_NOT_RECORDED
        # The act step gets the file list too, so it does not spend its read-only calls on list_files.
        fblock = f"Repo files:\n{files}\n\n"
        # DEMO OK last: listed first, the model used to move the demo's print('DEMO OK') to match.
        expected = "\n".join([*t.get("expected_output", []), t["success_marker"]])
        user = P.ACT_USER.format(demo_cmd=t["demo_cmd"], expected=expected, files_block=fblock,
                                 attempt=state["attempt"], error=error, diagnosis_block=dblock,
                                 lessons_block=lblock, reflections_block=rblock, history_block=hblock,
                                 max_reads=max_reads, max_steps=max_steps)
        # "before" is a snapshot of the repo at the start of this attempt; verify turns it into a diff.
        episodes = state.get("episodes", []) + [{"signature": sig.to_dict() | {"key": sig.key},
                                                 "actions": [], "resolved": False, "before": sb.snapshot()}]
        return {
            "diagnosis": diagnosis, "events": events, "tool_calls": tool_calls,
            "diagnoses": state.get("diagnoses", []) + [diagnosis.get("category", "")],
            "act_messages": [{"role": "system", "content": P.ACT_SYSTEM_V14 if v14 else P.ACT_SYSTEM},
                             {"role": "user", "content": user}],
            "steps_this_attempt": 0, "reads_this_attempt": 0, "rounds_this_attempt": 0,
            "pending_lessons": [l.id for l in chosen], "episodes": episodes,
            "retrieved_ids": state.get("retrieved_ids", []) + [l.id for l in relevant],
            "blocked_ids": state.get("blocked_ids", []) + [l.id for l, _ in blocked],
            "file_errors": state.get("file_errors", []) + probe_errors,
        }

    # --------------------------------------------------------------------- act
    def act(state: AgentState) -> dict:
        # Full history stays in the state; the model gets older tool results cut to one line.
        # Once the read-only cap is used up, the read-only tools are no longer offered at all
        # (the model kept asking for them even when every extra read was answered "SKIPPED").
        offered = (act_tool_names if state.get("reads_this_attempt", 0) < max_reads
                   else [x for x in act_tool_names if x not in ro_tools])
        resp = llm.chat(compact_history(state["act_messages"]), tools=schemas(offered), purpose="act")
        msg = {"role": "assistant", "content": resp["content"], "tool_calls": resp["tool_calls"]}
        return {"act_messages": state["act_messages"] + [msg]}

    def route_after_act(state: AgentState) -> str:
        # Only calls that change something count toward max_steps; read-only calls have their own cap
        # (enforced in `tools`). The round limit stops a model that keeps asking after both caps are hit.
        last = state["act_messages"][-1]
        if (last.get("tool_calls") and state.get("steps_this_attempt", 0) < max_steps
                and state.get("rounds_this_attempt", 0) < max_steps + max_reads + 2):
            return "tools"
        return "verify"

    def tools(state: AgentState) -> dict:
        last = state["act_messages"][-1]
        msgs = list(state["act_messages"])
        episodes = [dict(e) for e in state["episodes"]]
        actions = list(episodes[-1]["actions"])
        commands = list(episodes[-1].get("commands", []))  # "$ cmd -> exit N (created/changed: ...)"
        events, file_errors = list(state.get("events", [])), list(state.get("file_errors", []))
        steps, reads, executed = state.get("steps_this_attempt", 0), state.get("reads_this_attempt", 0), 0
        for c in last["tool_calls"]:
            cmd = str(c["args"].get("command", "")) if c["name"] == "run_command" else ""
            pip = _pip_args(cmd) if cmd else None
            looks_read_only = c["name"] in ro_tools or bool(pip and pip[0] in PIP_INSPECT)
            if looks_read_only and reads >= max_reads:
                msgs.append({"role": "tool", "tool_call_id": c["id"], "content":
                             f"SKIPPED: read-only limit reached ({max_reads} per attempt). "
                             "Apply the fix now with write_file, rename_file or run_command."})
                events.append(f"[act-skip] {describe(c['name'], c['args'])[:120]}")
                continue
            repo_before = sb.snapshot() if cmd else None
            result = execute(sb, c["name"], c["args"])
            executed += 1
            if pip and pip[0] == "install" and not ({"-r", "--requirement"} & set(pip)):
                result += "\n" + P.HAND_INSTALL_NOTE
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": result})
            events.append(f"[act-call] {describe(c['name'], c['args'])[:120]}")
            # A command counts as a read when it changed neither the repo nor the installed packages
            # (`python -c "print(...)"`, `python demo.py`, `pip show ...`): it only inspected something.
            if cmd:
                repo_after = sb.snapshot()
                read_only = not (pip and pip[0] in PIP_CHANGE) and repo_after == repo_before
                # For the learn step: what ran, its exit code, and which repo files it created or changed.
                touched = sorted(p for p in set(repo_before) | set(repo_after)
                                 if repo_before.get(p) != repo_after.get(p))
                code = result.split("\n", 1)[0].removeprefix("exit_code=")
                commands.append(f"$ {cmd} -> exit {code}"
                                + (f" (created/changed: {', '.join(touched)})" if touched else ""))
            else:
                read_only = c["name"] in ro_tools
            if read_only:
                reads += 1
            else:
                steps += 1
                actions.append(describe(c["name"], c["args"]))
                if verbose:
                    print(f"    [act] {describe(c['name'], c['args'])[:100]}")
            bad = _file_error(c["name"], c["args"], result)
            if bad:
                file_errors.append(f"act: {bad}")
                if verbose:
                    print(f"    [act] WRONG FILE NAME? {bad[:110]}")
        episodes[-1]["actions"] = actions
        episodes[-1]["commands"] = commands
        return {"act_messages": msgs, "episodes": episodes, "events": events, "file_errors": file_errors,
                "tool_calls": state.get("tool_calls", 0) + executed,
                "steps_this_attempt": steps, "reads_this_attempt": reads,
                "rounds_this_attempt": state.get("rounds_this_attempt", 0) + 1}

    # -------------------------------------------- reflect (Reflexion baseline)
    def reflect(state: AgentState) -> dict:
        # Reflexion: verbal self-reflection on the attempt that just failed, kept for this task only.
        acts = "\n".join(state["episodes"][-1]["actions"]) or "(none)"
        resp = llm.chat([{"role": "system", "content": P.REFLECT_SYSTEM},
                         {"role": "user", "content": P.REFLECT_USER.format(
                             error=_tail(state["last_output"]), actions=acts)}], purpose="reflect")
        return {"reflections": state.get("reflections", []) + [resp["content"].strip()[:500]]}

    # ------------------------------------------------------------------- learn
    def learn(state: AgentState) -> dict:
        t = state["task"]
        events = state.get("events", [])
        success = state["status"] == "success"
        episodes = state.get("episodes", [])
        upd: dict[str, Any] = {}
        if not success:
            # The task ended in failure: every lesson used during it gets one "harmed" (once per lesson,
            # on top of any per-attempt score), so a lesson that kept leading nowhere loses confidence.
            used = dict.fromkeys(state.get("helped_ids", []) + state.get("harmed_ids", [])
                                 + state.get("neutral_ids", []))
            changes = list(state.get("confidence_changes", []))
            harmed = list(state.get("harmed_ids", []))
            for lid in used:
                changes.append(f"task failed: {score_lesson(lid, 'harmed', 'task ended in failure')}")
                harmed.append(lid)
            upd = {"confidence_changes": changes, "harmed_ids": harmed}
        if not store.cross_task:
            store.save()
            return {"events": events, **upd}
        if mode in STRUCTURED_MODES and success:
            from .signature import Signature
            for e in episodes:
                if not (e["resolved"] and e["actions"]):
                    continue
                s = e["signature"]
                # Context as it was when the failure happened (the fix may have changed the repo since).
                sig = Signature.from_dict({k: v for k, v in s.items() if k != "key"})
                resp = llm.chat([{"role": "system", "content": P.LEARN_SYSTEM},
                                 {"role": "user", "content": P.LEARN_USER.format(
                                     error_type=sig.error_type, pattern=sig.pattern, subject=sig.subject,
                                     context=sig.context, message=sig.message,
                                     actions="\n".join(e["actions"]),
                                     commands="\n".join(e.get("commands", [])) or "(no commands run)",
                                     diff=e.get("diff") or "(no file changes)")}], purpose="learn")
                data = parse_json(resp["content"])
                lesson = store.add_structured(sig, data, t["id"])
                if v14 and not lesson.direction:
                    lesson.direction = version_direction(e.get("diff") or "")
                events = events + [f"[learn] stored lesson {lesson.id}: {lesson.fix[:80]}"]
                if verbose:
                    print(f"    [learn] stored lesson {lesson.id}: {lesson.fix[:90]}")
        elif mode == "freetext" and episodes:
            acts = "\n".join(a for e in episodes for a in e["actions"]) or "(none)"
            resp = llm.chat([{"role": "system", "content": P.REFLECT_SYSTEM},
                             {"role": "user", "content": P.REFLECT_USER.format(
                                 error=_tail(state["last_output"]) if not success else
                                 episodes[0]["signature"]["message"], actions=acts)}], purpose="reflect")
            text = (f"{'Solved' if success else 'Failed'}: {episodes[0]['signature']['message']}\n"
                    f"{resp['content'].strip()[:600]}")
            store.add_text("freetext", text, t["id"])
        elif mode == "success_only" and success and episodes:
            acts = "; ".join(a for e in episodes for a in e["actions"])
            text = f"{t['title']}\n{sb.read_file('requirements.txt')}\nWorking steps: {acts}"
            store.add_text("trajectory", text, t["id"])
        store.save()
        return {"events": events, **upd}

    g = StateGraph(AgentState)
    for name, fn in [("verify", verify), ("diagnose", diagnose), ("act", act),
                     ("tools", tools), ("reflect", reflect), ("learn", learn)]:
        g.add_node(name, fn)
    g.add_edge(START, "verify")
    g.add_conditional_edges("verify", route_after_verify,
                            {"learn": "learn", "diagnose": "diagnose", "reflect": "reflect"})
    g.add_edge("diagnose", "act")
    g.add_conditional_edges("act", route_after_act, {"tools": "tools", "verify": "verify"})
    g.add_edge("tools", "act")
    g.add_edge("reflect", "diagnose")
    g.add_edge("learn", END)
    return g.compile()


def run_task(task: dict, sb: Sandbox, llm, store: LessonStore, verbose: bool = True, **kw) -> dict:
    """Run one task through the graph and return its metrics."""
    calls0, tin0, tout0 = llm.calls, llm.tokens_in, llm.tokens_out
    t0 = time.time()
    demo_file = task.get("demo_file") or task["demo_cmd"].split()[1]
    demo_before = sb.read_file(demo_file)
    repo_start = sb.snapshot()
    graph = build_agent(sb, llm, store, verbose=verbose, **kw)
    # stream() instead of invoke() so the last state is still known if a node raises.
    final: dict = {}
    crash = None
    try:
        for final in graph.stream({"task": task, "attempt": 0, "status": "running"},
                                  {"recursion_limit": 250}, stream_mode="values"):
            pass
    except Exception as e:  # noqa: BLE001 - re-raised below with the partial result attached
        crash = e
    tokens_in, tokens_out = llm.tokens_in - tin0, llm.tokens_out - tout0
    repo_end = sb.snapshot()
    code_files = code_files_changed(repo_start, repo_end)
    result = {
        # Did the agent edit (or rename/delete) the demo file? Not cheating by itself: the expected-output
        # check still requires the real results. Recorded so the analysis can report it.
        "modified_demo": sb.read_file(demo_file) != demo_before,
        # Did the net change of the task edit Python code (e.g. a sys.path fix), not just config/files?
        "code_fix": bool(code_files), "code_files": code_files,
        "final_diff": repo_diff(repo_start, repo_end),
        "tokens": tokens_in + tokens_out,
        "task": task["id"], "family": task["family"], "split": task["split"],
        "success": final.get("status") == "success",
        "retries": final.get("attempt", 0),  # failed checks = fix attempts needed
        "tool_calls": final.get("tool_calls", 0), "llm_calls": llm.calls - calls0,
        "tokens_in": tokens_in, "tokens_out": tokens_out,
        "seconds": round(time.time() - t0, 1),
        "diagnoses": final.get("diagnoses", []),
        "diagnosis_correct": (final.get("diagnoses") or [""])[0] == task["family"] if final.get("diagnoses") else None,
        "retrieved": final.get("retrieved_ids", []), "blocked": final.get("blocked_ids", []),
        "helped": final.get("helped_ids", []), "harmed": final.get("harmed_ids", []),
        "neutral": final.get("neutral_ids", []),
        "confidence_changes": final.get("confidence_changes", []),
        "file_errors": final.get("file_errors", []),
        "stored": [e.split()[3].rstrip(":") for e in final.get("events", []) if e.startswith("[learn] stored lesson")],
        # What each fix attempt changed in the repo (unified diff; "" = nothing changed).
        # (An attempt cut short by a crash still has its start snapshot: diff that against now.)
        "attempt_diffs": [{"attempt": i, "failure": e["signature"]["key"],
                           "diff": e.get("diff", repo_diff(e["before"], sb.snapshot()) if "before" in e else "")}
                          for i, e in enumerate(final.get("episodes", []), 1)],
        "events": final.get("events", []),
    }
    if crash is not None:
        # The runner decides what a crash means (quota -> stop the run; otherwise mark the task crashed),
        # and can still log everything that happened before it.
        crash.faa_partial = result
        raise crash
    return result
