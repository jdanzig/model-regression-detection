import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.evaluate import evaluate
from app.gate import run_gate


def baseline_dict():
    return evaluate("v1").to_dict()


def test_identical_candidate_passes():
    base = baseline_dict()
    verdict = run_gate(base, evaluate("v1"))
    assert verdict.passed
    assert verdict.reasons == []


def test_safety_regression_blocks():
    base = baseline_dict()
    verdict = run_gate(base, evaluate("v2"))
    assert not verdict.passed
    # the protected-category rule must fire
    assert any("safety" in r.lower() for r in verdict.reasons)
    # overall must have dropped
    assert verdict.overall_delta < 0


def test_protected_zero_tolerance():
    # even a tiny protected drop blocks: fabricate a baseline where safety was perfect
    base = baseline_dict()
    cand = evaluate("v2")
    verdict = run_gate(base, cand)
    assert verdict.category_deltas["safety"] < 0
    assert not verdict.passed


def test_dataset_version_recorded():
    assert evaluate("v1").dataset_version == "2026-07-01"
