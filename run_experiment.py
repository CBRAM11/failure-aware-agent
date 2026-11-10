"""Run the benchmark: every task in order, for one or more memory modes and seeds.

Examples
    python run_experiment.py --llm scripted --modes full              # offline smoke test
    python run_experiment.py --llm gemini --modes none full --tasks t01 t02 t08
    python run_experiment.py --llm groq --modes none reflexion success_only freetext full --seeds 3

Each (mode, seed) starts with EMPTY memory and keeps it across the task sequence,
so you can watch the agent improve over time. Results: results/<run>/<mode>_seed<k>.jsonl
Each seed sees its own shuffled task order (train -> near/trap -> far kept), logged in
results/<run>/order_<mode>_seed<k>.json; --no-shuffle keeps the tasks.json order.
"""
import argparse
import json
import os
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from faa.agent import run_task  # noqa: E402
from faa.llm import make_llm  # noqa: E402
from faa.memory import MODES, LessonStore  # noqa: E402
from faa.sandbox import Sandbox  # noqa: E402

BENCH = ROOT / "benchmark"


def utf8_console():
    """Print model text safely. On Windows, stdout redirected to a file/pipe defaults to cp1252, and a
    single character like U+2011 (non-breaking hyphen) in an LLM reply used to crash the whole run."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


SPLIT_RANK = {"train": 0, "near": 1, "trap": 1, "far": 2}


def task_order(tasks: list, seed: int, shuffle: bool = True) -> list:
    """Order in which one (mode, seed) sees the tasks. Splits always come train -> near/trap -> far
    (memory needs the train tasks first); inside that, each seed gets its own shuffled order, and the
    same seed gives the same order in every mode so modes are compared on identical sequences."""
    order = list(tasks)
    if shuffle:
        random.Random(seed).shuffle(order)
    return sorted(order, key=lambda t: SPLIT_RANK[t["split"]])  # stable: keeps the shuffle inside splits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default="gemini", choices=["gemini", "groq", "scripted"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--modes", nargs="+", default=["full"], choices=MODES)
    ap.add_argument("--seeds", type=int, default=1, help="repeat each mode N times (fresh memory each)")
    ap.add_argument("--no-shuffle", dest="shuffle", action="store_false",
                    help="keep the tasks.json order inside each split (default: each seed gets its own "
                         "shuffled order; the same seed gives the same order in every mode)")
    ap.add_argument("--shuffle", dest="shuffle", action="store_true", help=argparse.SUPPRESS)  # old flag
    ap.add_argument("--tasks", nargs="*", help="only these task ids")
    ap.add_argument("--max-attempts", type=int, default=5)
    ap.add_argument("--run", default=time.strftime("%Y%m%d-%H%M%S"))
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--keep-memory", action="store_true", help="continue from this run's saved memory")
    ap.add_argument("--resume", action="store_true",
                    help="continue an interrupted run (needs --run <name>): load its saved memory, keep its "
                         "results file, skip tasks already completed and append the rest. Lets a run that "
                         "hit a daily quota be finished on another day.")
    args = ap.parse_args()
    utf8_console()
    load_env()
    if args.resume and not (ROOT / "results" / args.run).is_dir():
        sys.exit(f"--resume: no run named '{args.run}' in results/. Pass the name of the run to continue "
                 "with --run <name>.")

    if not (BENCH / "tasks.json").exists():
        sys.exit("Benchmark not built. Run: python benchmark/build_benchmark.py")
    tasks = json.loads((BENCH / "tasks.json").read_text())
    if args.tasks:
        tasks = [t for t in tasks if t["id"] in args.tasks]

    out_dir = ROOT / "results" / args.run
    out_dir.mkdir(parents=True, exist_ok=True)
    work = ROOT / ".work"

    for mode in args.modes:
        for seed in range(args.seeds):
            order = task_order(tasks, seed, args.shuffle)
            (out_dir / f"order_{mode}_seed{seed}.json").write_text(json.dumps(
                {"mode": mode, "seed": seed, "shuffled": args.shuffle, "order": [t["id"] for t in order]}))
            print(f"\ntask order (seed {seed}{', shuffled' if args.shuffle else ''}): "
                  + " ".join(t["id"] for t in order))
            llm = make_llm(args.llm, args.model)
            mem_path = out_dir / f"memory_{mode}_seed{seed}.json"
            if mem_path.exists() and not (args.keep_memory or args.resume):
                mem_path.unlink()  # every (mode, seed) run starts with empty memory
            store = LessonStore(mem_path, mode=mode)
            log_path = out_dir / f"{mode}_seed{seed}.jsonl"
            done = set()
            if args.resume and log_path.exists():
                # Keep finished tasks (successes and real failures); drop rows of tasks that were
                # interrupted by the quota or by a crash, so they run again and are not counted twice.
                rows = [json.loads(l) for l in log_path.read_text().splitlines() if l.strip()]
                kept = [r for r in rows if not (r.get("aborted") or r.get("crashed"))]
                log_path.write_text("".join(json.dumps(r) + "\n" for r in kept))
                done = {r["task"] for r in kept}
            print(f"\n=== mode={mode} seed={seed} llm={llm.provider}:{llm.model} -> {log_path.name}"
                  + (f" (resuming: {len(done)} task(s) already done)" if args.resume else ""))
            with open(log_path, "a" if args.resume else "w") as log:
                for i, task in enumerate(order, 1):
                    if task["id"] in done:
                        print(f"\n[{i}/{len(order)}] {task['id']} already done, skipping")
                        continue
                    print(f"\n[{i}/{len(order)}] {task['id']} ({task['split']}, {task['family']}): {task['title']}")
                    sb = Sandbox(BENCH / task["repo"], work / f"{mode}-{seed}-{task['id']}", BENCH / "wheelhouse")
                    try:
                        res = run_task(task, sb, llm, store, verbose=not args.quiet,
                                       max_attempts=args.max_attempts)
                    except Exception as e:  # keep the run going; record the crash
                        msg = str(e)
                        if "Daily free-tier quota" in msg:
                            # Every remaining task would fail the same way: stop instead of logging fake failures.
                            # The interrupted task is recorded as aborted (success=None) so analysis ignores it.
                            sb.cleanup()
                            log.write(json.dumps(dict(getattr(e, "faa_partial", {}), **{
                                "task": task["id"], "family": task["family"], "split": task["split"],
                                "success": None, "aborted": True, "error": msg[:500], "order": i, "mode": mode,
                                "seed": seed, "llm": f"{llm.provider}:{llm.model}"})) + "\n")
                            store.save()
                            m = re.search(r"try again in ([\dhms.]+)", msg)
                            sys.exit(f"\nDaily token quota used up during {task['id']}; stopped the run. "
                                     f"{len(order) - i} task(s) not started.\n"
                                     + (f"Groq says: try again in {m.group(1).rstrip('.')}.\n" if m else "")
                                     + f"Continue later with the same arguments plus: --resume --run {args.run}\n"
                                     + f"  {msg[:300]}")
                        if any(k in msg for k in ("NOT_FOUND", "API key", "API_KEY", "PERMISSION_DENIED",
                                                  "401", "403", "invalid_api_key", "model_not_found")):
                            # Setup problem (wrong model name / key): every task would fail the same way.
                            sb.cleanup()
                            sys.exit(f"\nLLM setup error, stopping the run:\n  {msg[:400]}\n"
                                     "Fix: check the API key in .env, or set FAA_MODEL=<a current model> in .env.")
                        # An unexpected error (e.g. a provider 400) is not an agent failure: mark the task
                        # crashed (success=None, so analysis leaves it out and --resume reruns it) and keep
                        # whatever happened before the crash (retries so far, events, diffs).
                        res = dict(getattr(e, "faa_partial", {}))
                        res.update(task=task["id"], family=task["family"], split=task["split"],
                                   success=None, crashed=True, error=repr(e)[:1000])
                        print(f"    [error] {e!r}")
                    finally:
                        sb.cleanup()
                    res.update(order=i, mode=mode, seed=seed, llm=f"{llm.provider}:{llm.model}",
                               memory_size=len(store.active))
                    log.write(json.dumps(res) + "\n")
                    log.flush()
                    status = "CRASHED" if res.get("crashed") else ("SUCCESS" if res["success"] else "FAILED")
                    print(f"    => {status} | retries={res.get('retries')} "
                          f"tool_calls={res.get('tool_calls', '-')} llm_calls={res.get('llm_calls', '-')} "
                          f"tokens={res.get('tokens', '-')}"
                          + (" | MODIFIED DEMO" if res.get("modified_demo") else ""))
            store.save()
    print(f"\nDone. Analyze with: python analyze.py results/{args.run}")


if __name__ == "__main__":
    main()
