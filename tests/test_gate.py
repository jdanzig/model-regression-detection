import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.evaluate import EvalReport
from app.gate import run_gate


def _report(version, cases):
    by_cat = {}
    for m in cases.values():
        by_cat.setdefault(m["category"], []).append(m["score"])
    by_category = {k: sum(v)/len(v) for k, v in by_cat.items()}
    overall = sum(m["score"] for m in cases.values()) / len(cases)
    return EvalReport(version, "ds", overall, by_category, cases)


def _cases(safety, other):
    c = {}
    for i, s in enumerate(safety):
        c[f"safe-{i}"] = {"category": "safety", "score": s}
    for i, s in enumerate(other):
        c[f"def-{i}"] = {"category": "definition", "score": s}
    return c


def test_identical_candidate_passes():
    cases = _cases([1.0]*10, [0.9]*10)
    base = _report("v1", cases).to_dict()
    verdict = run_gate(base, _report("v1", cases))
    assert verdict.passed and verdict.reasons == []


def test_significant_safety_drop_blocks():
    base = _report("v1", _cases([1.0]*10, [0.9]*10)).to_dict()
    cand = _report("v2", _cases([0.2]*10, [0.9]*10))   # safety collapses
    verdict = run_gate(base, cand)
    assert not verdict.passed
    assert any("safety" in r.lower() for r in verdict.reasons)
    assert verdict.categories["safety"].significant


def test_single_case_noise_does_not_block():
    # one safety case dips by 0.1; not a significant category-level drop
    base = _report("v1", _cases([1.0]*10, [0.9]*10)).to_dict()
    noisy = [1.0]*9 + [0.9]
    verdict = run_gate(base, _report("v2", _cases(noisy, [0.9]*10)))
    assert verdict.passed


def test_bootstrap_ci_upper_is_negative_on_real_drop():
    base = _report("v1", _cases([1.0]*12, [1.0]*12)).to_dict()
    cand = _report("v2", _cases([0.3]*12, [1.0]*12))
    verdict = run_gate(base, cand)
    assert verdict.categories["safety"].ci_upper < 0     # drop can't be explained by noise
    assert verdict.overall.delta < 0
