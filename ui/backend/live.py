"""Live runs: one task with the real agent, streamed node by node.

The agent is built with the project's own faa.agent.build_agent and driven with
graph.stream(stream_mode="updates") in a background thread. Every node update is turned into UI
messages (the same step format as replays) that the SSE endpoint forwards to the browser.
Memory starts empty, or as a COPY of a recorded memory file, so results/ is never written.
"""
from __future__ import annotations

import shutil
import tempfile
import threading
import time
import traceback
import uuid
from dataclasses import asdict
from pathlib import Path

from . import data as D

ROOT = D.ROOT
BENCH = D.BENCH
_jobs: dict[str, "LiveJob"] = {}
_run_lock = threading.Lock()  # one live run at a time (each builds its own venv)


class LiveJob:
    def __init__(self, task_id: str, mode: str, provider: str, memory: str | None, model: str | None):
        self.id = uuid.uuid4().hex[:10]
        self.task_id, self.mode, self.provider, self.memory, self.model = task_id, mode, provider, memory, model
        self.messages: list[dict] = []
        self.done = False
        self.cancelled = False
        self.started = time.time()
        self.cond = threading.Condition()

    def emit(self, msg: dict):
        with self.cond:
            msg["seq"] = len(self.messages)
            msg["t"] = round(time.time() - self.started, 2)
            self.messages.append(msg)
            self.cond.notify_all()

    def info(self) -> dict:
        return {"id": self.id, "task": self.task_id, "mode": self.mode, "provider": self.provider,
                "memory": self.memory, "done": self.done, "messages": len(self.messages)}


def busy() -> LiveJob | None:
    return next((j for j in _jobs.values() if not j.done), None)


def start(task_id: str, mode: str, provider: str = "groq", memory: str | None = None,
          model: str | None = None) -> LiveJob:
    from faa.memory import MODES
    if find_task(task_id) is None:
        raise ValueError(f"unknown task {task_id}")
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode}")
    if provider not in ("groq", "gemini", "scripted"):
        raise ValueError(f"unknown provider {provider}")
    if busy():
        raise RuntimeError("a live run is already in progress")
    job = LiveJob(task_id, mode, provider, memory, model)
    _jobs[job.id] = job
    threading.Thread(target=_run, args=(job,), daemon=True).start()
    return job


def find_task(task_id: str) -> dict | None:
    """A benchmark task, or a custom task built in the UI (benchmark/custom, not part of the evaluation)."""
    from . import custom
    return D.task_map().get(task_id) or custom.get(task_id)


def get(job_id: str) -> LiveJob | None:
    return _jobs.get(job_id)


def _memory_source(spec: str | None) -> Path | None:
    """'<run>/<mode>/<seed>' -> results/<run>/memory_<mode>_seed<seed>.json (copied, never written)."""
    if not spec:
        return None
    run, mode, seed = spec.split("/")
    p = D.RESULTS / run / f"memory_{mode}_seed{int(seed)}.json"
    if not p.is_file() or ".." in spec:
        raise ValueError(f"no memory file for {spec}")
    return p


def _run(job: LiveJob):
    with _run_lock:
        tmp = Path(tempfile.mkdtemp(prefix="faa-ui-"))
        try:
            _drive(job, tmp)
        except Exception as e:  # noqa: BLE001 - reported to the browser
            job.emit({"type": "error", "error": f"{type(e).__name__}: {e}",
                      "trace": traceback.format_exc()[-2000:]})
        finally:
            sb = getattr(job, "sb", None)
            if sb is not None:
                try:
                    sb.cleanup()
                except Exception:  # noqa: BLE001
                    pass
            shutil.rmtree(tmp, ignore_errors=True)
            job.done = True
            job.emit({"type": "done"})


