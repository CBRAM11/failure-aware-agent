"""Web UI backend over the real results (skipped when results/main or fastapi is not there)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MAIN = ROOT / "results" / "main"

try:
    from fastapi.testclient import TestClient
    HAVE_FASTAPI = True
except ImportError:
    HAVE_FASTAPI = False


@unittest.skipUnless(HAVE_FASTAPI and any(MAIN.glob("full_seed*.jsonl")), "needs fastapi and results/main")
class TestUIBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ui.backend.app import app
        cls.c = TestClient(app)

    def test_read_endpoints(self):
        for url in ("/api/runs", "/api/tasks", "/api/modes", "/api/overview", "/api/stats",
                    "/api/memory/full/0", "/api/results/full/0", "/api/orders", "/api/graph"):
            self.assertEqual(self.c.get(url).status_code, 200, url)
        self.assertEqual(self.c.get("/api/replay/full/0/t99").status_code, 404)

    def test_stats_match_analyze(self):
        # The UI must show analyze.py's numbers, not its own: full's overall success and the paired diffs.
        s = self.c.get("/api/stats").json()
        full = next(o for o in s["outcomes"] if o["mode"] == "full" and o["split"] == "ALL")
        rows = [r for r in __import__("analyze").load(MAIN) if r.get("mode") == "full" and r.get("success") is not None]
        self.assertAlmostEqual(full["success"]["mean"], sum(r["success"] for r in rows) / len(rows))
        self.assertTrue(all(p["mode"] != "full" for p in s["paired"]))

    def test_replay_rebuilds_the_graph_steps(self):
        # t24 in full seed 0 is a trap: one lesson retrieved, one blocked with the differing repo fact.
        r = self.c.get("/api/replay/full/0/t24").json()
        nodes = [s["node"] for s in r["steps"]]
        self.assertEqual(nodes[0], "verify")
        self.assertEqual(nodes[-1], "learn")
        self.assertIn("tools", nodes)
        mem = next(s for s in r["steps"] if s["kind"] == "memory")
        blocked = mem["blocked"]
        if blocked:  # recorded run blocked a lesson: the differing fact must be shown
            self.assertTrue(any(c["fact"] == "subject_is_local" for b in blocked for c in b.get("conflicts", [])))
        check = next(s for s in r["steps"] if s["node"] == "verify" and s.get("fix_attempt"))
        self.assertIn("diff", check)


if __name__ == "__main__":
    unittest.main()
