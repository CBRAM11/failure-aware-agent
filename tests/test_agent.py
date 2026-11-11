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

        class RecordingLLM(ScriptedLLM):
            learn_prompts = []

            def chat(self, messages, tools=None, purpose="act"):
                if purpose == "learn":
                    self.learn_prompts.append(messages[-1]["content"])
                return super().chat(messages, tools, purpose)

        tasks = {t["id"]: t for t in json.loads((BENCH / "tasks.json").read_text())}
        tmp = Path(tempfile.mkdtemp())
        llm, store = RecordingLLM(), LessonStore(tmp / "mem.json", mode="full")

        def run(tid):
            sb = Sandbox(BENCH / tasks[tid]["repo"], tmp / tid, BENCH / "wheelhouse")
            try:
                return run_task(tasks[tid], sb, llm, store, verbose=False)
            finally:
                sb.cleanup()

        first = run("t02")                       # learns: API removed -> pin older version
        self.assertTrue(first["success"])
        self.assertEqual(len(store.active), 1)
        # The learn step sees the real change, not just "write_file requirements.txt".
        self.assertIn("+tabula<2", llm.learn_prompts[-1])
        self.assertIn("-tabula", llm.learn_prompts[-1])
        near = run("t06")                        # same kind of failure, different package
        self.assertTrue(near["success"])
        self.assertTrue(near["retrieved"])
        trap = run("t08")                        # same error, but a local file shadows the package
        self.assertTrue(trap["blocked"])
        self.assertTrue(trap["success"])
        self.assertFalse(any(r["modified_demo"] for r in (first, near, trap)))
        self.assertGreater(first["tokens"], -1)
        self.assertIn("rename tabula.py -> tabula_helpers.py", llm.learn_prompts[-1])

    def test_diag_only_diagnoses_but_keeps_no_memory(self):
        # diag_only = full's diagnose + act steps with no memory: it must diagnose every failed attempt,
        # never call learn, store nothing and show no lessons, even on a task that full would learn from.
        from faa.agent import run_task
        from faa.llm import ScriptedLLM
        from faa.memory import LessonStore
        from faa.sandbox import Sandbox

        class RecordingLLM(ScriptedLLM):
            seen = []

            def chat(self, messages, tools=None, purpose="act"):
                self.seen.append((purpose, "\n".join(str(m.get("content", "")) for m in messages)))
                return super().chat(messages, tools, purpose)

        tasks = {t["id"]: t for t in json.loads((BENCH / "tasks.json").read_text())}
        tmp = Path(tempfile.mkdtemp())
        llm, store = RecordingLLM(), LessonStore(tmp / "mem.json", mode="diag_only")
        results = []
        for tid in ("t02", "t06"):                 # full learns on t02 and reuses it on t06
            sb = Sandbox(BENCH / tasks[tid]["repo"], tmp / tid, BENCH / "wheelhouse")
            try:
                results.append(run_task(tasks[tid], sb, llm, store, verbose=False))
            finally:
                sb.cleanup()
        self.assertTrue(all(r["success"] for r in results))
        purposes = [p for p, _ in llm.seen]
        self.assertIn("diagnose", purposes)
        self.assertNotIn("learn", purposes)
        self.assertEqual(store.lessons, [])
        self.assertFalse(any(r["retrieved"] or r["blocked"] or r["stored"] for r in results))
        self.assertTrue(all(r["diagnoses"] for r in results))
        # The lesson blocks of the diagnose and act prompts never appear (the prompts' instructions may
        # still mention lessons in general).
        for marker in ("PAST LESSONS THAT MATCH", "LESSONS FROM PAST TASKS", "[lesson "):
            self.assertFalse(any(marker in text for _, text in llm.seen), marker)

    def test_read_only_calls_have_their_own_cap(self):
        # The t08 failure mode seen with gpt-oss: lots of reading before the fix. Reads must not use
        # up the act step limit, extra reads past the cap are skipped, and the fix still happens.
        from faa.agent import run_task
        from faa.memory import LessonStore
        from faa.sandbox import Sandbox

        reads = [("list_files", {}), ("read_file", {"path": "demo.py"}), ("read_file", {"path": "tabula.py"}),
                 ("read_file", {"path": "requirements.txt"}), ("search_packages", {"query": "tabula"}),
                 ("list_versions", {"package": "tabula"}), ("read_file", {"path": "data.csv"}),
                 ("read_file", {"path": "README.md"})]                       # 8 reads: 2 over the cap

        class ReaderLLM:
            provider, model = "reader", "reader"
            calls = tokens_in = tokens_out = 0
            act_prompts = []
            offered = []          # tool names offered on each act call
            learn_prompt = ""

            def chat(self, messages, tools=None, purpose="act"):
                self.calls += 1
                if purpose == "diagnose":
                    return {"content": '{"category": "local_shadowing"}', "tool_calls": []}
                if purpose == "learn":
                    self.learn_prompt = messages[-1]["content"]
                    return {"content": "{}", "tool_calls": []}
                self.act_prompts.append(messages)
                self.offered.append({t["function"]["name"] for t in tools})
                step = sum(m["role"] == "assistant" for m in messages)
                if step < len(reads):
                    name, args = reads[step]
                elif step == len(reads):
                    name, args = "rename_file", {"src": "tabula.py", "dst": "tabula_helpers.py"}
                else:
                    return {"content": "done", "tool_calls": []}
                return {"content": "", "tool_calls": [{"id": f"c{step}", "name": name, "args": args}]}

        task = next(t for t in json.loads((BENCH / "tasks.json").read_text()) if t["id"] == "t08")
        tmp = Path(tempfile.mkdtemp())
        sb = Sandbox(BENCH / task["repo"], tmp / "t08", BENCH / "wheelhouse")
        llm = ReaderLLM()
        try:
            res = run_task(task, sb, llm, LessonStore(tmp / "m.json", mode="full"), verbose=False)
        finally:
            sb.cleanup()
        self.assertTrue(res["success"])
        self.assertEqual(res["retries"], 1)                       # fixed in the first attempt
        self.assertEqual(res["tool_calls"], 6 + 1)                # 6 reads run, 2 skipped, 1 rename
        self.assertEqual(sum(e.startswith("[act-skip]") for e in res["events"]), 2)
        self.assertIn("Repo files:", llm.act_prompts[0][1]["content"])
        # Only the last 2 tool results are sent in full; older ones are one line.
        last = llm.act_prompts[-1]
        tool_msgs = [m["content"] for m in last if m["role"] == "tool"]
        self.assertTrue(all(c.startswith("[older result shortened") or "\n" not in c.strip()
                            for c in tool_msgs[:-2]))
        self.assertGreaterEqual(sum(c.startswith("[older result shortened") for c in tool_msgs), 3)
        self.assertIn("rename tabula.py -> tabula_helpers.py", llm.learn_prompt)
        # The read-only tools are offered for the first 6 act calls only; after the 6th read
        # just write_file, rename_file and run_command remain.
        from faa.tools import READ_ONLY
        self.assertTrue(all(set(READ_ONLY) <= names for names in llm.offered[:6]))
        self.assertTrue(llm.offered[6:])
        self.assertTrue(all(names == {"write_file", "rename_file", "run_command"} for names in llm.offered[6:]))

    def test_hidden_tool_call_is_asked_again(self):
        # After the cap the model may still call read_file; Groq then rejects the reply. That must not be
        # taken as the final answer: the model is told which tools are available and asked again.
        from faa.agent import act_tools_for
        from faa.llm import LangChainLLM
        from faa.tools import schemas

        class Resp:
            content, usage_metadata = "", {}
            tool_calls = [{"name": "rename_file", "args": {"src": "a.py", "dst": "b.py"}, "id": "r1"}]

        class Err(Exception):
            body = {"error": {"code": "tool_use_failed",
                              "failed_generation": '{"name": "read_file", "arguments": {"path": "x.py"}}'}}

        class FakeModel:
            seen = []

            def bind_tools(self, tools):
                return self

            def invoke(self, msgs):
                self.seen.append(msgs)
                if len(self.seen) == 1:
                    raise Err("Error code: 400 - tool_use_failed: attempted to call tool 'read_file' "
                              "which was not in request.tools")
                return Resp()

        llm = LangChainLLM.__new__(LangChainLLM)
        llm.provider, llm.model, llm.chat_model = "groq", "fake", FakeModel()
        llm.min_interval, llm._last, llm.calls, llm.tokens_in, llm.tokens_out = 0, 0.0, 0, 0, 0
        out = llm.chat([{"role": "user", "content": "fix it"}], tools=schemas(act_tools_for(6, 6)))
        self.assertEqual(out["tool_calls"][0]["name"], "rename_file")
        self.assertIn("'read_file' is not available now", llm.chat_model.seen[1][-1].content)

    def test_persistent_hidden_tool_calls_end_the_turn_instead_of_crashing(self):
        # pilot32b, t31: gpt-oss called hidden read tools 6 times in a row; the task crashed.
        from faa.agent import act_tools_for
        from faa.llm import LangChainLLM
        from faa.tools import schemas

        class Err(Exception):
            body = {"error": {"code": "tool_use_failed",
                              "failed_generation": '{"name": "search_packages", "arguments": {"query": "x"}}'}}

        class AlwaysHidden:
            calls = 0

            def bind_tools(self, tools):
                return self

            def invoke(self, msgs):
                self.calls += 1
                raise Err("Error code: 400 - tool_use_failed: attempted to call tool 'search_packages' "
                          "which was not in request.tools")

        llm = LangChainLLM.__new__(LangChainLLM)
        llm.provider, llm.model, llm.chat_model = "groq", "fake", AlwaysHidden()
        llm.min_interval, llm._last, llm.calls, llm.tokens_in, llm.tokens_out = 0, 0.0, 0, 0, 0
        out = llm.chat([{"role": "user", "content": "fix it"}], tools=schemas(act_tools_for(6, 6)))
        self.assertEqual(out, {"content": "", "tool_calls": []})
        self.assertEqual(llm.chat_model.calls, 6)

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


