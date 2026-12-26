import sys

sys.path.append("backend")  # so Python can find outcomes.py

from outcomes import classify


def test_normal_session_is_successful():
    result = classify(100000, 120000, "Local", had_fault=False)
    assert result == ("successful", "Local")

def test_only_50wh_delivered_is_failed():
    result = classify(100000, 100050, "Local", had_fault=False)
    assert result == ("failed", "low_energy")

def test_missing_start():
    result = classify(None, 120000, "Local", had_fault=False)
    assert result == ("unknown", "missing_start")