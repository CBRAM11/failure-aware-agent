"""Summarize a results folder: tables per mode and split, lesson and trap analysis, cost, figures.

    python analyze.py results/<run>
    python analyze.py results/<run> --price-in 0.15 --price-out 0.60    # USD per 1M tokens -> cost in $

Prints
  1. outcome table per mode x split, with 95% bootstrap confidence intervals (CI)
  2. trap analysis: on trap tasks, how often a lesson from a DIFFERENT failure family was given to the
     agent (wrong lesson applied) vs. how often such lessons were blocked by the context check
  3. lesson confidence changes (helped / harmed / neutral / retired) and the final memory state
  4. cost per task (tokens, LLM calls, time, optional $)
  5. paired comparison: full minus each other mode on the same (seed, task) pairs, with bootstrap CIs
  6. first encounter vs. seen before: was a task of the same failure family earlier in that seed's order?
mod_demo = the agent changed the demo file; code_fix = the task's net change edited Python code (e.g. a
sys.path fix). Neither is treated as cheating: the expected-output check already requires the real results.
Saves learning_curve.png, success_by_split.png, retries_by_split.png, trap_lessons.png.

Rows of tasks that crashed or were aborted by a quota (success = None) are left out of every metric
and counted separately. CIs come from resampling task rows (2000 resamples, fixed seed); with several
seeds the rows of all seeds are pooled.
"""
import argparse
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPLITS = ["train", "near", "trap", "far"]
N_BOOT = 2000


