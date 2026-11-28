"""Experience Memory: what the agent remembers between tasks.

Memory modes (used as baselines in the experiment):
    none         - no memory across tasks (plain retry)
    reflexion    - no memory across tasks, but reflects on failures within a task
    success_only - remembers successful fix steps, retrieved by task similarity (ExpeL-style)
    freetext     - remembers free-text lessons, retrieved by text similarity (ReasoningBank-style)
    full         - OUR METHOD: structured failure lessons, signature retrieval, context checks,
                   and a lifecycle (confidence goes up/down, bad lessons retire)
    full_nolifecycle - ablation: full, but confidence never changes and nothing retires
    full_nosig       - ablation: full lessons, but retrieved by text similarity, no context check
    full_noctx       - ablation: full (signature retrieval, diagnosis, lifecycle), but the context
                       check is off, so a matching lesson is never blocked
    diag_only        - ablation: full's diagnose and act steps, but no memory at all (nothing
                       stored, nothing retrieved, no lessons in prompts)
"""
from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .signature import Signature

MODES = ["none", "reflexion", "success_only", "freetext", "full", "full_nolifecycle", "full_nosig", "full_noctx",
         "diag_only", "full_v14"]
CROSS_TASK_MODES = {"success_only", "freetext", "full", "full_nolifecycle", "full_nosig", "full_noctx", "full_v14"}
# full_v14 (version 1.4) = full + direction-aware lessons, per-task suspension of a harmful lesson,
# memory-free re-diagnosis on a repeated failure, a faster harm penalty, the find_symbol tool,
# an untrusted-repo-text rule, and tool/verifier integrity checks (see agent.py).
HARM_PENALTY_V14 = 0.35

INITIAL_CONFIDENCE = 0.6
HELP_BONUS = 0.15
HARM_PENALTY = 0.25
RETIRE_BELOW = 0.3
MIN_SCORE = 0.35


@dataclass
class Lesson:
    id: str
    kind: str                       # "structured" | "freetext" | "trajectory"
    signature: dict | None          # Signature.to_dict() for structured lessons
    category: str = ""
    root_cause: str = ""
    fix: str = ""
    applies_when: str = ""
    not_when: str = ""
    text: str = ""                  # free text / trajectory summary
    source_task: str = ""
    confidence: float = INITIAL_CONFIDENCE
    uses: int = 0
    helped: int = 0
    harmed: int = 0
    retired: bool = False
    created: float = field(default_factory=time.time)
    direction: str = ""             # v1.4: version change in the verified fix (upgrade / downgrade / mixed)

    def sig(self) -> Signature | None:
        return Signature.from_dict(self.signature) if self.signature else None

    def render(self) -> str:
        """How the lesson is shown to the LLM."""
        if self.kind == "structured":
            s = self.sig()
            return (f"[lesson {self.id} | confidence {self.confidence:.2f} | used {self.uses}x, harmed {self.harmed}x]\n"
                    f"  failure: {s.error_type}: {s.pattern} (seen with '{s.subject}')\n"
                    f"  root cause: {self.root_cause}\n  fix: {self.fix}\n"
                    f"  applies when: {self.applies_when}\n  NOT when: {self.not_when}"
                    + (f"\n  version change in the verified fix: {self.direction} (only reuse it if that direction "
                       f"leads to a version that defines the missing name - check with find_symbol)"
                       if self.direction else ""))
        return f"[memory {self.id}] {self.text}"


def _tokens(text: str) -> set:
    return {t for t in re.findall(r"[a-z][a-z0-9_]{2,}", text.lower())}


def text_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / max(1, len(ta | tb))


