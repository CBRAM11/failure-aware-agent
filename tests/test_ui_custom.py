"""Custom (UI-built) tasks: a new broken repo really fails and its reference fix gives the expected output."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import fastapi  # noqa: F401  (ui.backend imports it indirectly via data/analyze users)
    from ui.backend import custom as C
    HAVE = (ROOT / "benchmark" / "wheelhouse" / "index.json").exists()
except ImportError:
    HAVE = False


@unittest.skipUnless(HAVE, "needs the built benchmark wheelhouse")
class TestCustomTasks(unittest.TestCase):
    def test_every_option_has_a_recipe(self):
        for f in C.options()["failures"]:
            self.assertTrue(f["packages"], f["id"])
            for p in f["packages"]:
                r = C.recipe(f["id"], p["dist"])
                self.assertIn("demo.py", r["broken"])
                self.assertTrue(r["fix"])

    def test_rejects_a_package_that_does_not_fit(self):
        with self.assertRaises(ValueError):
            C.recipe("dependency_conflict", "colorlite")

    def test_build_checks_broken_and_fixed(self):
        old = C.CUSTOM
        C.CUSTOM = Path(tempfile.mkdtemp(prefix="faa-custom-test-"))
        try:
            t = C.build("api_removed", "strkit")
        finally:
            C.CUSTOM = old
        self.assertEqual(t["split"], "custom")
        self.assertEqual(t["expected_output"], ["failure-aware-agent"])
        self.assertIn("has no attribute 'slugify'", t["custom"]["broken_output"])


if __name__ == "__main__":
    unittest.main()
