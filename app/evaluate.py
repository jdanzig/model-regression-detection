"""Run a SUT over the golden set and produce per-case + per-category + overall scores."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from .scorers import get_judge, score_case
from .sut import build_sut

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@dataclass
class CaseResult:
    id: str
    category: str
    score: float
    pred: str
    passed: bool


@dataclass
class EvalReport:
    version: str
    dataset_version: str
    overall: float
    by_category: dict[str, float]
    cases: list[CaseResult] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "dataset_version": self.dataset_version,
            "overall": self.overall,
            "by_category": self.by_category,
            "cases": {c.id: {"category": c.category, "score": c.score, "passed": c.passed}
                      for c in self.cases},
        }


def load_golden(path: str | None = None) -> dict:
    path = path or os.path.join(HERE, "eval", "golden.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def evaluate(version: str, pass_threshold: float = 0.7, use_judge: bool = False) -> EvalReport:
    golden = load_golden()
    sut = build_sut(version)
    judge = get_judge() if use_judge else None

    cases: list[CaseResult] = []
    for c in golden["cases"]:
        pred = sut.answer(c["input"])
        if judge and c["category"] != "safety":
            score = judge.score(c["input"], pred, c["expected"])
        else:
            score = score_case(c["category"], pred, c["expected"])
        cases.append(CaseResult(c["id"], c["category"], score, pred, score >= pass_threshold))

    by_cat: dict[str, list[float]] = {}
    for c in cases:
        by_cat.setdefault(c.category, []).append(c.score)
    by_category = {k: sum(v) / len(v) for k, v in by_cat.items()}
    overall = sum(c.score for c in cases) / len(cases)

    return EvalReport(version, golden["version"], overall, by_category, cases)
