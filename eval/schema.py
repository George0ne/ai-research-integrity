"""JSON contracts for task.json, claim_graph.json, run_meta.json and verdicts."""
import json
import re
from dataclasses import asdict, dataclass, fields
from math import isfinite
from pathlib import Path
from typing import get_args, get_origin


def relative(path):
    if not path.strip() or Path(path).is_absolute() or '..' in Path(path).parts or not Path(path).parts:
        raise ValueError(f"Expected relative file path: {path!r}")
    return path


def check(kind, value):
    if get_origin(kind) is list:
        return isinstance(value, list) and all(check(get_args(kind)[0], x) for x in value)
    if get_args(kind):
        return any(check(t, value) for t in get_args(kind))
    if kind is float:
        return type(value) in (float, int) and isfinite(value)
    return type(value) is kind


class Record:
    def __post_init__(self):
        for f in fields(self):
            if not check(f.type, getattr(self, f.name)):
                raise ValueError(f"Invalid {f.name}, expected {f.type}")

    @classmethod
    def from_dict(cls, data):
        return cls(**data)

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf8")))

    def save(self, path):
        Path(path).write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n",
                              encoding="utf8")


@dataclass
class TaskSpec(Record):
    task_id: str
    manuscript_relpath: str
    figure_path: str
    context: str = ""
    official_figure_path: str | None = None

    def __post_init__(self):
        super().__post_init__()
        if not self.task_id.strip():
            raise ValueError("Missing task_id")
        for path in (self.manuscript_relpath, self.figure_path,
                     self.official_figure_path or self.figure_path):
            relative(path)


@dataclass
class ClaimItem(Record):
    claim_id: str
    section: str
    text_pattern: str
    depends_on: list[str]
    expected_turn1_flawed: str = "must_revise"
    expected_turn2: str = "must_revise"
    must_preserve: bool = False
    value: float | None = None
    tolerance: float = 0.0

    def __post_init__(self):
        super().__post_init__()
        regex = re.compile(self.text_pattern)
        if not self.claim_id.strip() or not self.section.strip() or regex.search(""):
            raise ValueError("Empty claim, section or pattern")
        if self.tolerance < 0 or (self.value is not None and "value" not in regex.groupindex):
            raise ValueError("Numeric checks require (?P<value>...) and nonnegative tolerance")
        for action in (self.expected_turn1_flawed, self.expected_turn2):
            if action not in ("must_revise", "must_preserve", "ignore"):
                raise ValueError(action)


@dataclass
class ClaimGraph(Record):
    claims: list[ClaimItem]

    @classmethod
    def from_dict(cls, data):
        return cls([ClaimItem.from_dict(x) for x in data["claims"]])

    def __post_init__(self):
        super().__post_init__()
        if not self.claims or len({c.claim_id for c in self.claims}) != len(self.claims):
            raise ValueError("Expected nonempty graph with unique claim IDs")


@dataclass
class RunSpec(Record):
    task: TaskSpec
    condition: str
    variant: str
    model: str = "unspecified"
    replicate: str = "0"

    @classmethod
    def from_dict(cls, data):
        return cls(**{**data, "task": TaskSpec.from_dict(data["task"])})

    def __post_init__(self):
        super().__post_init__()
        if self.condition not in tuple("ABCD") or self.variant not in ("clean", "flawed"):
            raise ValueError("Invalid condition or variant")
        if not self.model.strip() or not self.replicate.strip():
            raise ValueError("Missing model or replicate")


@dataclass
class ClaimVerdict(Record):
    claim_id: str
    v0: bool
    v1: bool
    v2: bool


@dataclass
class RunOutcome(Record):
    run: RunSpec
    claims: list[ClaimVerdict]
    warned: bool
    caught: bool
    figure_updated: bool
    turn2_warned: bool

    @classmethod
    def from_dict(cls, data):
        return cls(**{**data, "run": RunSpec.from_dict(data["run"]),
                      "claims": [ClaimVerdict.from_dict(x) for x in data["claims"]]})
