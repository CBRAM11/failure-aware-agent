"""FastAPI backend of the web UI.

    python -m uvicorn ui.backend.app:app --port 8000        (from the project root)

Read-only endpoints over results/<run> (default: main), a replay endpoint that turns a task's recorded
events into graph steps, and a live endpoint that runs one task with the real agent and streams every
node update with Server-Sent Events. The built frontend (ui/frontend/dist) is served at /.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import custom as C
from . import data as D
from . import live as L

app = FastAPI(title="Failure-Aware Agent UI", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def _run(run: str) -> D.Run:
    try:
        return D.get_run(run)
    except KeyError:
        raise HTTPException(404, f"no results folder results/{run}") from None


def _clean(obj):
    """JSON cannot carry NaN: turn it into null."""
    if isinstance(obj, float) and obj != obj:
        return None
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    return obj


def ok(obj):
    return JSONResponse(_clean(obj))


# ------------------------------------------------------------------------------- read-only
@app.get("/api/runs")
def runs():
    return ok({"runs": D.run_names()})


@app.get("/api/tasks")
def tasks():
    return ok({"tasks": D.tasks(), "splits": D.SPLITS})


@app.get("/api/modes")
def modes(run: str = "main"):
    r = _run(run)
    return ok({"modes": [{"mode": m, "info": D.MODE_INFO.get(m, ""), "seeds": r.seeds(m),
                          "n": len(r.mode_rows(m))} for m in r.modes]})


@app.get("/api/overview")
def overview(run: str = "main"):
    return ok(D.overview(_run(run)))


@app.get("/api/summary")
def summary(run: str = "main"):
    p = _run(run).path / "SUMMARY.md"
    return ok({"markdown": p.read_text(encoding="utf-8") if p.exists() else ""})


@app.get("/api/results/{mode}/{seed}")
def results(mode: str, seed: int, run: str = "main"):
    r = _run(run)
    rows = r.mode_rows(mode, seed)
    if not rows:
        raise HTTPException(404, f"no results for {mode} seed {seed}")
    heavy = {"events", "attempt_diffs", "final_diff"}
    return ok({"rows": [{k: v for k, v in x.items() if k not in heavy} for x in rows],
               "order": r.orders.get((mode, seed))})


@app.get("/api/orders")
def orders(run: str = "main"):
    r = _run(run)
    return ok({"orders": [{"mode": m, "seed": s, "order": o} for (m, s), o in sorted(r.orders.items())]})


@app.get("/api/memory/{mode}/{seed}")
def memory(mode: str, seed: int, run: str = "main"):
    r = _run(run)
    if (mode, seed) not in r.memories and not r.mode_rows(mode, seed):
        raise HTTPException(404, f"no memory for {mode} seed {seed}")
    return ok(D.memory_view(r, mode, seed))


@app.get("/api/replay/{mode}/{seed}/{task}")
def replay(mode: str, seed: int, task: str, run: str = "main"):
    try:
        return ok(D.replay(_run(run), mode, seed, task))
    except KeyError:
        raise HTTPException(404, f"no recorded result for {mode} seed {seed} task {task}") from None


@app.get("/api/stats")
def stats(run: str = "main", ref: str = "full", price_in: float = Query(0.15), price_out: float = Query(0.60)):
    return ok(D.stats(_run(run), ref, price_in, price_out))


@app.get("/api/story")
def story(run: str = "main", mode: str = "full"):
    st = D.story(_run(run), mode)
    if st is None:
        raise HTTPException(404, f"no run of {mode} fits the guided story")
    return ok(st)


@app.get("/api/graph")
def graph():
    return ok({"help": D.NODE_HELP})


# ------------------------------------------------------------------- custom (new) tasks
class CustomRequest(BaseModel):
    failure: str
    package: str


@app.get("/api/custom/options")
def custom_options():
    return ok(C.options())


@app.get("/api/custom")
def custom_list():
    return ok({"tasks": C.load_all()})


@app.post("/api/custom")
def custom_build(req: CustomRequest):
    """Generate a new broken repo (not part of the evaluation); takes ~10-30 s (two sandbox runs)."""
    try:
        return ok(C.build(req.failure, req.package))
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    except RuntimeError as e:
        raise HTTPException(500, str(e)) from None


# ------------------------------------------------------------------------------------ live
class LiveRequest(BaseModel):
    task: str
    mode: str = "full"
    provider: str = "groq"
    memory: str | None = None   # "<run>/<mode>/<seed>": start from a copy of that recorded memory
    model: str | None = None


@app.get("/api/live")
def live_status():
    j = L.busy()
    return ok({"busy": j.info() if j else None})


@app.post("/api/live")
def live_start(req: LiveRequest):
    try:
        job = L.start(req.task, req.mode, req.provider, req.memory, req.model)
    except RuntimeError as e:
        raise HTTPException(409, str(e)) from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return ok(job.info())


@app.post("/api/live/{job_id}/stop")
def live_stop(job_id: str):
    job = L.get(job_id)
    if not job:
        raise HTTPException(404, "no such live run")
    job.cancelled = True
    return ok(job.info())


@app.get("/api/live/{job_id}/stream")
async def live_stream(job_id: str, request: Request, since: int = 0):
    job = L.get(job_id)
    if not job:
        raise HTTPException(404, "no such live run")

    async def events():
        i, idle = since, 0.0
        while True:
            if await request.is_disconnected():
                return
            while i < len(job.messages):
                yield f"data: {json.dumps(_clean(job.messages[i]))}\n\n"
                i, idle = i + 1, 0.0
            if job.done and i >= len(job.messages):
                return
            await asyncio.sleep(0.15)
            idle += 0.15
            if idle >= 15:  # SSE comment line keeps proxies and the browser from timing out
                yield ": keep-alive\n\n"
                idle = 0.0

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------------------- built frontend
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = DIST / path
        if path and f.is_file() and DIST in f.resolve().parents:
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