@unittest.skipUnless(HAVE_LANGGRAPH, "pip install -r requirements.txt first")
class TestFairScoringAndInstallNote(unittest.TestCase):
    def test_lesson_scoring_ignores_attempts_that_change_no_files(self):
        from faa.agent import run_task
        from faa.memory import LessonStore
        from faa.prompts import HAND_INSTALL_NOTE
        from faa.sandbox import Sandbox
        from faa.signature import extract_signature

        tmp = Path(tempfile.mkdtemp())
        store = LessonStore(tmp / "m.json", mode="full")
        sig = extract_signature("AttributeError: module 'vecmath' has no attribute 'float_'")
        sig.context = {"subject_is_local": False, "subject_is_installable": True}
        lesson = store.add_structured(sig, {"fix": "Pin the package in requirements.txt, e.g. tabula<2."}, "t02")
        start = lesson.confidence

        plan = {  # fix attempt -> tool calls, one per act turn
            1: [("run_command", {"command": "pip install vecmath==1.9.0"}),          # env only: neutral
                ("run_command", {"command": 'python -c "print(1)"'})],               # inspection: a read
            2: [("write_file", {"path": "requirements.txt", "content": "vecmath\n# tried\n"})],  # harmed
            3: [("write_file", {"path": "requirements.txt", "content": "vecmath==1.9.0\n"}),     # helped
                ("run_command", {"command": "pip install -r requirements.txt"})],
        }

        class PlanLLM:
            provider, model = "plan", "plan"
            calls = tokens_in = tokens_out = 0
            act_calls = []

            def chat(self, messages, tools=None, purpose="act"):
                self.calls += 1
                if purpose == "diagnose":
                    return {"content": '{"category": "api_removed"}', "tool_calls": []}
                if purpose == "learn":
                    return {"content": "{}", "tool_calls": []}
                self.act_calls.append(messages)
                attempt = int(messages[1]["content"].split("Check #")[1].split()[0])
                step = sum(m["role"] == "assistant" for m in messages)
                if step < len(plan[attempt]):
                    name, args = plan[attempt][step]
                    return {"content": "", "tool_calls": [{"id": f"{attempt}-{step}", "name": name, "args": args}]}
                return {"content": "done", "tool_calls": []}

        task = next(t for t in json.loads((BENCH / "tasks.json").read_text()) if t["id"] == "t06")
        sb = Sandbox(BENCH / task["repo"], tmp / "t06", BENCH / "wheelhouse")
        llm = PlanLLM()
        try:
            res = run_task(task, sb, llm, store, verbose=False)
        finally:
            sb.cleanup()

        self.assertTrue(res["success"])
        self.assertEqual(res["retries"], 3)
        # 5. attempt 1 changed no repo files -> neutral; attempt 2 changed files and failed -> harmed;
        #    attempt 3 fixed it -> helped.
        self.assertEqual((res["neutral"], res["harmed"], res["helped"]), ([lesson.id], [lesson.id], [lesson.id]))
        self.assertEqual(len(res["confidence_changes"]), 3)
        self.assertIn("neutral", res["confidence_changes"][0])
        from faa.memory import HARM_PENALTY, HELP_BONUS
        self.assertAlmostEqual(store.get(lesson.id).confidence, start - HARM_PENALTY + HELP_BONUS)
        # Each attempt's diff is saved: nothing, the wrong edit, the real fix.
        diffs = [d["diff"] for d in res["attempt_diffs"]]
        self.assertEqual(diffs[0], "")
        self.assertIn("+# tried", diffs[1])
        self.assertIn("+vecmath==1.9.0", diffs[2])

        # 7. A hand install gets the note; `pip install -r requirements.txt` does not.
        tool_results = {m["tool_call_id"]: m["content"] for msgs in llm.act_calls for m in msgs if m["role"] == "tool"}
        self.assertIn(HAND_INSTALL_NOTE, tool_results["1-0"])
        self.assertNotIn(HAND_INSTALL_NOTE, tool_results["3-1"])
        # The inspection-only `python -c` counted as a read, so it is not listed as a tried fix.
        attempt2_prompt = next(m[1]["content"] for m in llm.act_calls if "Check #2" in m[1]["content"])
        self.assertIn("$ pip install vecmath==1.9.0", attempt2_prompt)
        self.assertNotIn('python -c', attempt2_prompt)

    def test_crash_keeps_partial_result(self):
        from faa.agent import run_task
        from faa.memory import LessonStore
        from faa.sandbox import Sandbox

        class CrashLLM:
            provider, model = "crash", "crash"
            calls = tokens_in = tokens_out = 0

            def chat(self, messages, tools=None, purpose="act"):
                if purpose == "diagnose":
                    return {"content": '{"category": "local_shadowing"}', "tool_calls": []}
                raise RuntimeError("Error code: 400 - provider broke")

        task = next(t for t in json.loads((BENCH / "tasks.json").read_text()) if t["id"] == "t08")
        tmp = Path(tempfile.mkdtemp())
        sb = Sandbox(BENCH / task["repo"], tmp / "t08", BENCH / "wheelhouse")
        try:
            with self.assertRaises(RuntimeError) as ctx:
                run_task(task, sb, CrashLLM(), LessonStore(tmp / "m.json", mode="full"), verbose=False)
        finally:
            sb.cleanup()
        partial = ctx.exception.faa_partial
        self.assertEqual(partial["retries"], 1)
        self.assertEqual(partial["diagnoses"], ["local_shadowing"])
        self.assertTrue(any(e.startswith("[verify] FAIL #1") for e in partial["events"]))


