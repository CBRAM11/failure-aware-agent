"""LLM access, kept behind one tiny interface.

    llm.chat(messages, tools=None, purpose="act") -> {"content", "tool_calls", "usage"}

`messages` are plain dicts ({"role": "system"|"user"|"assistant"|"tool", ...}) so the
rest of the code never depends on a specific provider. Providers:
    gemini   - Google Gemini via langchain-google-genai (free tier, needs GOOGLE_API_KEY)
    groq     - Groq via langchain-groq (free tier, needs GROQ_API_KEY)
    scripted - a rule-based fake for smoke tests; no key, no network, NOT for experiments
"""
from __future__ import annotations

import json
import os
import re
import time

REQUEST_TIMEOUT = float(os.getenv("FAA_TIMEOUT", 90))   # seconds per LLM request
DEBUG = os.getenv("FAA_DEBUG", "0") == "1"
NO_TOOLS_REMINDER = ("Tools are not available for this reply. Do not call any tool. "
                     "Answer directly in plain text (only the JSON object, if one was asked for).")
DEFAULT_MODELS = {"gemini": "gemini-3.8-flash", "groq": "openai/gpt-oss-120b"}


def parse_json(text: str) -> dict:
    """Pull the first JSON object out of an LLM reply (models love code fences)."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}


class LangChainLLM:
    def __init__(self, provider: str, model: str | None = None, min_interval: float | None = None):
        self.provider = provider
        self.model = model or os.getenv("FAA_MODEL") or DEFAULT_MODELS[provider]
        if provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI
            # max_retries=0: we handle retries ourselves (visibly) instead of the library retrying silently.
            self.chat_model = ChatGoogleGenerativeAI(model=self.model, temperature=0,
                                                     timeout=REQUEST_TIMEOUT, max_retries=0)
            default_gap = 6.0   # free tier ~10 requests/minute
        elif provider == "groq":
            from langchain_groq import ChatGroq
            self.chat_model = ChatGroq(model=self.model, temperature=0,
                                       timeout=REQUEST_TIMEOUT, max_retries=0)
            default_gap = 2.5
        else:
            raise ValueError(f"unknown provider {provider}")
        self.min_interval = float(os.getenv("FAA_MIN_INTERVAL", min_interval or default_gap))
        self._last = 0.0
        self.calls = 0
        self.tokens_in = 0
        self.tokens_out = 0

    @staticmethod
    def _recover_tool_use_failed(e, tools):
        """Make sense of a reply Groq rejected because it called a tool not in the request.

        Returns ("answer", json_text) when the model wrapped its answer in a made-up tool (e.g. "json"),
        ("hidden", name) when it called one of the agent's real tools that is not offered right now
        (e.g. read_file after the read-only cap), or None if the reply can't be parsed."""
        from .tools import ALL_TOOLS
        body = getattr(e, "body", None)
        err = body.get("error", body) if isinstance(body, dict) else {}
        gen = err.get("failed_generation") if isinstance(err, dict) else None
        if not isinstance(gen, str):
            return None
        try:
            call = json.loads(gen)
        except json.JSONDecodeError:
            return None
        offered = {t["function"]["name"] for t in tools}
        if not isinstance(call, dict) or call.get("name") in offered:
            return None
        if call.get("name") in ALL_TOOLS:
            return ("hidden", call["name"])
        if isinstance(call.get("arguments"), dict):
            return ("answer", json.dumps(call["arguments"]))
        return None

    @staticmethod
    def _to_lc(messages):
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
        out = []
        for m in messages:
            r = m["role"]
            if r == "system":
                out.append(SystemMessage(m["content"]))
            elif r == "user":
                out.append(HumanMessage(m["content"]))
            elif r == "assistant":
                out.append(AIMessage(m.get("content") or "", tool_calls=[
                    {"name": c["name"], "args": c["args"], "id": c["id"]} for c in m.get("tool_calls", [])]))
            elif r == "tool":
                out.append(ToolMessage(m["content"], tool_call_id=m["tool_call_id"]))
        return out

    def chat(self, messages, tools=None, purpose="act"):
        model = self.chat_model.bind_tools(tools) if tools else self.chat_model
        for attempt in range(6):
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            t0 = time.time()
            if DEBUG:
                print(f"      [llm] {purpose} call -> {self.model} ...", flush=True)
            try:
                resp = model.invoke(self._to_lc(messages))
                if DEBUG:
                    print(f"      [llm] answered in {time.time() - t0:.1f}s", flush=True)
                break
            except Exception as e:
                msg = str(e)
                if tools and "tool_use_failed" in msg:
                    # Groq rejects a reply that calls a tool not in the request (gpt-oss sometimes
                    # wraps its final JSON answer in a made-up tool like "json"). Recover the answer.
                    recovered = self._recover_tool_use_failed(e, tools)
                    if recovered and recovered[0] == "answer":
                        print(f"      [llm] model called an unknown tool; using its arguments as the answer",
                              flush=True)
                        self.calls += 1
                        return {"content": recovered[1], "tool_calls": []}
                    if recovered and recovered[0] == "hidden" and attempt < 5:
                        # A real tool that is not offered right now: say which tools are, and ask again.
                        names = ", ".join(t["function"]["name"] for t in tools)
                        print(f"      [llm] model called {recovered[1]}, which is not offered now -> asking again",
                              flush=True)
                        messages = list(messages) + [{"role": "user", "content":
                                    f"The tool '{recovered[1]}' is not available now. Use one of: {names}."}]
                        continue
                    if attempt < 5:
                        print("      [llm] invalid tool call -> retrying without tools", flush=True)
                        model, tools = self.chat_model, None
                        continue
                elif "tool_use_failed" in msg and attempt < 5:
                    # No tools were offered, but the model called one anyway (Groq: "Tool choice is none,
                    # but model called a tool"). Ask again with an explicit reminder.
                    print("      [llm] model called a tool although none were offered -> asking again", flush=True)
                    messages = list(messages) + [{"role": "user", "content": NO_TOOLS_REMINDER}]
                    continue
                if "tool_use_failed" in msg:
                    # Still calling unavailable tools after every retry: treat it as "no usable reply"
                    # (no tool calls, empty text). The act step then ends the attempt and the verifier
                    # checks as usual, instead of the whole task crashing on a provider 400.
                    print("      [llm] model kept calling unavailable tools -> giving up on this reply", flush=True)
                    self.calls += 1
                    return {"content": "", "tool_calls": []}
                # Include the exception type and any status code: some errors (e.g. timeouts)
                # have an empty message, which used to slip past the keyword check below.
                status = getattr(e, "status_code", None) or getattr(e, "code", None)
                low = f"{type(e).__name__} {status} {msg}".lower()
                if "limit: 0" in low or "per day" in low or "perday" in low:
                    raise RuntimeError(f"Daily free-tier quota used up for {self.model}: {msg[:300]}") from e
                transient = any(s in low for s in ("429", "rate", "quota", "exhausted", "503", "500",
                                                   "502", "504", "overloaded", "unavailable", "timeout",
                                                   "timed out", "deadline", "connection", "disconnect"))
                if transient and attempt < 5:
                    pause = 10 * (attempt + 1)
                    print(f"      [llm] {type(e).__name__}: {msg[:120]} -> waiting {pause}s "
                          f"(retry {attempt + 1}/5)", flush=True)
                    time.sleep(pause)
                    continue
                raise
        self.calls += 1
        usage = getattr(resp, "usage_metadata", None) or {}
        self.tokens_in += usage.get("input_tokens", 0)
        self.tokens_out += usage.get("output_tokens", 0)
        content = resp.content
        if isinstance(content, list):  # Gemini can return a list of parts
            content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
        calls = [{"id": c.get("id") or f"call_{i}", "name": c["name"], "args": c.get("args", {})}
                 for i, c in enumerate(getattr(resp, "tool_calls", []) or [])]
        return {"content": content or "", "tool_calls": calls}


