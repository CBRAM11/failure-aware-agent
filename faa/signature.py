"""Failure signatures: turn a messy error log into a small, comparable key.

A signature has
    error_type : e.g. ModuleNotFoundError, DependencyConflict, PythonVersionMismatch
    pattern    : the error message with names replaced by placeholders
                 ("module <pkg> has no attribute <name>")
    subject    : the main thing the error is about (a package, module or file)
    context    : yes/no facts about the repo that decide whether a lesson applies
                 (e.g. "is the subject a local file?")

Two failures with the same error_type + pattern are "the same kind of failure",
even when they involve different packages. That is what lets a lesson transfer.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Signature:
    error_type: str
    pattern: str
    subject: str = ""
    message: str = ""
    context: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.error_type}|{self.pattern}"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Signature":
        return cls(**d)


# Order matters: pip errors first, then Python tracebacks (most specific first).
_RULES = [
    ("PythonVersionMismatch", r"Package '([^']+)' requires a different Python",
     "package <pkg> requires a different python"),
    ("PythonVersionMismatch", r"require a different python version.*?\n.*?No matching distribution found for ([A-Za-z0-9_.\-]+)",
     "package <pkg> requires a different python"),
    ("DependencyConflict", r"Cannot install (.+?) because these package versions have conflicting dependencies",
     "conflicting dependencies"),
    ("DependencyConflict", r"ResolutionImpossible", "conflicting dependencies"),
    ("PackageNotFound", r"No matching distribution found for ([A-Za-z0-9_.\-]+)",
     "no distribution named <pkg>"),
    ("ModuleNotFoundError", r"ModuleNotFoundError: No module named '([^'.]+)[^']*'",
     "no module named <mod>"),
    ("ImportError", r"ImportError: cannot import name '([^']+)' from '([^']+)'",
     "cannot import name <name> from <pkg>"),
    ("AttributeError", r"AttributeError: module '([^']+)' has no attribute '([^']+)'",
     "module <pkg> has no attribute <name>"),
    ("FileNotFoundError", r"FileNotFoundError: .*?No such file or directory: '([^']+)'",
     "no such file <path>"),
    ("KeyError", r"KeyError: '([^']+)'", "missing key <key>"),
    # Written by the verifier when the demo exits 0 but does not print the expected results.
    ("WrongOutput", r"\[verifier\] [^\n]*expected output line\(s\) missing", "expected output missing"),
]


def _subject(error_type: str, groups: tuple) -> str:
    if not groups:
        return ""
    if error_type == "ImportError":
        return groups[1]  # the package, not the function name
    if error_type == "DependencyConflict":
        pkgs = re.findall(r"([A-Za-z][A-Za-z0-9_\-]*)==", groups[0])
        return ",".join(sorted(set(pkgs)))
    return groups[0]


def extract_signature(output: str) -> Signature:
    """Find the most informative error in a command's combined stdout/stderr."""
    for error_type, regex, pattern in _RULES:
        m = re.search(regex, output, re.S)
        if m:
            return Signature(error_type, pattern, _subject(error_type, m.groups()),
                             message=m.group(0).splitlines()[-1][:300])
    # Fallback: last "SomethingError: message" line of a traceback.
    lines = [l for l in output.strip().splitlines() if re.match(r"^[A-Za-z_.]+(Error|Exception)\b", l)]
    if lines:
        last = lines[-1]
        etype = last.split(":")[0].split(".")[-1]
        generic = re.sub(r"'[^']*'|\"[^\"]*\"|\d+", "<x>", last.split(":", 1)[-1]).strip().lower()
        return Signature(etype, generic[:120], message=last[:300])
    return Signature("UnknownError", "unrecognized failure", message=output.strip()[-300:])


def compute_context(sig: Signature, repo: Path, wheel_index: dict) -> dict:
    """Facts about the repo that decide whether an old lesson still applies.

    These are what make "applies when / not when" checkable instead of vibes:
      subject_is_local      - a file or folder in the repo has the subject's name
                              (=> it's a local module, or it shadows a real package)
      subject_is_installable - a package with that import name exists in the index
      example_file_exists   - for a missing file, a *.example.* template exists
    """
    ctx: dict = {}
    subj = sig.subject.split(",")[0]
    if not subj:
        return ctx
    if sig.error_type == "FileNotFoundError":
        p = Path(subj)
        stem, suffix = p.stem, p.suffix
        candidates = list(repo.rglob(f"{stem}.example{suffix}")) + list(repo.rglob(f"{stem}.sample{suffix}"))
        ctx["example_file_exists"] = bool(candidates)
        return ctx
    name = subj.replace("-", "_")
    local = [repo / f"{name}.py", repo / name]
    ctx["subject_is_local"] = any(p.exists() for p in local)
    modules = {v["module"] for v in wheel_index.values()}
    dists = {d.replace("-", "_") for d in wheel_index}
    ctx["subject_is_installable"] = name in modules or name in dists
    return ctx


def load_wheel_index(wheelhouse: Path) -> dict:
    f = Path(wheelhouse) / "index.json"
    return json.loads(f.read_text()) if f.exists() else {}