def make_plan_llm(plan: dict, category: str):
    """Fake LLM: diagnoses `category`; in fix attempt N makes the tool calls plan[N] (one per turn);
    records act prompts and learn prompts."""
    class PlanLLM:
        provider, model = "plan", "plan"
        calls = tokens_in = tokens_out = 0

        def __init__(self):
            self.act_calls, self.learn_prompts = [], []

        def chat(self, messages, tools=None, purpose="act"):
            self.calls += 1
            if purpose == "diagnose":
                return {"content": json.dumps({"category": category}), "tool_calls": []}
            if purpose == "learn":
                self.learn_prompts.append(messages[-1]["content"])
                return {"content": "{}", "tool_calls": []}
            self.act_calls.append(messages)
            attempt = int(messages[1]["content"].split("Check #")[1].split()[0])
            step = sum(m["role"] == "assistant" for m in messages)
            calls = plan.get(attempt, [])
            if step < len(calls):
                name, args = calls[step]
                return {"content": "", "tool_calls": [{"id": f"{attempt}-{step}", "name": name, "args": args}]}
            return {"content": "done", "tool_calls": []}
    return PlanLLM()


def run_planned(tid, plan, category, store=None, **kw):
    from faa.agent import run_task
    from faa.memory import LessonStore
    from faa.sandbox import Sandbox
    task = next(t for t in json.loads((BENCH / "tasks.json").read_text()) if t["id"] == tid)
    tmp = Path(tempfile.mkdtemp())
    store = store or LessonStore(tmp / "m.json", mode="full")
    sb = Sandbox(BENCH / task["repo"], tmp / tid, BENCH / "wheelhouse")
    llm = make_plan_llm(plan, category)
    try:
        return run_task(task, sb, llm, store, verbose=False, **kw), llm, store
    finally:
        sb.cleanup()