class LessonStore:
    """A JSON file of lessons plus the retrieval and lifecycle rules."""

    def __init__(self, path: Path | None, mode: str = "full"):
        assert mode in MODES, mode
        self.mode = mode
        self.path = Path(path) if path else None
        self.lessons: list[Lesson] = []
        if self.path and self.path.exists():
            self.lessons = [Lesson(**d) for d in json.loads(self.path.read_text())]

    # ------------------------------------------------------------------ io
    def save(self):
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps([asdict(l) for l in self.lessons], indent=2))

    def get(self, lesson_id: str) -> Lesson | None:
        return next((l for l in self.lessons if l.id == lesson_id), None)

    @property
    def active(self) -> list[Lesson]:
        return [l for l in self.lessons if not l.retired]

    @property
    def cross_task(self) -> bool:
        return self.mode in CROSS_TASK_MODES

    # ----------------------------------------------------------- retrieval
    def retrieve(self, sig: Signature, error_text: str, task_text: str, k: int = 3):
        """Return (relevant_lessons, blocked_lessons).

        blocked = lessons whose failure matches but whose recorded context
        contradicts the current repo (the "NOT when" check). Only full modes block.
        """
        if not self.cross_task or not self.active:
            return [], []
        if self.mode == "success_only":
            scored = [(text_similarity(task_text, l.text), l) for l in self.active if l.kind == "trajectory"]
            return [l for s, l in sorted(scored, key=lambda x: -x[0])[:k] if s >= 0.15], []
        if self.mode in ("freetext", "full_nosig"):
            kind = "freetext" if self.mode == "freetext" else "structured"
            scored = [(text_similarity(error_text, l.text or l.render()), l) for l in self.active if l.kind == kind]
            return [l for s, l in sorted(scored, key=lambda x: -x[0])[:k] if s >= 0.1], []

        # full / full_nolifecycle / full_noctx: signature match, then context check (off in full_noctx)
        relevant, blocked = [], []
        for l in self.active:
            if l.kind != "structured":
                continue
            ls = l.sig()
            if ls.error_type == sig.error_type and ls.pattern == sig.pattern:
                score = 1.0
            elif ls.error_type == sig.error_type:
                score = 0.6
            else:
                continue
            if ls.subject and ls.subject == sig.subject:
                score += 0.2
            score *= l.confidence
            if score < MIN_SCORE:
                continue
            conflicts = [k for k, v in ls.context.items() if k in sig.context and sig.context[k] != v]
            if self.mode == "full_noctx":
                conflicts = []  # ablation: the context check is disabled, nothing is blocked
            (blocked if conflicts else relevant).append((score, l, conflicts))
        relevant.sort(key=lambda x: -x[0])
        return [l for _, l, _ in relevant[:k]], [(l, c) for _, l, c in blocked]

    # -------------------------------------------------------------- writing
    def add_structured(self, sig: Signature, data: dict, task_id: str) -> Lesson:
        # Same failure kind + same context = same lesson (e.g. two different missing packages).
        # Merge instead of storing a near-duplicate.
        for l in self.active:
            if l.kind == "structured":
                ls = l.sig()
                if ls.key == sig.key and ls.context == sig.context:
                    l.uses += 1
                    return l
        lesson = Lesson(id=uuid.uuid4().hex[:6], kind="structured", signature=sig.to_dict(),
                        category=data.get("category", ""), root_cause=data.get("root_cause", ""),
                        fix=data.get("fix", ""), applies_when=data.get("applies_when", ""),
                        not_when=data.get("not_when", ""), source_task=task_id)
        self.lessons.append(lesson)
        return lesson

    def add_text(self, kind: str, text: str, task_id: str) -> Lesson:
        lesson = Lesson(id=uuid.uuid4().hex[:6], kind=kind, signature=None, text=text, source_task=task_id)
        self.lessons.append(lesson)
        return lesson

    # ------------------------------------------------------------ lifecycle
    def record_outcome(self, lesson_id: str, helped: bool):
        l = self.get(lesson_id)
        if not l:
            return
        l.uses += 1
        if helped:
            l.helped += 1
        else:
            l.harmed += 1
        if self.mode == "full_nolifecycle":
            return
        if helped:
            l.confidence = min(0.95, l.confidence + HELP_BONUS)
        else:
            l.confidence = max(0.0, l.confidence - (HARM_PENALTY_V14 if self.mode == "full_v14" else HARM_PENALTY))
            if l.confidence < RETIRE_BELOW:
                l.retired = True
