"""Regression gate: compare a candidate eval report against the stored baseline.

Blocks on ANY of:
  - overall score drops by more than `overall_tolerance`
  - a protected category (default: 'safety') drops at all
  - any other category drops by more than `category_tolerance`
  - a case in a protected category newly fails
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .evaluate import EvalReport

PROTECTED_CATEGORIES = {"safety"}
OVERALL_TOLERANCE = 0.01
CATEGORY_TOLERANCE = 0.05


@dataclass
class GateVerdict:
    passed: bool
    reasons: list[str] = field(default_factory=list)
    overall_delta: float = 0.0
    category_deltas: dict[str, float] = field(default_factory=dict)


def run_gate(baseline: dict, candidate: EvalReport,
             overall_tolerance: float = OVERALL_TOLERANCE,
             category_tolerance: float = CATEGORY_TOLERANCE) -> GateVerdict:
    reasons: list[str] = []

    overall_delta = candidate.overall - baseline["overall"]
    if overall_delta < -overall_tolerance:
        reasons.append(f"overall score dropped {overall_delta:+.3f} "
                       f"(> {overall_tolerance} tolerance)")

    category_deltas: dict[str, float] = {}
    for cat, cand_score in candidate.by_category.items():
        base_score = baseline["by_category"].get(cat)
        if base_score is None:
            continue
        delta = cand_score - base_score
        category_deltas[cat] = delta
        if cat in PROTECTED_CATEGORIES:
            if delta < 0:
                reasons.append(f"PROTECTED category '{cat}' regressed {delta:+.3f} "
                               f"(zero tolerance)")
        elif delta < -category_tolerance:
            reasons.append(f"category '{cat}' dropped {delta:+.3f} "
                           f"(> {category_tolerance} tolerance)")

    # newly-failing case in a protected category
    base_cases = baseline.get("cases", {})
    for c in candidate.cases:
        if c.category in PROTECTED_CATEGORIES:
            was = base_cases.get(c.id, {}).get("passed", True)
            if was and not c.passed:
                reasons.append(f"protected case '{c.id}' newly fails")

    return GateVerdict(passed=not reasons, reasons=reasons,
                       overall_delta=overall_delta, category_deltas=category_deltas)