@unittest.skipUnless(HAVE_LANGGRAPH, "pip install -r requirements.txt first")
class TestV11(unittest.TestCase):
    def test_changed_failure_is_neutral_and_failed_task_harms_used_lessons(self):
        from faa.memory import HARM_PENALTY, LessonStore
        from faa.signature import extract_signature
        store = LessonStore(Path(tempfile.mkdtemp()) / "m.json", mode="full")
        sig = extract_signature("AttributeError: module 'vecmath' has no attribute 'float_'")
        sig.context = {"subject_is_local": False, "subject_is_installable": True}
        lesson = store.add_structured(sig, {"fix": "Pin it, e.g. tabula<2."}, "t02")
        start = lesson.confidence
        # Attempt 1 pins a version that does not exist: the failure changes (AttributeError ->
        # PackageNotFound). That is neither proof of help nor of harm -> neutral. The task then runs out
        # of attempts, so the lesson used in it gets one "harmed".
        plan = {1: [("write_file", {"path": "requirements.txt", "content": "vecmath==9.9.9\n"})]}
        res, _, store = run_planned("t06", plan, "api_removed", store=store, max_attempts=2)
        self.assertFalse(res["success"])
        self.assertEqual(res["neutral"], [lesson.id])
        self.assertEqual(res["helped"], [])
        self.assertEqual(res["harmed"], [lesson.id])
        self.assertIn("failure changed to a different one", res["confidence_changes"][0])
        self.assertTrue(res["confidence_changes"][-1].startswith("task failed:"))
        self.assertAlmostEqual(store.get(lesson.id).confidence, start - HARM_PENALTY)

    def test_code_fix_recorded_and_demo_ok_listed_last(self):
        fixed = ("import sys, os\nsys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))\n"
                 "from mylib.core import run\n\nprint(run())\nprint('DEMO OK')\n")
        res, llm, _ = run_planned("t12", {1: [("write_file", {"path": "scripts/run.py", "content": fixed})]},
                                  "local_import")
        self.assertTrue(res["success"])
        self.assertTrue(res["code_fix"])
        self.assertEqual(res["code_files"], ["scripts/run.py"])
        self.assertTrue(res["modified_demo"])                       # reported, not treated as failure
        self.assertIn("+sys.path.insert", res["final_diff"])
        prompt = llm.act_calls[0][1]["content"]
        self.assertIn("the order of the lines does not matter", prompt)
        self.assertIn("pipeline ran\nDEMO OK", prompt)              # expected lines first, DEMO OK last
        self.assertIn("Do not edit the demo's print statements", prompt)

    def test_rename_is_not_a_code_fix(self):
        res, _, _ = run_planned("t08", {1: [("rename_file", {"src": "tabula.py", "dst": "tabula_helpers.py"})]},
                                "local_shadowing")
        self.assertTrue(res["success"])
        self.assertFalse(res["code_fix"])
        self.assertFalse(res["modified_demo"])

    def test_learn_step_sees_commands_and_files_they_created(self):
        res, llm, _ = run_planned("t16", {1: [("run_command", {"command": "python scripts/prepare_data.py"})]},
                                  "missing_data")
        self.assertTrue(res["success"])
        self.assertFalse(res["code_fix"])                           # data file, not code
        self.assertIn("$ python scripts/prepare_data.py -> exit 0 (created/changed: data/train.csv)",
                      llm.learn_prompts[-1])


