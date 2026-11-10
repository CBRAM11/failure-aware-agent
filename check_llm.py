"""Quick check that your LLM key, model name and tool calling work.

    python check_llm.py            (uses gemini)
    python check_llm.py groq
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FAA_MIN_INTERVAL", "0")
from run_experiment import load_env, utf8_console  # noqa: E402

utf8_console()
load_env()
from faa.llm import make_llm  # noqa: E402
from faa.tools import schemas  # noqa: E402

provider = sys.argv[1] if len(sys.argv) > 1 else "gemini"
llm = make_llm(provider)
print(f"Provider: {provider}   model: {llm.model}")

t0 = time.time()
r = llm.chat([{"role": "user", "content": "Reply with exactly: hello"}], purpose="check")
print(f"1) Plain call OK in {time.time() - t0:.1f}s -> {r['content'][:60]!r}")

t0 = time.time()
r = llm.chat([{"role": "user", "content": "List the files in the repo using the tool."}],
             tools=schemas(["list_files"]), purpose="check")
print(f"2) Tool call {'OK' if r['tool_calls'] else 'NOT USED'} in {time.time() - t0:.1f}s -> {r['tool_calls']}")
print(f"Tokens used: in={llm.tokens_in} out={llm.tokens_out}")
