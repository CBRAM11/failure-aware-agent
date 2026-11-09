"""Summarize a results folder: tables per mode and split, plus the two key figures.

    python analyze.py results/<run>
"""
import json
import sys
from collections import defaultdict
from pathlib import Path


def load(run_dir: Path):
    rows = []
    for f in sorted(run_dir.glob("*.jsonl")):
        rows += [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    return rows


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def summarize(rows):
    by = defaultdict(list)
    for r in rows:
        by[(r["mode"], r["split"])].append(r)
        by[(r["mode"], "ALL")].append(r)
    modes = sorted({r["mode"] for r in rows})
    splits = ["train", "near", "trap", "far", "ALL"]
    print(f"\n{'mode':<18}{'split':<7}{'n':>4}{'success':>9}{'retries':>9}{'tools':>7}{'llm':>6}"
          f"{'tokens':>9}{'diag_acc':>9}{'harmful':>9}{'mod_demo':>9}")
    for m in modes:
        for s in splits:
            g = by.get((m, s))
            if not g:
                continue
            harmful = mean([1.0 if r.get("harmed") else 0.0 for r in g])
            print(f"{m:<18}{s:<7}{len(g):>4}{mean([r['success'] for r in g]):>9.2f}"
                  f"{mean([r.get('retries') for r in g]):>9.2f}{mean([r.get('tool_calls') for r in g]):>7.1f}"
                  f"{mean([r.get('llm_calls') for r in g]):>6.1f}"
                  f"{mean([(r.get('tokens_in') or 0) + (r.get('tokens_out') or 0) for r in g]):>9.0f}"
                  f"{mean([None if r.get('diagnosis_correct') is None else float(r['diagnosis_correct']) for r in g]):>9.2f}"
                  f"{harmful:>9.2f}"
                  f"{mean([None if 'modified_demo' not in r else float(r['modified_demo']) for r in g]):>9.2f}")
        print()


def plot(rows, run_dir: Path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(install matplotlib for figures)")
        return
    modes = sorted({r["mode"] for r in rows})

    # Figure 1: learning curve = cumulative success rate over the task sequence.
    fig, ax = plt.subplots(figsize=(7, 4))
    for m in modes:
        per_order = defaultdict(list)
        for r in rows:
            if r["mode"] == m:
                per_order[r["order"]].append(r["success"])
        xs = sorted(per_order)
        cum, ys = [], []
        for x in xs:
            cum += per_order[x]
            ys.append(sum(cum) / len(cum))
        ax.plot(xs, ys, marker="o", label=m)
    ax.set(xlabel="Task number in sequence", ylabel="Cumulative success rate", title="Learning curve")
    ax.legend()
    fig.tight_layout()
    fig.savefig(run_dir / "learning_curve.png", dpi=150)

    # Figure 2: mean retries per split.
    splits = ["train", "near", "trap", "far"]
    fig, ax = plt.subplots(figsize=(7, 4))
    w = 0.8 / max(1, len(modes))
    for i, m in enumerate(modes):
        vals = [mean([r.get("retries") for r in rows if r["mode"] == m and r["split"] == s]) for s in splits]
        ax.bar([j + i * w for j in range(len(splits))], vals, width=w, label=m)
    ax.set_xticks([j + w * (len(modes) - 1) / 2 for j in range(len(splits))], splits)
    ax.set(ylabel="Mean retries (lower is better)", title="Retries by split")
    ax.legend()
    fig.tight_layout()
    fig.savefig(run_dir / "retries_by_split.png", dpi=150)
    print(f"Saved figures to {run_dir}")


if __name__ == "__main__":
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else max(Path("results").iterdir())
    rows = load(run)
    summarize(rows)
    plot(rows, run)
