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


if __name__ == "__main__":
    unittest.main()
