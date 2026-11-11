"""Unit tests for the core ideas. Run:  python -m pytest -q   (or python -m unittest)"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "benchmark"))

from faa.memory import LessonStore  # noqa: E402
from faa.signature import compute_context, extract_signature, load_wheel_index  # noqa: E402

BENCH = ROOT / "benchmark"


def setUpModule():
    if not (BENCH / "wheelhouse" / "index.json").exists():
        import build_benchmark
        build_benchmark.build()


class TestSignature(unittest.TestCase):
    def test_same_kind_of_failure_gets_same_key(self):
        a = extract_signature("AttributeError: module 'tabula' has no attribute 'load_csv'")
        b = extract_signature("AttributeError: module 'vecmath' has no attribute 'float_'")
        self.assertEqual(a.key, b.key)
        self.assertEqual((a.subject, b.subject), ("tabula", "vecmath"))

    def test_pip_errors(self):
        s = extract_signature("ERROR: Package 'fastnet' requires a different Python: 3.12.1 not in '<3.8'")
        self.assertEqual((s.error_type, s.subject), ("PythonVersionMismatch", "fastnet"))
        s = extract_signature("ERROR: Cannot install plotkit==2.0.0 and tabula==2.0.0 because these package "
                              "versions have conflicting dependencies.\nResolutionImpossible")
        self.assertEqual(s.error_type, "DependencyConflict")
        self.assertEqual(s.subject, "plotkit,tabula")

    def test_wrong_output_signature(self):
        s = extract_signature("DEMO OK\n[verifier] the demo exited with code 0, but expected output "
                              "line(s) missing: ['rows: 4']. Fix the setup.")
        self.assertEqual(s.error_type, "WrongOutput")

    def test_every_task_has_expected_output(self):
        from tasks import TASKS
        for t in TASKS:
            self.assertTrue(t.get("expected_output"), t["id"])

    def test_context_detects_local_shadowing(self):
        idx = load_wheel_index(BENCH / "wheelhouse")
        sig = extract_signature("AttributeError: module 'tabula' has no attribute 'load_csv'")
        self.assertTrue(compute_context(sig, BENCH / "repos" / "t08", idx)["subject_is_local"])
        self.assertFalse(compute_context(sig, BENCH / "repos" / "t02", idx)["subject_is_local"])


class TestMemory(unittest.TestCase):
    def _store(self, mode="full"):
        return LessonStore(Path(tempfile.mkdtemp()) / "m.json", mode=mode)

    def _sig(self, text, local):
        s = extract_signature(text)
        s.context = {"subject_is_local": local, "subject_is_installable": True}
        return s

    def test_retrieve_and_block(self):
        store = self._store()
        learned = self._sig("ModuleNotFoundError: No module named 'colorlite'", local=False)
        store.add_structured(learned, {"fix": "pip install it and add to requirements.txt"}, "t01")
        same = self._sig("ModuleNotFoundError: No module named 'jsonfast'", local=False)
        rel, blocked = store.retrieve(same, "", "")
        self.assertEqual(len(rel), 1)
        trap = self._sig("ModuleNotFoundError: No module named 'mylib'", local=True)
        rel, blocked = store.retrieve(trap, "", "")
        self.assertEqual((len(rel), len(blocked)), (0, 1))

    def test_lifecycle_retires_bad_lessons(self):
        store = self._store()
        l = store.add_structured(self._sig("ModuleNotFoundError: No module named 'x'", False), {}, "t")
        store.record_outcome(l.id, helped=True)
        self.assertGreater(l.confidence, 0.6)
        for _ in range(3):
            store.record_outcome(l.id, helped=False)
        self.assertTrue(l.retired)

    def test_ablation_without_lifecycle_never_retires(self):
        store = self._store("full_nolifecycle")
        l = store.add_structured(self._sig("ModuleNotFoundError: No module named 'x'", False), {}, "t")
        for _ in range(5):
            store.record_outcome(l.id, helped=False)
        self.assertFalse(l.retired)

    def test_noctx_retrieves_the_lesson_full_blocks_on_a_trap(self):
        # Lesson learned on t02 (tabula is a real, installable package); t08 is the trap where the
        # same error comes from a local file named like the package. full blocks it, full_noctx does not.
        idx = load_wheel_index(BENCH / "wheelhouse")
        err = "AttributeError: module 'tabula' has no attribute 'load_csv'"
        learned = extract_signature(err)
        learned.context = compute_context(learned, BENCH / "repos" / "t02", idx)
        trap = extract_signature(err)
        trap.context = compute_context(trap, BENCH / "repos" / "t08", idx)
        got = {}
        for mode in ("full", "full_noctx"):
            store = self._store(mode)
            lesson = store.add_structured(learned, {"fix": "pin tabula<2 in requirements.txt"}, "t02")
            rel, blocked = store.retrieve(trap, err, "")
            got[mode] = ([l.id for l in rel], [l.id for l, _ in blocked], lesson.id)
        rel, blocked, lid = got["full"]
        self.assertEqual((rel, blocked), ([], [lid]))
        rel, blocked, lid = got["full_noctx"]
        self.assertEqual((rel, blocked), ([lid], []))

    def test_no_memory_mode_retrieves_nothing(self):
        store = self._store("none")
        self.assertEqual(store.retrieve(self._sig("KeyError: 'a'", False), "", ""), ([], []))


class TestSandbox(unittest.TestCase):
    def test_offline_install_and_refusals(self):
        from faa.sandbox import Sandbox
        sb = Sandbox(BENCH / "repos" / "t05", Path(tempfile.mkdtemp()) / "w", BENCH / "wheelhouse")
        try:
            r = sb.run("pip install -r requirements.txt")
            self.assertFalse(r["ok"])
            self.assertIn("requires a different Python", r["output"])
            self.assertTrue(sb.run("pip install 'fastnet>=2'")["ok"])
            self.assertIn("REFUSED", sb.run("rm -rf /")["output"])
            self.assertIn("REFUSED", sb.run("python demo.py && echo hi")["output"])
            self.assertIn("ERROR", sb.write_file("../escape.txt", "x"))
            self.assertIn("REFUSED", sb.run("python - <<'PY'\nprint(1)\nPY")["output"])
        finally:
            sb.cleanup()

    def test_reset_env_drops_hand_installed_packages(self):
        # The verifier must not be fooled by a `pip install` that was never written to requirements.txt.
        from faa.sandbox import Sandbox
        sb = Sandbox(BENCH / "repos" / "t06", Path(tempfile.mkdtemp()) / "w", BENCH / "wheelhouse")
        try:
            self.assertTrue(sb.run("pip install vecmath==1.9.0")["ok"])
            self.assertTrue(sb.run("python demo.py")["ok"])
            sb.reset_env()
            self.assertTrue(sb.run("pip install -r requirements.txt")["ok"])
            self.assertFalse(sb.run("python demo.py")["ok"])
            # `python -` with no input must return at once, not wait for the timeout.
            self.assertTrue(sb.run("python -")["ok"])
        finally:
            sb.cleanup()

    def test_reset_env_fast_path_and_fallback(self):
        from faa.sandbox import Sandbox
        sb = Sandbox(BENCH / "repos" / "t06", Path(tempfile.mkdtemp()) / "w", BENCH / "wheelhouse")
        try:
            # Fast path: pip-installed packages are uninstalled without rebuilding the venv.
            self.assertTrue(sb.run("pip install vecmath==1.9.0 colorlite")["ok"])
            sb.reset_env()
            self.assertEqual(sb.env_rebuilds, 0)
            self.assertNotIn("vecmath", sb.run("pip freeze")["output"])
            # Fallback: a module written straight into site-packages (invisible to pip freeze)
            # must not survive either.
            code = ("import sysconfig, pathlib; "
                    "(pathlib.Path(sysconfig.get_paths()['purelib']) / 'sneaky.py').write_text('X = 1')")
            self.assertTrue(sb.run(f'python -c "{code}"')["ok"])
            self.assertTrue(sb.run('python -c "import sneaky"')["ok"])
            sb.reset_env()
            self.assertEqual(sb.env_rebuilds, 1)
            self.assertFalse(sb.run('python -c "import sneaky"')["ok"])
        finally:
            sb.cleanup()


class TestConsole(unittest.TestCase):
    def test_model_text_with_non_cp1252_chars_prints_when_redirected(self):
        # pilot32b died on print() of a reply containing U+2011 with stdout redirected (cp1252 on Windows).
        import os
        import subprocess
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
        code = "import run_experiment as R; R.utf8_console(); print('framekit\\u20112.0 \\u2192 ok')"
        p = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr.decode(errors="replace"))
        self.assertIn("framekit", p.stdout.decode("utf-8"))


class TestTaskOrder(unittest.TestCase):
    def test_each_seed_gets_its_own_order_with_splits_kept(self):
        import json
        from run_experiment import SPLIT_RANK, task_order
        tasks = json.loads((BENCH / "tasks.json").read_text())
        orders = [[t["id"] for t in task_order(tasks, seed)] for seed in range(3)]
        self.assertEqual(len({tuple(o) for o in orders}), 3)                 # different per seed
        self.assertEqual(orders[0], [t["id"] for t in task_order(tasks, 0)])  # same seed, same order
        for seed in range(3):
            ranks = [SPLIT_RANK[t["split"]] for t in task_order(tasks, seed)]
            self.assertEqual(ranks, sorted(ranks))                             # train -> near/trap -> far
            self.assertEqual(sorted(orders[seed]), sorted(t["id"] for t in tasks))
        unshuffled = [t["id"] for t in task_order(tasks, 0, shuffle=False)]
        self.assertEqual(unshuffled, [t["id"] for t in sorted(tasks, key=lambda t: SPLIT_RANK[t["split"]])])


class TestResume(unittest.TestCase):
    def test_resume_skips_done_tasks_and_reruns_aborted(self):
        # Fake sandbox / agent so this runs in a second: only the --resume bookkeeping is tested.
        import json
        import shutil
        import run_experiment as R

        class FakeSandbox:
            def __init__(self, *a, **k):
                pass

            def cleanup(self):
                pass

        ran = []

        def fake_run_task(task, sb, llm, store, **kw):
            ran.append(task["id"])
            store.add_text("trajectory", f"lesson from {task['id']}", task["id"])
            store.save()
            return {"task": task["id"], "family": task["family"], "split": task["split"], "success": True}

        run_name = "test-resume-tmp"
        out = ROOT / "results" / run_name
        shutil.rmtree(out, ignore_errors=True)
        argv, sandbox, rt = sys.argv, R.Sandbox, R.run_task
        R.Sandbox, R.run_task = FakeSandbox, fake_run_task
        try:
            base = ["run_experiment.py", "--llm", "scripted", "--modes", "success_only", "--quiet",
                    "--no-shuffle", "--tasks", "t01", "t02", "t03", "--run", run_name]
            sys.argv = base
            R.main()
            log = out / "success_only_seed0.jsonl"
            # Pretend the run stopped on the quota during t02: t01 done, t02 aborted, t03 not started.
            rows = [json.loads(l) for l in log.read_text().splitlines()]
            log.write_text(json.dumps(rows[0]) + "\n" + json.dumps(
                {"task": "t02", "success": None, "aborted": True}) + "\n")
            ran.clear()
            sys.argv = base + ["--resume"]
            R.main()
            self.assertEqual(ran, ["t02", "t03"])                  # t01 skipped
            rows = [json.loads(l) for l in log.read_text().splitlines()]
            self.assertEqual([r["task"] for r in rows], ["t01", "t02", "t03"])
            self.assertFalse(any(r.get("aborted") for r in rows))
            mem = json.loads((out / "memory_success_only_seed0.json").read_text())
            self.assertEqual(len(mem), 3 + 2)                      # day-1 memory kept, + t02/t03 rerun
            sys.argv = ["run_experiment.py", "--llm", "scripted", "--resume", "--run", "no-such-run"]
            with self.assertRaises(SystemExit):
                R.main()
        finally:
            sys.argv, R.Sandbox, R.run_task = argv, sandbox, rt
            shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
