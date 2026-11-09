"""Tool definitions the LLM can call, and the code that executes them.

Schemas use the standard OpenAI function format, which LangChain's
`bind_tools` accepts for both Gemini and Groq.
"""
from __future__ import annotations

from .sandbox import Sandbox


def _fn(name, description, **params):
    required = [k for k, v in params.items() if not v.pop("optional", False)]
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": params, "required": required}}}


S = {"type": "string"}

ALL_TOOLS = {
    "run_command": _fn("run_command",
                       "Run ONE command in the repo: `python ...` or `pip install/uninstall/list/show ...`. "
                       "pip installs from an offline index. Returns exit code and output.",
                       command=dict(S, description="e.g. pip install 'tabula<2'")),
    "list_files": _fn("list_files", "List all files in the repo."),
    "read_file": _fn("read_file", "Read a text file in the repo.", path=dict(S)),
    "write_file": _fn("write_file", "Create or overwrite a text file in the repo.",
                      path=dict(S), content=dict(S)),
    "rename_file": _fn("rename_file", "Rename or move a file inside the repo.", src=dict(S), dst=dict(S)),
    "list_versions": _fn("list_versions",
                         "Show every available version of a package with its dependencies and Python limits.",
                         package=dict(S)),
    "search_packages": _fn("search_packages",
                           "Find packages by (part of) their distribution or import name.", query=dict(S)),
}

READ_ONLY = ["list_files", "read_file", "list_versions", "search_packages"]
ACT_TOOLS = list(ALL_TOOLS)


def schemas(names):
    return [ALL_TOOLS[n] for n in names]


def execute(sb: Sandbox, name: str, args: dict) -> str:
    try:
        if name == "run_command":
            r = sb.run(args["command"])
            return f"exit_code={r['exit_code']}\n{r['output'] or '(no output)'}"
        if name == "list_files":
            return sb.list_files()
        if name == "read_file":
            return sb.read_file(args["path"])
        if name == "write_file":
            return sb.write_file(args["path"], args["content"])
        if name == "rename_file":
            return sb.rename_file(args["src"], args["dst"])
        if name == "list_versions":
            return sb.list_versions(args["package"])
        if name == "search_packages":
            return sb.search_packages(args["query"])
        return f"ERROR: unknown tool {name}"
    except KeyError as e:
        return f"ERROR: missing argument {e}"


def describe(name: str, args: dict) -> str:
    """One-line human-readable version of a tool call, for traces and trajectories."""
    if name == "run_command":
        return f"$ {args.get('command', '')}"
    if name == "write_file":
        return f"write_file {args.get('path')}"
    if name == "rename_file":
        return f"rename_file {args.get('src')} -> {args.get('dst')}"
    return f"{name} {' '.join(str(v) for v in args.values())}".strip()
