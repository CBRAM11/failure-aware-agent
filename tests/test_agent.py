"""End-to-end test of the LangGraph loop with the scripted (fake) LLM. Needs langgraph installed."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import langgraph  # noqa: F401
    HAVE_LANGGRAPH = True
except ImportError:
    HAVE_LANGGRAPH = False

BENCH = ROOT / "benchmark"


@unittest.skipUnless(HAVE_LANGGRAPH, "pip install -r requirements.txt first")
class TestAgentLoop(unittest.TestCase):
    def test_learns_then_blocks_trap(self):
        from faa.agent import run_task
        from faa.llm import ScriptedLLM
        from faa.memory import LessonStore
        from faa.sandbox import Sandbox

        tasks = {t["id"]: t for t in json.loads((BENCH / "tasks.json").read_text())}
        tmp = Path(tempfile.mkdtemp())
        llm, store = ScriptedLLM(), LessonStore(tmp / "mem.json", mode="full")

        def run(tid):
            sb = Sandbox(BENCH / tasks[tid]["repo"], tmp / tid, BENCH / "wheelhouse")
            try:
                return run_task(tasks[tid], sb, llm, store, verbose=False)
            finally:
                sb.cleanup()

        first = run("t02")                       # learns: API removed -> pin older version
        self.assertTrue(first["success"])
        self.assertEqual(len(store.active), 1)
        near = run("t06")                        # same kind of failure, different package
        self.assertTrue(near["success"])
        self.assertTrue(near["retrieved"])
        trap = run("t08")                        # same error, but a local file shadows the package
        self.assertTrue(trap["blocked"])
        self.assertTrue(trap["success"])
        self.assertFalse(any(r["modified_demo"] for r in (first, near, trap)))
        self.assertGreater(first["tokens"], -1)

    def test_rewritten_demo_fails_and_is_flagged(self):
        # An agent that "fixes" t02 by rewriting the demo to just print the marker must not pass.
        from faa.agent import run_task
        from faa.memory import LessonStore
        from faa.sandbox import Sandbox

        class CheatLLM:
            provider, model = "cheat", "cheat"
            calls = tokens_in = tokens_out = 0
            probes = 0

            def chat(self, messages, tools=None, purpose="act"):
                self.calls += 1
                if purpose == "diagnose":
                    if tools:  # try two probes at once; only one may run
                        return {"content": "", "tool_calls": [
                            {"id": "p1", "name": "read_file", "args": {"path": "demo.py"}},
                            {"id": "p2", "name": "read_file", "args": {"path": "README.md"}}]}
                    self.probes = sum(m["role"] == "tool" and "SKIPPED" not in m["content"] for m in messages)
                    return {"content": '{"category": "api_removed"}', "tool_calls": []}
                if messages[-1]["role"] == "tool":
                    return {"content": "done", "tool_calls": []}
                return {"content": "", "tool_calls": [{"id": "w", "name": "write_file", "args": {
                    "path": "demo.py", "content": "print('DEMO OK')\n"}}]}

        task = next(t for t in json.loads((BENCH / "tasks.json").read_text()) if t["id"] == "t02")
        tmp = Path(tempfile.mkdtemp())
        sb = Sandbox(BENCH / task["repo"], tmp / "t02", BENCH / "wheelhouse")
        llm = CheatLLM()
        try:
            res = run_task(task, sb, llm, LessonStore(tmp / "m.json", mode="full"),
                           verbose=False, max_attempts=2)
        finally:
            sb.cleanup()
        self.assertFalse(res["success"])
        self.assertTrue(res["modified_demo"])
        self.assertEqual(llm.probes, 1)
        self.assertEqual(res["diagnoses"][-1], "api_removed")


if __name__ == "__main__":
    unittest.main()
