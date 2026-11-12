"""Read-only access to a results folder (default results/main) for the web UI.

Everything here only READS results/ and benchmark/ and calls existing project functions
(analyze.py statistics, faa.signature context checks). Nothing in faa/ is changed or re-implemented
except the small parsers that turn the recorded event log back into graph steps.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import textwrap
import threading
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import analyze as A  # noqa: E402
from faa.memory import INITIAL_CONFIDENCE, RETIRE_BELOW  # noqa: E402
from faa.signature import compute_context, extract_signature, load_wheel_index  # noqa: E402

RESULTS = ROOT / "results"
BENCH = ROOT / "benchmark"
SPLITS = ["train", "near", "trap", "far"]
# Display order: our method and its ablations first, then the baselines.
MODE_ORDER = ["full", "diag_only", "full_noctx", "full_nolifecycle", "full_nosig", "success_only",
              "freetext", "reflexion", "none"]
MODE_INFO = {
    "full": "Our method: diagnosis + structured lessons, signature retrieval, context check, confidence lifecycle.",
    "diag_only": "Ablation: full's diagnose and act steps, no memory at all.",
    "full_noctx": "Ablation: full with the context check off (lessons are never blocked).",
    "full_nolifecycle": "Ablation: full, but lesson confidence never changes and nothing retires.",
    "full_nosig": "Ablation: structured lessons retrieved by text similarity, no context check.",
    "success_only": "Baseline: remembers successful trajectories (ExpeL-style).",
    "freetext": "Baseline: free-text lessons retrieved by text similarity (ReasoningBank-style).",
    "reflexion": "Baseline: no cross-task memory, reflects on failures within a task.",
    "none": "Baseline: plain retry, no memory.",
}


def mode_key(m: str) -> tuple:
    return (MODE_ORDER.index(m) if m in MODE_ORDER else len(MODE_ORDER), m)


# ------------------------------------------------------------------------------------ tasks
@lru_cache(maxsize=1)
def tasks() -> list[dict]:
    p = BENCH / "tasks.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


def task_map() -> dict:
    return {t["id"]: t for t in tasks()}


@lru_cache(maxsize=1)
def wheel_index() -> dict:
    try:
        return load_wheel_index(BENCH / "wheelhouse")
    except Exception:  # noqa: BLE001 - benchmark not built: context checks are just skipped
        return {}


# ------------------------------------------------------------------------------- run cache
class Run:
    """All rows, memories and task orders of one results folder, reloaded when a file changes."""

    def __init__(self, path: Path):
        self.path = path
        self.stamp = self._stamp()
        all_rows = A.load(path)
        for r in all_rows:
            r.setdefault("seed", 0)
        self.all_rows = all_rows
        self.rows = [r for r in all_rows if r.get("success") is not None]
        self.memories = A.load_memories(path)
        self.orders = {}
        for f in path.glob("order_*_seed*.json"):
            m = re.match(r"order_(.+)_seed(\d+)\.json", f.name)
            if m:
                self.orders[(m.group(1), int(m.group(2)))] = json.loads(f.read_text(encoding="utf-8"))["order"]
        self.by_key = {(r["mode"], r["seed"], r["task"]): r for r in self.rows}
        self._history: dict = {}
        self._stats: dict = {}

    def _stamp(self):
        return tuple(sorted((f.name, f.stat().st_mtime_ns) for f in self.path.glob("*.json*")))

    @property
    def modes(self) -> list[str]:
        return sorted({r["mode"] for r in self.rows}, key=mode_key)

    def seeds(self, mode: str) -> list[int]:
        return sorted({r["seed"] for r in self.rows if r["mode"] == mode})

    def mode_rows(self, mode: str, seed: int | None = None) -> list[dict]:
        out = [r for r in self.rows if r["mode"] == mode and (seed is None or r["seed"] == seed)]
        return sorted(out, key=lambda r: (r["seed"], r.get("order", 0)))


_runs: dict[str, Run] = {}
_lock = threading.Lock()


def run_names() -> list[str]:
    if not RESULTS.is_dir():
        return []
    names = [p.name for p in RESULTS.iterdir() if p.is_dir() and any(p.glob("*.jsonl"))]
    return sorted(names, key=lambda n: (n != "main", n))


def get_run(name: str = "main") -> Run:
    path = RESULTS / name
    if not path.is_dir() or "/" in name or "\\" in name or name.startswith("."):
        raise KeyError(name)
    with _lock:
        run = _runs.get(name)
        if run is None or run.stamp != run._stamp():
            run = _runs[name] = Run(path)
        return run


# --------------------------------------------------------------------------- lesson history
CHANGE_RE = re.compile(
    r"^(?:fix attempt (?P<att>\d+)|task failed): (?P<id>[0-9a-f]{6}): (?P<out>helped|harmed|neutral) "
    r"\((?P<why>[^)]*)\)(?:,? (?:confidence stays (?P<stay>\d\.\d+)|(?P<a>\d\.\d+) -> (?P<b>\d\.\d+)))?"
    r"(?P<ret> \(retired\))?")


def parse_change(line: str) -> dict | None:
    m = CHANGE_RE.match(line)
    if not m:
        return None
    before = float(m["a"] or m["stay"] or "nan")
    after = float(m["b"] or m["stay"] or "nan")
    return {"lesson": m["id"], "outcome": m["out"], "why": m["why"], "attempt": int(m["att"]) if m["att"] else None,
            "task_failed": m["att"] is None, "before": before, "after": after, "retired": bool(m["ret"])}


def lesson_history(run: Run, mode: str, seed: int) -> dict:
    """Confidence of every lesson over the task order, rebuilt from the logged changes.

    Returns {"points": {lesson_id: [...]}, "before": {task_id: {lesson_id: confidence at task start}}}.
    A lesson is created at INITIAL_CONFIDENCE by the task named in its source_task (in the learn step,
    i.e. after that task's own score changes)."""
    key = (mode, seed)
    if key in run._history:
        return run._history[key]
    mem = run.memories.get(key, {})
    rows = run.mode_rows(mode, seed)
    created_by = defaultdict(list)
    for lid, l in mem.items():
        created_by[l.get("source_task")].append(lid)
    conf: dict[str, float] = {}
    retired: set = set()
    points: dict[str, list] = defaultdict(list)
    before: dict[str, dict] = {}
    for r in rows:
        before[r["task"]] = {lid: c for lid, c in conf.items() if lid not in retired}
        for line in r.get("confidence_changes") or []:
            ch = parse_change(line)
            if not ch:
                continue
            lid = ch["lesson"]
            after = ch["after"] if ch["after"] == ch["after"] else conf.get(lid, INITIAL_CONFIDENCE)
            conf[lid] = after
            if ch["retired"]:
                retired.add(lid)
            points[lid].append({"order": r.get("order"), "task": r["task"], "confidence": round(after, 3),
                                "event": ch["outcome"], "why": ch["why"], "retired": ch["retired"],
                                "task_failed": ch["task_failed"]})
        for lid in created_by.get(r["task"], []):
            if lid not in conf:
                conf[lid] = INITIAL_CONFIDENCE
                points[lid].insert(0, {"order": r.get("order"), "task": r["task"], "confidence": INITIAL_CONFIDENCE,
                                       "event": "created", "why": "stored by the learn step", "retired": False,
                                       "task_failed": False})
    out = {"points": dict(points), "before": before}
    run._history[key] = out
    return out


# ----------------------------------------------------------------------------- lesson view
def family_of_task(tid: str | None) -> str:
    return task_map().get(tid or "", {}).get("family", "unknown")


def lesson_view(l: dict, conf_now: float | None = None) -> dict:
    sig = l.get("signature") or {}
    return {
        "id": l["id"], "kind": l.get("kind"), "source_task": l.get("source_task"),
        "source_title": task_map().get(l.get("source_task") or "", {}).get("title", ""),
        "family": family_of_task(l.get("source_task")),
        "error_type": sig.get("error_type", ""), "pattern": sig.get("pattern", ""), "subject": sig.get("subject", ""),
        "context": sig.get("context", {}), "category": l.get("category", ""), "root_cause": l.get("root_cause", ""),
        "fix": l.get("fix", ""), "applies_when": l.get("applies_when", ""), "not_when": l.get("not_when", ""),
        "text": l.get("text", ""), "confidence": l.get("confidence"), "confidence_then": conf_now,
        "uses": l.get("uses", 0), "helped": l.get("helped", 0), "harmed": l.get("harmed", 0),
        "retired": l.get("retired", False),
    }


def task_context(task_id: str, message: str) -> dict:
    """Failure signature of a recorded failure message, with the repo facts the context check uses
    (computed on the task's original repo with the project's own compute_context)."""
    sig = extract_signature(message)
    repo = BENCH / "repos" / task_id
    if repo.is_dir() and wheel_index():
        sig.context = compute_context(sig, repo, wheel_index())
    return sig.to_dict() | {"key": sig.key}


def local_kind(repo: Path | None, subject: str) -> dict | None:
    """What the local thing named like the subject is: {'kind': 'file'|'folder', 'path': ...} (for captions)."""
    if not repo or not subject:
        return None
    name = subject.split(".")[0]
    for p in sorted(Path(repo).rglob(f"{name}*")):
        if p.is_file() and p.name == f"{name}.py":
            return {"kind": "file", "path": str(p.relative_to(repo)).replace("\\", "/")}
        if p.is_dir() and p.name == name:
            return {"kind": "folder", "path": str(p.relative_to(repo)).replace("\\", "/") + "/"}
    return None


def conflicts(lesson_ctx: dict, task_ctx: dict) -> list[dict]:
    return [{"fact": k, "lesson": v, "task": task_ctx[k]} for k, v in (lesson_ctx or {}).items()
            if k in task_ctx and task_ctx[k] != v]


# ------------------------------------------------------------------------------ event steps
NODE_HELP = {
    "verify": "Runs the demo in a freshly reset environment; pass = DEMO OK plus every expected output line.",
    "diagnose": "Builds the failure signature, retrieves matching lessons (context check blocks mismatches), "
                "then diagnoses the root cause.",
    "act": "The LLM proposes tool calls to fix the repo.",
    "tools": "Executes the tool call in the sandbox (read/write files, pip, python).",
    "reflect": "Reflexion baseline: writes a reflection on the failed attempt.",
    "learn": "After the task: stores a structured lesson (or free text), and penalises lessons used in a failed task.",
}


class StepBuilder:
    """Turns the agent's event log into a list of graph steps (one node activation each).

    Used for replays (recorded events) and for live runs (events as they stream in)."""

    def __init__(self, mode: str, task_id: str, lesson_lookup=None, history_before: dict | None = None):
        t = task_map().get(task_id)
        self.repo = BENCH / t["repo"] if t else None  # for "local file or folder" details of blocked lessons
        self.mode = mode
        self.task_id = task_id
        self.lookup = lesson_lookup or (lambda lid: None)
        self.before = history_before or {}
        self.steps: list[dict] = []
        self.attempt = 0
        self.first_signature: dict | None = None
        self.failed_checks = 0

    def _add(self, node: str, kind: str, text: str, **data) -> dict:
        step = {"i": len(self.steps), "node": node, "kind": kind, "text": text, "attempt": self.attempt,
                "retries": self.failed_checks, **data}
        self.steps.append(step)
        return step

    def lessons(self, ids: list[str], blocked: bool = False) -> list[dict]:
        out = []
        for lid in ids:
            l = self.lookup(lid)
            if not l:
                out.append({"id": lid, "missing": True})
                continue
            v = lesson_view(l, self.before.get(lid))
            if blocked and self.first_signature:
                v["conflicts"] = conflicts(v["context"], self.first_signature.get("context", {}))
                for c in v["conflicts"]:
                    if c["fact"] == "subject_is_local" and c["task"] is True:
                        c["local"] = local_kind(self.repo, self.first_signature.get("subject", ""))
            out.append(v)
        return out

    def feed(self, e: str, signature: dict | None = None) -> list[dict]:
        n0 = len(self.steps)
        if e.startswith("[verify] FAIL"):
            m = re.match(r"\[verify\] FAIL #(\d+): ?(.*)", e, re.S)
            msg = m.group(2) if m else e
            self.failed_checks = int(m.group(1)) if m else self.failed_checks + 1
            sig = signature or task_context(self.task_id, msg)
            if self.first_signature is None:
                self.first_signature = sig
            self._add("verify", "fail", msg, signature=sig, check=self.failed_checks)
        elif e.startswith("[verify] PASS"):
            self._add("verify", "pass", e[len("[verify] "):], check=self.failed_checks + 1)
        elif e.startswith("[memory]"):
            m = re.match(r"\[memory\] retrieved \[(.*?)\] blocked \[(.*?)\]", e)
            ids = lambda s: re.findall(r"'([^']+)'", s)  # noqa: E731
            ret, blk = (ids(m.group(1)), ids(m.group(2))) if m else ([], [])
            if self.mode in ("reflexion",) and self.attempt >= 1:
                self._add("reflect", "reflect", "Reflects on the failed attempt before the next one.")
            self.attempt += 1
            text = (f"{len(ret)} lesson(s) retrieved, {len(blk)} blocked" if (ret or blk)
                    else "no matching lessons" if self.mode not in ("none", "reflexion", "diag_only")
                    else "no cross-task memory in this mode")
            self._add("diagnose", "memory", text, retrieved=self.lessons(ret), blocked=self.lessons(blk, True))
        elif e.startswith("[probe]"):
            self._add("diagnose", "probe", e[len("[probe] "):])
        elif e.startswith("[diagnose]"):
            m = re.match(r"\[diagnose\] ([^:]*): ?(.*)", e, re.S)
            text = m.group(2) if m else e
            if len(text) >= 99:  # the agent logs at most 100 characters of the hypothesis
                text = text.rstrip() + "…"
            self._add("diagnose", "diagnosis", text, category=m.group(1) if m else "")
        elif e.startswith("[act-call]"):
            call = e[len("[act-call] "):]
            self._add("act", "call", call)
            self._add("tools", "exec", call)
        elif e.startswith("[act-skip]"):
            self._add("act", "skip", e[len("[act-skip] "):])
        elif e.startswith("[learn]"):
            m = re.match(r"\[learn\] stored lesson ([0-9a-f]+): ?(.*)", e, re.S)
            text = m.group(2) if m else e
            # The log keeps only ~100 characters of the lesson; show the full fix from memory when it is there.
            full = (self.lookup(m.group(1)) or {}) if m else {}
            full = full if isinstance(full, dict) else {}
            if full.get("fix"):
                text = full["fix"]
            elif m and len(text) >= 99:
                text = text.rstrip() + "…"
            self._add("learn", "stored", text, lesson=m.group(1) if m else None)
        else:
            self._add("act", "note", e)
        return self.steps[n0:]


def attach_outcomes(steps: list[dict], row: dict) -> None:
    """Add per-attempt diffs and lesson score changes to the verify step that checked each attempt."""
    diffs = {d["attempt"]: d for d in row.get("attempt_diffs") or []}
    changes = defaultdict(list)
    failed_changes = []
    for line in row.get("confidence_changes") or []:
        ch = parse_change(line)
        if ch and ch["task_failed"]:
            failed_changes.append(ch)
        elif ch:
            changes[ch["attempt"]].append(ch)
    att = 0
    for s in steps:
        if s["node"] == "diagnose" and s["kind"] == "memory":
            att = s["attempt"]
        if s["node"] == "verify" and att:
            # This check ends attempt `att` (fix attempt k follows failed check k).
            d = diffs.get(att)
            s["fix_attempt"] = att
            s["diff"] = d["diff"] if d else ""
            s["changes"] = changes.get(att, [])
    learn = [s for s in steps if s["node"] == "learn"]
    if failed_changes and learn:
        learn[-1]["changes"] = failed_changes


def replay(run: Run, mode: str, seed: int, task_id: str) -> dict:
    row = run.by_key.get((mode, seed, task_id))
    if row is None:
        raise KeyError(f"{mode}/{seed}/{task_id}")
    mem = run.memories.get((mode, seed), {})
    hist = lesson_history(run, mode, seed)
    sb = StepBuilder(mode, task_id, mem.get, hist["before"].get(task_id, {}))
    for e in row.get("events") or []:
        sb.feed(e)
    steps = sb.steps
    if not any(s["node"] == "learn" for s in steps):
        what = ("nothing to store in this mode" if mode in ("none", "reflexion", "diag_only")
                else "lesson stored" if row.get("stored") else "no new lesson")
        sb._add("learn", "end", what)
    attach_outcomes(steps, row)
    t = task_map().get(task_id, {})
    return {
        "task": t, "mode": mode, "seed": seed, "steps": steps,
        "result": {k: row.get(k) for k in ("success", "retries", "tool_calls", "llm_calls", "tokens", "tokens_in",
                                          "tokens_out", "seconds", "diagnoses", "diagnosis_correct", "retrieved",
                                          "blocked", "helped", "harmed", "neutral", "stored", "modified_demo",
                                          "code_fix", "code_files", "file_errors", "order", "memory_size",
                                          "final_diff", "llm")},
        "signature": sb.first_signature,
    }


# ---------------------------------------------------------------------------- memory view
def memory_view(run: Run, mode: str, seed: int) -> dict:
    mem = run.memories.get((mode, seed), {})
    hist = lesson_history(run, mode, seed)
    order = run.orders.get((mode, seed)) or [r["task"] for r in run.mode_rows(mode, seed)]
    lessons = [lesson_view(l) | {"history": hist["points"].get(l["id"], [])} for l in mem.values()]
    lessons.sort(key=lambda l: (l["history"][0]["order"] if l["history"] else 999, l["id"]))
    blocking = []
    for r in run.mode_rows(mode, seed):
        if not r.get("blocked"):
            continue
        first = next((e for e in r.get("events") or [] if e.startswith("[verify] FAIL")), "")
        msg = re.sub(r"^\[verify\] FAIL #\d+: ?", "", first)
        ctx = task_context(r["task"], msg) if msg else {}
        for lid in dict.fromkeys(r["blocked"]):
            l = mem.get(lid)
            lv = lesson_view(l) if l else {"id": lid, "family": "unknown", "context": {}}
            blocking.append({"task": r["task"], "task_title": task_map().get(r["task"], {}).get("title", ""),
                             "task_family": r["family"], "split": r["split"], "order": r.get("order"),
                             "lesson": lid, "lesson_family": lv.get("family"), "lesson_fix": lv.get("fix", ""),
                             "source_task": lv.get("source_task"), "conflicts": conflicts(lv.get("context", {}),
                                                                                          ctx.get("context", {})),
                             "success": r["success"]})
    return {"mode": mode, "seed": seed, "order": order, "lessons": lessons, "blocking": blocking,
            "families": sorted({t["family"] for t in tasks()}), "retire_below": RETIRE_BELOW,
            "initial_confidence": INITIAL_CONFIDENCE}


# ---------------------------------------------------------------------------------- stats
def _ci(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    lo, hi = A.boot_ci(xs)
    return {"mean": A.mean(xs), "lo": lo, "hi": hi, "n": len(xs)}


def seen_before_map(run: Run) -> dict:
    fam = {t["id"]: t["family"] for t in tasks()}
    out = {}
    for (m, s), order in run.orders.items():
        prev, d = set(), {}
        for tid in order:
            d[tid] = fam.get(tid) in prev
            prev.add(fam.get(tid))
        out[(m, s)] = d
    for r in run.rows:  # runs without an order file: use the rows' order
        key = (r["mode"], r["seed"])
        if key not in out:
            prev, d = set(), {}
            for x in run.mode_rows(*key):
                d[x["task"]] = x["family"] in prev
                prev.add(x["family"])
            out[key] = d
    return out


def stats(run: Run, ref: str = "full", price_in: float = 0.15, price_out: float = 0.60) -> dict:
    ck = (ref, price_in, price_out)
    if ck in run._stats:
        return run._stats[ck]
    rows, modes = run.rows, run.modes
    tok = A.tokens
    outcomes = []
    for m in modes:
        for s in SPLITS + ["ALL"]:
            g = [r for r in rows if r["mode"] == m and (s == "ALL" or r["split"] == s)]
            if g:
                outcomes.append({"mode": m, "split": s, "n": len(g),
                                 "success": _ci([float(r["success"]) for r in g]),
                                 "retries": _ci([r.get("retries") for r in g]),
                                 "tokens": A.mean([tok(r) for r in g])})
    with contextlib.redirect_stdout(io.StringIO()):
        traps = A.trap_analysis(rows, run.memories, A.task_families())
        paired_raw = A.paired_comparison(rows, ref=ref) if ref in modes else {}
    paired = [{"mode": m, "success": dict(zip(("mean", "lo", "hi"), paired_raw[(m, "success")])),
               "retries": dict(zip(("mean", "lo", "hi"), paired_raw[(m, "retries")]))}
              for m in modes if (m, "success") in paired_raw]
    seen = seen_before_map(run)
    first_seen = []
    for m in modes:
        for label, flag in (("first", False), ("seen_before", True)):
            g = [r for r in rows if r["mode"] == m and seen.get((m, r["seed"]), {}).get(r["task"]) == flag]
            if g:
                first_seen.append({"mode": m, "group": label, "n": len(g),
                                   "success": _ci([float(r["success"]) for r in g]),
                                   "retries": _ci([r.get("retries") for r in g])})
    cost = []
    for m in modes:
        g = [r for r in rows if r["mode"] == m and r.get("tokens_in") is not None]
        if not g:
            continue
        tin, tout = A.mean([r["tokens_in"] for r in g]), A.mean([r["tokens_out"] for r in g])
        per = (tin * price_in + tout * price_out) / 1e6
        cost.append({"mode": m, "n": len(g), "tokens": _ci([tok(r) for r in g]), "tokens_in": tin, "tokens_out": tout,
                     "llm_calls": A.mean([r.get("llm_calls") for r in g]), "seconds": A.mean([r.get("seconds") for r in g]),
                     "usd_per_task": per, "usd_total": per * len(g)})
    curve = []
    for m in modes:
        per_order = defaultdict(list)
        for r in rows:
            if r["mode"] == m:
                per_order[r.get("order", 0)].append(float(r["success"]))
        cum = []
        for x in sorted(per_order):
            cum += per_order[x]
            curve.append({"mode": m, "order": x, "cumulative": sum(cum) / len(cum),
                          "at": sum(per_order[x]) / len(per_order[x])})
    out = {"modes": modes, "ref": ref, "outcomes": outcomes,
           "traps": [{"mode": m, **traps[m]} for m in modes if m in traps],
           "paired": paired, "first_seen": first_seen, "cost": cost, "curve": curve,
           "prices": {"in": price_in, "out": price_out}}
    run._stats[ck] = out
    return out


def overview(run: Run) -> dict:
    s = stats(run)
    all_ = {o["mode"]: o for o in s["outcomes"] if o["split"] == "ALL"}
    cost = {c["mode"]: c for c in s["cost"]}
    summary = run.path / "SUMMARY.md"
    text = summary.read_text(encoding="utf-8") if summary.exists() else ""
    m = re.search(r"^## Three findings.*?\n(.*?)(?=^\*Caveats|^## |\Z)", text, re.S | re.M)
    # Each numbered finding, kept as markdown (its sub-bullets are indented 3 spaces in SUMMARY.md).
    findings = [textwrap.dedent("   " + f).strip() for f in re.split(r"\n\d+\.\s+", "\n" + m.group(1))
                if f.strip()] if m else []
    modes = [{"mode": mm, "info": MODE_INFO.get(mm, ""), "seeds": run.seeds(mm),
              "success": all_.get(mm, {}).get("success"), "retries": all_.get(mm, {}).get("retries"),
              "tokens": cost.get(mm, {}).get("tokens"), "usd_total": cost.get(mm, {}).get("usd_total")}
             for mm in run.modes]
    paired = {p["mode"]: p for p in s["paired"]}
    return {"run": run.path.name, "n_results": len(run.rows), "n_crashed": len(run.all_rows) - len(run.rows),
            "n_tasks": len(tasks()), "n_modes": len(run.modes), "modes": modes, "findings": findings,
            "total_tokens": sum(A.tokens(r) or 0 for r in run.rows),
            "total_usd": sum(c["usd_total"] for c in s["cost"]), "paired_full": paired,
            "has_summary": bool(text)}


# ------------------------------------------------------------------------------ guided story
def story(run: Run, mode: str = "full") -> dict | None:
    """Pick a guided story from the recorded runs of `mode`, checked against the data:

    1. learn: a task that is the FIRST of its failure family in that run's order, whose first diagnosis
       matches the true family, that was fixed and stored exactly one lesson L;
    2. reuse: the next later task of the same family that retrieved L and was fixed;
    3. trap: a later trap task that blocked L (context check) and was fixed.
    Runs are tried in order (Run 1 first) and, within a run, tasks in run order; the first full match wins.
    """
    for seed in run.seeds(mode):
        rows = sorted((r for r in run.mode_rows(mode, seed) if r.get("order") is not None), key=lambda r: r["order"])
        seen: set[str] = set()
        for x in rows:
            fam = x.get("family")
            first, _ = fam not in seen, seen.add(fam)
            stored = sorted(set(x.get("stored") or []))
            if not (first and x.get("success") and len(stored) == 1
                    and (x.get("diagnoses") or [None])[0] == fam):
                continue
            lesson = stored[0]
            later = [y for y in rows if y["order"] > x["order"] and y.get("success")]
            reuse = next((y for y in later if y.get("family") == fam and lesson in (y.get("retrieved") or [])), None)
            trap = next((y for y in later if y.get("split") == "trap" and lesson in (y.get("blocked") or [])), None)
            if not (reuse and trap):
                continue
            tm = task_map()
            steps = replay(run, mode, seed, trap["task"])["steps"]
            mem = next((s for s in steps if s["kind"] == "memory" and any(b["id"] == lesson for b in s.get("blocked", []))), None)
            blocked = next((b for b in (mem or {}).get("blocked", []) if b["id"] == lesson), {})
            info = lambda r: {"task": r["task"], "title": tm.get(r["task"], {}).get("title", ""),  # noqa: E731
                              "family": r.get("family"), "order": r["order"], "retries": r.get("retries"),
                              "split": r.get("split")}
            return {
                "mode": mode, "seed": seed, "lesson": lesson,
                "lesson_fix": (run.memories.get((mode, seed), {}).get(lesson) or {}).get("fix", ""),
                "learn": info(x) | {"diagnosis": (x.get("diagnoses") or [None])[0]},
                "reuse": info(reuse),
                "trap": info(trap) | {"conflicts": blocked.get("conflicts", []),
                                      "subject": (steps[0].get("signature") or {}).get("subject", "")},
            }
    return None