# ----------------------------------------------------------------------------- loading
def load(run_dir: Path):
    rows = []
    for f in sorted(run_dir.glob("*.jsonl")):
        rows += [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    return rows


def load_memories(run_dir: Path) -> dict:
    """{(mode, seed): {lesson_id: lesson}} from the saved memory files."""
    out = {}
    for f in run_dir.glob("memory_*_seed*.json"):
        m = re.match(r"memory_(.+)_seed(\d+)\.json", f.name)
        if m:
            out[(m.group(1), int(m.group(2)))] = {l["id"]: l for l in json.loads(f.read_text(encoding="utf-8"))}
    return out


def task_families() -> dict:
    p = ROOT / "benchmark" / "tasks.json"
    return {t["id"]: t["family"] for t in json.loads(p.read_text())} if p.exists() else {}


# ------------------------------------------------------------------------------ stats
def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def boot_ci(xs, stat=mean, n=N_BOOT, seed=0):
    """95% percentile bootstrap CI of stat(xs). Returns (lo, hi); (nan, nan) if there is no data."""
    xs = [x for x in xs if x is not None]
    if not xs:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    vals = sorted(stat([rng.choice(xs) for _ in xs]) for _ in range(n))
    return vals[int(0.025 * n)], vals[int(0.975 * n) - 1]


def fmt_ci(xs, digits=2):
    m, (lo, hi) = mean(xs), boot_ci(xs)
    return f"{m:.{digits}f} [{lo:.{digits}f},{hi:.{digits}f}]"


def tokens(r):
    return (r.get("tokens_in") or 0) + (r.get("tokens_out") or 0) if r.get("tokens_in") is not None else None


# --------------------------------------------------------------------------- 1. outcomes
def summarize(rows):
    by = defaultdict(list)
    for r in rows:
        by[(r["mode"], r["split"])].append(r)
        by[(r["mode"], "ALL")].append(r)
    modes = sorted({r["mode"] for r in rows})
    print("\n1. OUTCOMES (mean [95% bootstrap CI])")
    print(f"{'mode':<18}{'split':<7}{'n':>4}  {'success':<19}{'retries':<19}{'tokens/task':>12}"
          f"{'diag_acc':>9}{'harmful':>9}{'mod_demo':>9}{'code_fix':>9}")
    for m in modes:
        for s in SPLITS + ["ALL"]:
            g = by.get((m, s))
            if not g:
                continue
            print(f"{m:<18}{s:<7}{len(g):>4}  {fmt_ci([float(r['success']) for r in g]):<19}"
                  f"{fmt_ci([r.get('retries') for r in g]):<19}{mean([tokens(r) for r in g]):>12.0f}"
                  f"{mean([None if r.get('diagnosis_correct') is None else float(r['diagnosis_correct']) for r in g]):>9.2f}"
                  f"{mean([1.0 if r.get('harmed') else 0.0 for r in g]):>9.2f}"
                  f"{mean([None if 'modified_demo' not in r else float(r['modified_demo']) for r in g]):>9.2f}"
                  f"{mean([None if 'code_fix' not in r else float(r['code_fix']) for r in g]):>9.2f}")
        print()


# ------------------------------------------------------------------------------ 2. traps
def trap_analysis(rows, memories, families):
    """Per mode: on trap tasks, lessons from another failure family given to the agent (wrong lesson
    applied), such lessons blocked by the context check, and lessons of the right family reused."""
    out = {}
    for m in sorted({r["mode"] for r in rows}):
        traps = [r for r in rows if r["mode"] == m and r["split"] == "trap"]
        if not traps:
            continue
        wrong = blocked = right = 0
        for r in traps:
            mem = memories.get((m, r.get("seed", 0)), {})
            fam_of = lambda lid: families.get(mem.get(lid, {}).get("source_task"), "unknown")  # noqa: E731
            used = set(r.get("retrieved") or [])
            wrong += any(fam_of(l) != r["family"] for l in used)
            right += any(fam_of(l) == r["family"] for l in used)
            blocked += any(fam_of(l) != r["family"] for l in set(r.get("blocked") or []))
        n = len(traps)
        out[m] = {"n": n, "wrong_applied": wrong / n, "blocked": blocked / n, "right_reused": right / n,
                  "success": mean([float(r["success"]) for r in traps])}
    print("2. TRAP TASKS (share of trap tasks where ...)")
    print(f"{'mode':<18}{'n':>4}{'wrong lesson applied':>22}{'wrong lesson blocked':>22}"
          f"{'right lesson reused':>21}{'success':>9}")
    for m, d in out.items():
        print(f"{m:<18}{d['n']:>4}{d['wrong_applied']:>22.2f}{d['blocked']:>22.2f}{d['right_reused']:>21.2f}"
              f"{d['success']:>9.2f}")
    if not out:
        print("(no trap tasks in this run)")
    print()
    return out


# ------------------------------------------------------------------- 3. lesson lifecycle
def lesson_summary(rows, memories):
    print("3. LESSON CONFIDENCE CHANGES (during the run) AND FINAL MEMORY")
    print("(harmed includes the extra 'harmed' each lesson used in a failed task gets: shown as of_fail)")
    print(f"{'mode':<18}{'helped':>7}{'harmed':>7}{'of_fail':>8}{'neutral':>8}{'retired':>8}  |"
          f"{'lessons':>8}{'active':>7}{'retired':>8}{'mean conf':>10}")
    for m in sorted({r["mode"] for r in rows}):
        c = Counter()
        for r in rows:
            if r["mode"] != m:
                continue
            for line in r.get("confidence_changes") or []:
                for k in ("helped", "harmed", "neutral"):
                    c[k] += f": {k}" in line
                c["task_failed"] += line.startswith("task failed:")
                c["retired"] += "(retired)" in line
        lessons = [l for (mm, _), mem in memories.items() if mm == m for l in mem.values()]
        active = [l for l in lessons if not l.get("retired")]
        print(f"{m:<18}{c['helped']:>7}{c['harmed']:>7}{c['task_failed']:>8}{c['neutral']:>8}{c['retired']:>8}  |"
              f"{len(lessons):>8}{len(active):>7}{len(lessons) - len(active):>8}"
              f"{mean([l.get('confidence') for l in active]):>10.2f}")
    print()


# ---------------------------------------------------------------------------- 4. cost
def cost_summary(rows, price_in=None, price_out=None):
    print("4. COST PER TASK (mean [95% CI])")
    head = f"{'mode':<18}{'n':>4}  {'tokens':<24}{'in':>8}{'out':>7}{'llm calls':>10}{'seconds':>9}"
    print(head + (f"{'$/task':>9}{'$ total':>9}" if price_in is not None else ""))
    for m in sorted({r["mode"] for r in rows}):
        g = [r for r in rows if r["mode"] == m and r.get("tokens_in") is not None]
        if not g:
            continue
        tin, tout = mean([r["tokens_in"] for r in g]), mean([r["tokens_out"] for r in g])
        line = (f"{m:<18}{len(g):>4}  {fmt_ci([tokens(r) for r in g], 0):<24}{tin:>8.0f}{tout:>7.0f}"
                f"{mean([r.get('llm_calls') for r in g]):>10.1f}{mean([r.get('seconds') for r in g]):>9.1f}")
        if price_in is not None:
            per = (tin * price_in + tout * (price_out or price_in)) / 1e6
            line += f"{per:>9.4f}{per * len(g):>9.3f}"
        print(line)
    print()


# ------------------------------------------------------------------- 5. paired comparison
def paired_comparison(rows, ref="full", n=5000, seed=0):
    """ref minus each other mode on the (seed, task) pairs both modes completed. Pairs are resampled
    together (5000 resamples, fixed seed), so the shared task difficulty cancels out of the CI."""
    by = defaultdict(dict)
    for r in rows:
        by[r["mode"]][(r.get("seed", 0), r["task"])] = r
    print(f"5. PAIRED COMPARISON: {ref} minus each mode, same seed and task (mean [95% bootstrap CI])")
    if ref not in by:
        print(f"(no '{ref}' rows)\n")
        return {}
    print(f"{'vs. mode':<18}{'pairs':>6}  {'d success':<24}{'d retries':<24}")
    out = {}
    for m in sorted(by):
        if m == ref:
            continue
        keys = sorted(set(by[ref]) & set(by[m]))
        if not keys:
            continue
        line = f"{m:<18}{len(keys):>6}  "
        for k in ("success", "retries"):
            d = [float(by[ref][x][k]) - float(by[m][x][k]) for x in keys
                 if by[ref][x].get(k) is not None and by[m][x].get(k) is not None]
            mu, (lo, hi) = mean(d), boot_ci(d, n=n, seed=seed)
            out[(m, k)] = (mu, lo, hi)
            line += f"{f'{mu:+.3f} [{lo:+.3f},{hi:+.3f}]':<24}"
        print(line)
    print()
    return out


# ---------------------------------------------------------- 6. first encounter vs. seen before
def first_encounter(rows, all_rows, run_dir: Path):
    """Per mode: success and retries on tasks whose failure family is new in that seed's order (first
    encounter) vs. tasks where a task of the same family came earlier (seen before). The order comes
    from order_<mode>_seed<k>.json (all tasks the run saw); without it, from the rows' 'order' field."""
    seen = {}
    for r in all_rows:
        key = (r["mode"], r.get("seed", 0))
        if key in seen:
            continue
        f = run_dir / f"order_{key[0]}_seed{key[1]}.json"
        fam = {x["task"]: x["family"] for x in all_rows if (x["mode"], x.get("seed", 0)) == key}
        if f.exists():
            order = json.loads(f.read_text())["order"]
            fam.update({t: v for t, v in task_families().items() if t in order})
        else:
            order = [x["task"] for x in sorted((x for x in all_rows if (x["mode"], x.get("seed", 0)) == key),
                                               key=lambda x: x.get("order", 0))]
        before, prev = {}, set()
        for t in order:
            before[t] = fam.get(t) in prev
            prev.add(fam.get(t))
        seen[key] = before
    print("6. FIRST ENCOUNTER vs. SEEN BEFORE (a task of the same failure family came earlier in the seed's order)")
    print(f"{'mode':<18}{'group':<13}{'n':>4}  {'success':<19}{'retries':<19}")
    for m in sorted({r["mode"] for r in rows}):
        for label, flag in (("first", False), ("seen_before", True)):
            g = [r for r in rows if r["mode"] == m and seen[(m, r.get("seed", 0))].get(r["task"]) == flag]
            if g:
                print(f"{m:<18}{label:<13}{len(g):>4}  {fmt_ci([float(r['success']) for r in g]):<19}"
                      f"{fmt_ci([r.get('retries') for r in g]):<19}")
    print()


# ----------------------------------------------------------------------------- figures
def plot(rows, traps, run_dir: Path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(install matplotlib for figures)")
        return
    modes = sorted({r["mode"] for r in rows})
    w = 0.8 / max(1, len(modes))

    # Learning curve: cumulative success rate over the position in the task sequence.
    fig, ax = plt.subplots(figsize=(7, 4))
    for m in modes:
        per_order = defaultdict(list)
        for r in rows:
            if r["mode"] == m:
                per_order[r["order"]].append(float(r["success"]))
        cum, xs, ys = [], [], []
        for x in sorted(per_order):
            cum += per_order[x]
            xs.append(x)
            ys.append(sum(cum) / len(cum))
        ax.plot(xs, ys, marker="o", label=m)
    ax.set(xlabel="Task number in sequence", ylabel="Cumulative success rate", title="Learning curve")
    ax.legend()
    fig.tight_layout()
    fig.savefig(run_dir / "learning_curve.png", dpi=150)
    plt.close(fig)

    # Success and retries per split, with 95% bootstrap CIs as error bars.
    for key, fname, label in [("success", "success_by_split.png", "Success rate (higher is better)"),
                              ("retries", "retries_by_split.png", "Mean retries (lower is better)")]:
        fig, ax = plt.subplots(figsize=(7, 4))
        for i, m in enumerate(modes):
            vals, lo, hi = [], [], []
            for s in SPLITS:
                xs = [float(r[key]) if r.get(key) is not None else None
                      for r in rows if r["mode"] == m and r["split"] == s]
                mu, (a, b) = mean(xs), boot_ci(xs)
                vals.append(mu)
                lo.append(0 if mu != mu else mu - a)
                hi.append(0 if mu != mu else b - mu)
            ax.bar([j + i * w for j in range(len(SPLITS))], vals, width=w, label=m, yerr=[lo, hi], capsize=3)
        ax.set_xticks([j + w * (len(modes) - 1) / 2 for j in range(len(SPLITS))], SPLITS)
        ax.set(ylabel=label, title=f"{key.capitalize()} by split (95% bootstrap CI)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(run_dir / fname, dpi=150)
        plt.close(fig)

    # Traps: wrong lesson applied vs. blocked (and right lesson reused), per mode.
    if traps:
        fig, ax = plt.subplots(figsize=(7, 4))
        tm = list(traps)
        bars = [("wrong_applied", "wrong lesson applied", "tab:red"), ("blocked", "wrong lesson blocked", "tab:green"),
                ("right_reused", "right lesson reused", "tab:blue")]
        bw = 0.8 / len(bars)
        for i, (k, lab, col) in enumerate(bars):
            ax.bar([j + i * bw for j in range(len(tm))], [traps[m][k] for m in tm], width=bw, label=lab, color=col)
        ax.set_xticks([j + bw for j in range(len(tm))], tm, rotation=20)
        ax.set(ylabel="Share of trap tasks", ylim=(0, 1.05), title="Trap tasks: are misleading lessons used?")
        ax.legend()
        fig.tight_layout()
        fig.savefig(run_dir / "trap_lessons.png", dpi=150)
        plt.close(fig)
    print(f"Saved figures to {run_dir}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", nargs="?", help="results/<run> folder (default: newest)")
    ap.add_argument("--price-in", type=float, help="USD per 1M input tokens (for cost in $)")
    ap.add_argument("--price-out", type=float, help="USD per 1M output tokens (default: same as input)")
    args = ap.parse_args()
    run = Path(args.run) if args.run else max((ROOT / "results").iterdir(), key=lambda p: p.stat().st_mtime)
    all_rows = load(run)
    rows = [r for r in all_rows if r.get("success") is not None]
    skipped = Counter("crashed" if r.get("crashed") else "aborted" for r in all_rows if r.get("success") is None)
    print(f"{run}: {len(rows)} task results" + (f" (left out: {dict(skipped)})" if skipped else ""))
    if not rows:
        return
    summarize(rows)
    traps = trap_analysis(rows, load_memories(run), task_families())
    lesson_summary(rows, load_memories(run))
    cost_summary(rows, args.price_in, args.price_out)
    paired_comparison(rows)
    first_encounter(rows, all_rows, run)
    plot(rows, traps, run)


if __name__ == "__main__":
    main()
