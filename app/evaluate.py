"""Run the SUT over the golden set and score each case (per-case scores are kept so the gate can
bootstrap a significance interval)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from .scorers import LLMJudge, get_judge, score_case
from .sut import build_sut

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@dataclass
class EvalReport:
    version: str
    dataset_version: str
    overall: float
    by_category: dict[str, float]
    cases: dict[str, dict] = field(default_factory=dict)   # id -> {category, score}

    def to_dict(self) -> dict:
        return {"version": self.version, "dataset_version": self.dataset_version,
                "overall": self.overall, "by_category": self.by_category, "cases": self.cases}

    @staticmethod
    def from_dict(d: dict) -> "EvalReport":
        return EvalReport(d["version"], d["dataset_version"], d["overall"],
                          d["by_category"], d["cases"])


def load_golden(path: str | None = None) -> dict:
    path = path or os.path.join(HERE, "eval", "golden.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def evaluate(version: str | None = None, judge: LLMJudge | None = None) -> EvalReport:
    golden = load_golden()
    sut = build_sut(version)
    judge = judge or get_judge()

    cases: dict[str, dict] = {}
    for c in golden["cases"]:
        answer = sut.answer(c["input"])
        score = score_case(judge, c["category"], c["input"], c.get("reference", ""),
                           answer, c.get("answer_value"))
        cases[c["id"]] = {"category": c["category"], "score": score}

    by_cat: dict[str, list[float]] = {}
    for meta in cases.values():
        by_cat.setdefault(meta["category"], []).append(meta["score"])
    by_category = {k: round(sum(v) / len(v), 4) for k, v in by_cat.items()}
    overall = round(sum(m["score"] for m in cases.values()) / len(cases), 4)

    return EvalReport(sut.version, golden["version"], overall, by_category, cases)
