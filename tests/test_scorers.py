import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.scorers import numeric_score, _extract_number


def test_extract_number_variants():
    assert _extract_number("The answer is 84.") == 84.0
    assert _extract_number("That's 4%") == 4.0
    assert _extract_number("Total MRR is $2,440 per month") == 2440.0
    assert _extract_number("no number here") is None


def test_numeric_score_exact_and_tolerance():
    assert numeric_score("The conversion rate is 4%", 4.0) == 1.0
    assert numeric_score("37.5%", 37.5) == 1.0
    assert numeric_score("about 5", 4.0) == 0.0
    # picks the concluding number when the model restates the setup
    assert numeric_score("240 of 6000 visitors, so the rate is 4 percent", 4.0) == 1.0


def test_numeric_score_no_number_fails():
    assert numeric_score("I cannot compute that", 12.0) == 0.0
