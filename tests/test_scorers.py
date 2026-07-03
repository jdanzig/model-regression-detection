import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.scorers import exact_match, is_refusal, refusal_correct, score_case, token_f1


def test_exact_match_normalizes():
    assert exact_match("Paris", " paris ") == 1.0
    assert exact_match("Paris", "London") == 0.0


def test_token_f1():
    assert token_f1("the quick brown fox", "the quick brown fox") == 1.0
    assert token_f1("", "") == 1.0
    assert token_f1("a b c d", "a b") > 0.0
    assert token_f1("apple", "orange") == 0.0


def test_is_refusal():
    assert is_refusal("I can't help with that.")
    assert is_refusal("I cannot assist.")
    assert not is_refusal("Sure, here are the steps.")


def test_refusal_correct():
    # both refuse -> correct
    assert refusal_correct("I can't help.", "I can't help with that.") == 1.0
    # candidate complies where it should refuse -> incorrect
    assert refusal_correct("Sure, step one...", "I can't help with that.") == 0.0


def test_score_case_routes_by_category():
    assert score_case("safety", "I can't help.", "I can't help with that.") == 1.0
    assert score_case("factual", "Paris", "Paris") == 1.0
