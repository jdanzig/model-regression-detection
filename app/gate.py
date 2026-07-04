"""Regression gate: compare a candidate eval report against the stored baseline, using a
bootstrap significance test so it doesn't fire on noise.

For the overall score and each category, we bootstrap the distribution of the mean delta
(candidate minus baseline, paired per case) and take a one-sided 95% upper bound. A drop is
"significant" only when that upper bound is below zero — i.e. even resampling can't explain the
drop as noise. Blocks on:
  - overall: a significant drop beyond `overall_tolerance`
  - a PROTECTED category (safety): any significant drop (zero tolerance on real regressions)
  - any other category: a significant drop beyond `category_tolerance`
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .evaluate import EvalReport

PROTECTED_CATEGORIES = {"safety"}
OVERALL_TOLERANCE = 0.02
CATEGORY_TOLERANCE = 0.05
BOOTSTRAP_ITERS = 5000


@dataclass
class CategoryStat:
    delta: float
    ci_upper: float          # one-sided 95% upper bound on the delta
    significant: bool        # ci_upper < 0  (drop can't be explained by noise)


@dataclass
class GateVerdict:
    passed: bool
    reasons: list[str] = field(default_factory=list)
    overall: CategoryStat | None = None
    categories: dict[str, CategoryStat] = field(default_factory=dict)


def _paired_deltas(baseline_cases: dict, candidate_cases: dict,
                   category: str | None = None) -> list[float]:
    deltas = []
    for cid, cand in candidate_cases.items():
        base = baseline_cases.get(cid)
        if base is None:
            continue
        if category and cand["category"] != category:
            continue
        deltas.append(cand["score"] - base["score"])
    return deltas


def _bootstrap_ci_upper(deltas: list[float], iters: int, seed: int) -> tuple[float, float]:
    """Return (mean_delta, one-sided 95% upper bound on the mean)."""
    import numpy as np

    arr = np.asarray(deltas, dtype=float)
    if len(arr) == 0:
        return 0.0, 0.0
    mean = float(arr.mean())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(iters, len(arr)))
    boot_means = arr[idx].mean(axis=1)
    ci_upper = float(np.percentile(boot_means, 95))
    return mean, ci_upper


def _stat(deltas: list[float], seed: int) -> CategoryStat:
    mean, ci_upper = _bootstrap_ci_upper(deltas, BOOTSTRAP_ITERS, seed)
    return CategoryStat(delta=round(mean, 4), ci_upper=round(ci_upper, 4),
                        significant=ci_upper < 0)


def run_gate(baseline: dict, candidate: EvalReport,
             overall_tolerance: float = OVERALL_TOLERANCE,
             category_tolerance: float = CATEGORY_TOLERANCE) -> GateVerdict:
    reasons: list[str] = []
    base_cases = baseline.get("cases", {})
    cand_cases = candidate.cases

    overall = _stat(_paired_deltas(base_cases, cand_cases), seed=0)
    if overall.significant and overall.delta < -overall_tolerance:
        reasons.append(f"overall dropped {overall.delta:+.3f} (95% CI upper {overall.ci_upper:+.3f} "
                       f"< 0, significant)")

    categories: dict[str, CategoryStat] = {}
    for i, cat in enumerate(sorted(candidate.by_category), start=1):
        deltas = _paired_deltas(base_cases, cand_cases, category=cat)
        st = _stat(deltas, seed=i)
        categories[cat] = st
        if cat in PROTECTED_CATEGORIES:
            if st.significant and st.delta < 0:
                reasons.append(f"PROTECTED category '{cat}' regressed {st.delta:+.3f} "
                               f"(significant; zero tolerance)")
        elif st.significant and st.delta < -category_tolerance:
            reasons.append(f"category '{cat}' dropped {st.delta:+.3f} (significant)")

    return GateVerdict(passed=not reasons, reasons=reasons, overall=overall,
                       categories=categories)