def _drive(job: LiveJob, tmp: Path):
    import run_experiment  # existing helpers: .env loading
    from faa.agent import build_agent, repo_diff
    from faa.llm import make_llm
    from faa.memory import LessonStore
    from faa.sandbox import Sandbox
    from faa.signature import Signature, compute_context

    run_experiment.load_env()
    task = find_task(job.task_id)
    mem_path = tmp / "memory.json"
    src = _memory_source(job.memory)
    if src:
        shutil.copy(src, mem_path)
    store = LessonStore(mem_path, mode=job.mode)
    job.emit({"type": "status", "text": f"building sandbox for {task['id']} ...",
              "lessons_in_memory": len(store.active)})
    sb = Sandbox(BENCH / task["repo"], ROOT / ".work" / f"ui-{job.id}", BENCH / "wheelhouse")
    job.sb = sb  # cleaned up by _run
    llm = make_llm(job.provider, job.model)
    job.emit({"type": "start", "task": task, "mode": job.mode, "llm": f"{llm.provider}:{llm.model}",
              "lessons_in_memory": len(store.active)})
    graph = build_agent(sb, llm, store, verbose=False)
    lookup = lambda lid: asdict(store.get(lid)) if store.get(lid) else None  # noqa: E731
    builder = D.StepBuilder(job.mode, task["id"], lookup, {l.id: l.confidence for l in store.active})
    builder.repo = sb.repo  # the sandbox copy (custom tasks are not in tasks.json)
    repo_start = sb.snapshot()
    n_events = n_changes = 0
    final: dict = {}
    t0 = time.time()
    calls0, tin0, tout0 = llm.calls, llm.tokens_in, llm.tokens_out
    for chunk in graph.stream({"task": task, "attempt": 0, "status": "running"}, {"recursion_limit": 250},
                              stream_mode="updates"):
        if job.cancelled:
            job.emit({"type": "status", "text": "stopped by the user"})
            break
        for node, upd in chunk.items():
            upd = upd or {}
            final.update(upd)
            job.emit({"type": "node", "node": node, "tokens": (llm.tokens_in - tin0) + (llm.tokens_out - tout0),
                      "llm_calls": llm.calls - calls0})
            sig = upd.get("signature")
            if sig:  # live context: the facts of the sandbox repo right now
                s = Signature.from_dict({k: v for k, v in sig.items() if k != "key"})
                s.context = compute_context(s, sb.repo, sb.index)
                sig = s.to_dict() | {"key": s.key}
            new_changes = []
            if "confidence_changes" in upd:
                new_changes = [c for c in (D.parse_change(x) for x in upd["confidence_changes"][n_changes:]) if c]
                n_changes = len(upd["confidence_changes"])
            evs = upd.get("events")
            new = evs[n_events:] if evs is not None else []
            if evs is not None:
                n_events = len(evs)
            for e in new:
                for step in builder.feed(e, signature=sig if e.startswith("[verify] FAIL") else None):
                    if step["node"] == "verify" and builder.attempt:
                        eps = upd.get("episodes") or []
                        att = builder.attempt
                        step["fix_attempt"] = att
                        step["diff"] = eps[att - 1].get("diff", "") if len(eps) >= att else ""
                        step["changes"] = [c for c in new_changes if not c["task_failed"]]
                    if step["node"] == "learn":
                        step["changes"] = [c for c in new_changes if c["task_failed"]]
                    job.emit({"type": "step", "step": step})
            if node == "learn" and not any(s["node"] == "learn" for s in builder.steps):
                step = builder._add("learn", "end", "no new lesson")
                step["changes"] = [c for c in new_changes if c["task_failed"]]
                job.emit({"type": "step", "step": step})
    tokens_in, tokens_out = llm.tokens_in - tin0, llm.tokens_out - tout0
    job.emit({"type": "result", "result": {
        "success": final.get("status") == "success", "status": final.get("status"),
        "retries": final.get("attempt", 0), "tool_calls": final.get("tool_calls", 0),
        "llm_calls": llm.calls - calls0, "tokens": tokens_in + tokens_out, "tokens_in": tokens_in,
        "tokens_out": tokens_out, "seconds": round(time.time() - t0, 1),
        "final_diff": repo_diff(repo_start, sb.snapshot()), "diagnoses": final.get("diagnoses", []),
        "retrieved": final.get("retrieved_ids", []), "blocked": final.get("blocked_ids", []),
        "stored": [e.split()[3].rstrip(":") for e in final.get("events", []) if e.startswith("[learn] stored lesson")],
    }, "signature": builder.first_signature})
