"""Build the offline benchmark: fake-package wheels + task repos.

    python benchmark/build_benchmark.py

Creates
    benchmark/wheelhouse/*.whl   - installable offline with `pip --no-index --find-links`
    benchmark/repos/<task_id>/   - one small repo per task
    benchmark/tasks.json         - task list the experiment runner reads
"""
import base64
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from packages import PACKAGES  # noqa: E402
from tasks import DEFAULT_DEMO_CMD, SUCCESS_MARKER, TASKS  # noqa: E402

WHEELHOUSE = HERE / "wheelhouse"
REPOS = HERE / "repos"


def _record_line(path, data):
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return f"{path},sha256={digest},{len(data)}"


def build_wheel(dist, version, spec):
    module = spec.get("module", dist.replace("-", "_"))
    norm = re.sub(r"[-_.]+", "_", dist)
    info = f"{norm}-{version}.dist-info"
    code = spec["code"].replace("{version}", version).replace("{name}", module)

    metadata = [f"Metadata-Version: 2.1", f"Name: {dist}", f"Version: {version}"]
    if spec.get("python"):
        metadata.append(f"Requires-Python: {spec['python']}")
    metadata += [f"Requires-Dist: {r}" for r in spec.get("requires", [])]

    files = {
        f"{module}/__init__.py": code.encode(),
        f"{info}/METADATA": ("\n".join(metadata) + "\n").encode(),
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nGenerator: faa-benchmark\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        f"{info}/top_level.txt": (module + "\n").encode(),
    }
    record = [_record_line(p, d) for p, d in files.items()] + [f"{info}/RECORD,,"]
    files[f"{info}/RECORD"] = ("\n".join(record) + "\n").encode()

    out = WHEELHOUSE / f"{norm}-{version}-py3-none-any.whl"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p, d in files.items():
            z.writestr(p, d)
    return out


def build():
    for d in (WHEELHOUSE, REPOS):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)

    index = {}
    for dist, versions in PACKAGES.items():
        for version, spec in versions.items():
            build_wheel(dist, version, spec)
            index.setdefault(dist, {"module": spec.get("module", dist.replace("-", "_")), "versions": []})
            index[dist]["versions"].append({"version": version, "requires": spec.get("requires", []),
                                            "python": spec.get("python", "")})
    (WHEELHOUSE / "index.json").write_text(json.dumps(index, indent=2))

    task_list = []
    for t in TASKS:
        repo = REPOS / t["id"]
        for rel, content in t["files"].items():
            p = repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
        demo_cmd = t.get("demo_cmd", DEFAULT_DEMO_CMD)
        task_list.append({
            "id": t["id"], "title": t["title"], "family": t["family"], "split": t["split"],
            "repo": f"repos/{t['id']}", "demo_cmd": demo_cmd,
            "demo_file": demo_cmd.split()[1],  # e.g. demo.py; used to flag runs that edit the demo
            "success_marker": SUCCESS_MARKER,
            "expected_output": t["expected_output"],
        })
    (HERE / "tasks.json").write_text(json.dumps(task_list, indent=2))
    n_wheels = len(list(WHEELHOUSE.glob("*.whl")))
    print(f"Built {n_wheels} wheels and {len(task_list)} task repos in {HERE}")


if __name__ == "__main__":
    build()
