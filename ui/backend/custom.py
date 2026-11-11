"""Build a NEW broken task on the fly from the existing fake package universe (web UI only).

The user picks a failure type and a package; this module writes a small repo whose demo fails for that
reason, plus a reference fix. Like the benchmark tasks, the expected output is what the *working* demo
really prints: the reference fix is applied in a sandbox (the project's own faa.sandbox.Sandbox, offline
wheelhouse) and the demo's printed lines are recorded. The broken repo is also run first, to confirm it
really fails. Nothing in benchmark/tasks.py, benchmark/repos or tasks.json changes; custom tasks live in
benchmark/custom/<id>/ and are never part of the evaluation.

    benchmark/custom/<id>/task.json     the task, same fields as an entry of benchmark/tasks.json
    benchmark/custom/<id>/repo/         the broken repo the agent gets
    benchmark/custom/<id>/reference/    the reference fix (only the files it changes)
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import threading
import time
from pathlib import Path

from . import data as D

BENCH = D.BENCH
CUSTOM = BENCH / "custom"
sys.path.insert(0, str(BENCH))
from packages import PACKAGES  # noqa: E402  (read only)
from tasks import DEFAULT_DEMO_CMD, SUCCESS_MARKER  # noqa: E402

_lock = threading.Lock()
CSV = "name,score\nada,91\nlinus,84\ngrace,97\n"


def _versions(dist: str) -> list[str]:
    return sorted(PACKAGES[dist], key=lambda v: tuple(int(x) for x in v.split(".")))


def _module(dist: str) -> str:
    spec = PACKAGES[dist][_versions(dist)[0]]
    return spec.get("module", dist.replace("-", "_"))


def _good_version(dist: str) -> str:
    """The version the demo below works with: the oldest API, except for old-Python-only packages."""
    vs = _versions(dist)
    if any(PACKAGES[dist][v].get("python", "").startswith("<") for v in vs):
        return vs[-1]
    return vs[0]


# What the demo does with each package (written against the version _good_version() picks).
# base: a package the demo also imports, with the version it needs.
USAGE: dict[str, dict] = {
    "tabula": {"code": "t = tabula.load_csv('data.csv')\nprint('rows:', len(t.as_matrix()))", "csv": True},
    "framekit": {"code": "f = framekit.from_rows([[1, 2], [3, 4], [5, 6]])\nprint('rows:', len(f.as_list()))"},
    "vecmath": {"code": "x = vecmath.float_(vecmath.mean([2, 4, 9]))\nprint('mean =', x)"},
    "numlite": {"code": "x = numlite.int_(numlite.mean([3, 5, 7, 9]))\nprint('mean =', x)"},
    "textcraft": {"code": "print(textcraft.tokenize('Failure Aware Agent'))"},
    "strkit": {"code": "print(strkit.slugify('Failure Aware Agent'))"},
    "plotkit": {"code": "t = tabula.load_csv('data.csv')\nprint(plotkit.quickplot(t))", "csv": True, "base": "tabula"},
    "plotwise": {"code": "f = framekit.from_rows([[1], [2], [3], [4]])\nprint(plotwise.quickchart(f))", "base": "framekit"},
    "vizkit": {"code": "print(vizkit.summarize([2, 3, 7]))", "base": "vecmath"},
    "dashkit": {"code": "print(dashkit.summary([1, 5, 9]))", "base": "numlite"},
}


def usage(dist: str) -> dict:
    mod = _module(dist)
    return USAGE.get(dist, {"code": f"print({mod}.hello())"})


def _api_changes(dist: str) -> bool:
    vs = _versions(dist)
    return dist in USAGE and "base" not in USAGE[dist] and len(vs) > 1


def _conflicts(dist: str) -> bool:
    return "base" in USAGE.get(dist, {})


def _old_python(dist: str) -> bool:
    return any(PACKAGES[dist][v].get("python", "").startswith("<") for v in _versions(dist))


def _simple(dist: str) -> bool:
    return dist not in USAGE and not _old_python(dist)


FAILURES: dict[str, dict] = {
    "missing_dependency": {
        "label": "Missing dependency",
        "plain": "The demo imports a package that requirements.txt forgot to list.",
        "packages": lambda d: _simple(d) or _api_changes(d),
    },
    "api_removed": {
        "label": "Function removed in a new version",
        "plain": "requirements.txt does not pin a version, so pip installs the newest one, where a function the demo uses was removed or renamed.",
        "packages": _api_changes,
    },
    "dependency_conflict": {
        "label": "Conflicting version pins",
        "plain": "Two pinned versions in requirements.txt cannot be installed together.",
        "packages": _conflicts,
    },
    "python_version": {
        "label": "Needs an old Python",
        "plain": "requirements.txt pins an old version that only installs on Python older than 3.8.",
        "packages": _old_python,
    },
    "local_shadowing": {
        "label": "Local file hides the package",
        "plain": "A scratch file in the repo has the same name as the package, so Python imports the file instead.",
        "packages": lambda d: not _conflicts(d) and not _old_python(d),
    },
    "missing_config": {
        "label": "Missing config file",
        "plain": "The demo reads config.ini, but the repo only ships config.example.ini.",
        "packages": lambda d: not _conflicts(d) and not _old_python(d),
    },
}


def options() -> dict:
    return {"failures": [
        {"id": f, "label": spec["label"], "plain": spec["plain"],
         "packages": [{"dist": d, "module": _module(d), "version": _good_version(d)}
                      for d in sorted(PACKAGES) if spec["packages"](d)]}
        for f, spec in FAILURES.items()]}


def _pin(dist: str, version: str | None = None) -> str:
    return f"{dist}=={version or _good_version(dist)}"


def recipe(failure: str, dist: str) -> dict:
    """{broken: {path: text}, fix: {path: text | None (delete)}, title} for one failure type + package."""
    if failure not in FAILURES:
        raise ValueError(f"unknown failure type {failure}")
    if dist not in PACKAGES or not FAILURES[failure]["packages"](dist):
        raise ValueError(f"package {dist} does not fit failure type {failure}")
    mod = _module(dist)
    use = usage(dist)
    base = use.get("base")
    imports = f"import {base}, {mod}" if base else f"import {mod}"
    body = use["code"]
    pre = ""
    reqs = [_pin(base), _pin(dist)] if base else [_pin(dist)]
    files: dict[str, str] = {}
    fix: dict[str, str | None] = {}
    if use.get("csv"):
        files["data.csv"] = CSV

    if failure == "missing_dependency":
        # The demo also uses an unrelated, listed package, so requirements.txt is not empty.
        other = "jsonfast" if mod != "jsonfast" else "colorlite"
        imports = f"import {other}\n{imports}"
        body = f"{body}\nprint({other}.hello())"
        files["requirements.txt"] = _pin(other) + "\n"
        fix["requirements.txt"] = "\n".join([_pin(other)] + ([_pin(base)] if base else []) + [_pin(dist)]) + "\n"
    elif failure == "api_removed":
        files["requirements.txt"] = f"{dist}\n"
        fix["requirements.txt"] = _pin(dist) + "\n"
    elif failure == "dependency_conflict":
        newest_base = _versions(base)[-1]
        files["requirements.txt"] = f"{_pin(dist)}\n{_pin(base, newest_base)}\n"
        fix["requirements.txt"] = f"{_pin(dist)}\n{_pin(base)}\n"
    elif failure == "python_version":
        files["requirements.txt"] = _pin(dist, _versions(dist)[0]) + "\n"
        fix["requirements.txt"] = _pin(dist) + "\n"
    elif failure == "local_shadowing":
        files["requirements.txt"] = "\n".join(reqs) + "\n"
        files[f"{mod}.py"] = "# my scratch helpers\ndef tidy(x):\n    return x.strip()\n"
        fix[f"{mod}.py"] = None
        fix[f"{mod}_helpers.py"] = files[f"{mod}.py"]
    elif failure == "missing_config":
        files["requirements.txt"] = "\n".join(reqs) + "\n"
        files["config.example.ini"] = "run_name=custom-demo\nrepeats=3\n"
        pre = ("cfg = dict(l.strip().split('=') for l in open('config.ini') if '=' in l)\n"
               "print('run =', cfg['run_name'])\n")
        fix["config.ini"] = files["config.example.ini"]

    files["demo.py"] = f"{imports}\n\n{pre}{body}\nprint('{SUCCESS_MARKER}')\n"
    title = f"{dist} demo ({FAILURES[failure]['label'].lower()})"
    files["README.md"] = (f"# {title}\n\nGenerated by the web UI (not part of the evaluation).\n\n"
                          "```\npip install -r requirements.txt\npython demo.py\n```\n")
    return {"broken": files, "fix": fix, "title": title}


def _next_id() -> str:
    CUSTOM.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for p in CUSTOM.iterdir() if (m := re.fullmatch(r"c(\d+)", p.name))]
    return f"c{max(nums, default=0) + 1:02d}"


def _printed(output: str) -> list[str]:
    return [l.strip() for l in output.splitlines() if l.strip()]


def build(failure: str, dist: str) -> dict:
    """Write the task, check that it is broken and that the reference fix works; returns the task."""
    from faa.sandbox import Sandbox

    r = recipe(failure, dist)
    with _lock:
        tid = _next_id()
        folder = CUSTOM / tid
        (folder / "repo").mkdir(parents=True)
    try:
        for rel, text in r["broken"].items():
            (folder / "repo" / rel).write_text(text, encoding="utf-8")
        t0 = time.time()
        sb = Sandbox(folder / "repo", D.ROOT / ".work" / f"custom-{tid}", BENCH / "wheelhouse")
        try:
            broken = _run_demo(sb)
            for rel, text in r["fix"].items():
                p = sb.repo / rel
                if text is None:
                    p.unlink(missing_ok=True)
                else:
                    p.write_text(text, encoding="utf-8")
            sb.reset_env()
            fixed = _run_demo(sb)
        finally:
            sb.cleanup()
        if not fixed["ok"] or SUCCESS_MARKER not in fixed["output"]:
            raise RuntimeError(f"the reference fix did not work:\n{fixed['output'][-800:]}")
        if broken["ok"] and SUCCESS_MARKER in broken["output"]:
            raise RuntimeError("the broken repo already works, so it would not test anything")
        expected = [l for l in _printed(fixed["output"]) if l != SUCCESS_MARKER
                    and not l.lower().startswith(("successfully installed", "looking in links", "processing"))]
        ref = folder / "reference"
        for rel, text in r["fix"].items():
            if text is not None:
                (ref / rel).parent.mkdir(parents=True, exist_ok=True)
                (ref / rel).write_text(text, encoding="utf-8")
        task = {
            "id": tid, "title": r["title"], "family": failure, "split": "custom",
            "repo": f"custom/{tid}/repo", "demo_cmd": DEFAULT_DEMO_CMD, "demo_file": "demo.py",
            "success_marker": SUCCESS_MARKER, "expected_output": expected,
            "custom": {
                "package": dist, "failure_label": FAILURES[failure]["label"], "plain": FAILURES[failure]["plain"],
                "reference_fix": {k: ("(deleted)" if v is None else v) for k, v in r["fix"].items()},
                "broken_output": broken["output"][-1500:], "files": sorted(r["broken"]),
                "seconds": round(time.time() - t0, 1), "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
        }
        (folder / "task.json").write_text(json.dumps(task, indent=2), encoding="utf-8")
        return task
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def _run_demo(sb) -> dict:
    r = sb.run("pip install -r requirements.txt")
    if not r["ok"]:
        return r
    return sb.run(DEFAULT_DEMO_CMD)


def load_all() -> list[dict]:
    if not CUSTOM.is_dir():
        return []
    out = []
    for p in sorted(CUSTOM.glob("c*/task.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def get(tid: str) -> dict | None:
    if not re.fullmatch(r"c\d+", tid):
        return None
    p = CUSTOM / tid / "task.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