class ScriptedLLM:
    """Rule-based stand-in for an LLM, used ONLY to smoke-test the pipeline offline.

    It knows the benchmark's failure types, so its numbers mean nothing scientifically.
    It does show that tools, memory, retrieval and the graph all work end to end.
    """
    provider, model = "scripted", "rules"

    def __init__(self):
        self.calls = self.tokens_in = self.tokens_out = 0
        self._n = 0
        self._pending = None  # requirements.txt edit waiting for the read_file result

    def _call(self, name, **args):
        self._n += 1
        return {"content": "", "tool_calls": [{"id": f"s{self._n}", "name": name, "args": args}]}

    def chat(self, messages, tools=None, purpose="act"):
        self.calls += 1
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        if purpose == "diagnose":
            return {"content": json.dumps(self._diagnose(last_user)), "tool_calls": []}
        if purpose == "learn":
            return {"content": json.dumps({"category": "", "root_cause": "see failure",
                                           "fix": "repeat the fix that worked",
                                           "applies_when": "same failure", "not_when": "different context"}),
                    "tool_calls": []}
        if purpose == "reflect":
            return {"content": "Reflection: apply the fix that matches the error.", "tool_calls": []}
        # act: one fix per turn, then stop and let the verifier check.
        if messages[-1]["role"] == "tool":
            if self._pending:  # we just read requirements.txt: write the edited version back
                edit, self._pending = self._pending, None
                return self._call("write_file", path="requirements.txt", content=edit(messages[-1]["content"]))
            return {"content": "Applied a fix; ready for verification.", "tool_calls": []}
        return self._act(last_user)

    def _edit_requirements(self, edit):
        # The verifier uses a fresh venv, so package fixes must go into requirements.txt.
        self._pending = edit
        return self._call("read_file", path="requirements.txt")

    @staticmethod
    def _diagnose(text):
        cat = "other"
        if "requires a different python" in text:
            cat = "python_version"
        elif "conflicting dependencies" in text:
            cat = "dependency_conflict"
        elif "subject_is_local': True" in text or '"subject_is_local": true' in text:
            cat = "local_shadowing" if "AttributeError" in text else "local_import"
        elif "no module named" in text or "no distribution" in text:
            cat = "missing_dependency"
        elif "has no attribute" in text or "cannot import name" in text:
            cat = "api_removed"
        elif "no such file" in text:
            cat = "missing_config"
        ids = re.findall(r"\[lesson (\w+)", text)
        return {"category": cat, "hypothesis": cat, "probe": "", "proposed_fix": cat,
                "use_lessons": ids, "reject_lessons": []}

    def _act(self, text):
        m = re.search(r"SUBJECT: (\S+)", text)
        subj = m.group(1) if m else ""
        cat = re.search(r"CATEGORY: (\S+)", text)
        cat = cat.group(1) if cat else ""
        if "requirements not installed yet" in text:
            return self._call("run_command", command="pip install -r requirements.txt")
        if cat == "missing_dependency":
            return self._edit_requirements(lambda req: req.rstrip("\n") + f"\n{subj}\n")
        if cat == "api_removed":
            def pin_old(req, subj=subj):
                keep = [ln for ln in req.splitlines()
                        if re.split(r"[<>=!~\[ ;]", ln.strip(), maxsplit=1)[0].lower() != subj.lower()]
                return "\n".join(keep + [f"{subj}<2"]) + "\n"
            return self._edit_requirements(pin_old)
        if cat == "local_shadowing":
            return self._call("rename_file", src=f"{subj}.py", dst=f"{subj}_helpers.py")
        if cat == "missing_config":
            name = subj.rsplit(".", 1)
            return self._call("run_command",
                              command=f"python -c \"import shutil; shutil.copy('{name[0]}.example.{name[1]}', '{subj}')\"")
        return {"content": "I am not sure how to fix this.", "tool_calls": []}


def make_llm(provider: str, model: str | None = None):
    if provider == "scripted":
        return ScriptedLLM()
    return LangChainLLM(provider, model)