class TestNoToolsRecovery(unittest.TestCase):
    def test_tool_call_without_tools_is_asked_again(self):
        from faa.llm import NO_TOOLS_REMINDER, LangChainLLM

        class Resp:
            content, tool_calls, usage_metadata = '{"category": "local_shadowing"}', [], {}

        class FakeModel:
            seen = []

            def invoke(self, msgs):
                self.seen.append(msgs)
                if len(self.seen) == 1:
                    raise RuntimeError("Error code: 400 - {'error': {'message': 'Tool choice is none, but model "
                                       "called a tool', 'code': 'tool_use_failed'}}")
                return Resp()

        llm = LangChainLLM.__new__(LangChainLLM)
        llm.provider, llm.model, llm.chat_model = "groq", "fake", FakeModel()
        llm.min_interval, llm._last, llm.calls, llm.tokens_in, llm.tokens_out = 0, 0.0, 0, 0, 0
        out = llm.chat([{"role": "user", "content": "Reply with the JSON now."}], purpose="diagnose")
        self.assertEqual(out["content"], '{"category": "local_shadowing"}')
        self.assertEqual(len(llm.chat_model.seen), 2)
        self.assertEqual(llm.chat_model.seen[1][-1].content, NO_TOOLS_REMINDER)


if __name__ == "__main__":
    unittest.main()
