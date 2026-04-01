"""Tests for data_confidence.compute_confidence_flag and elect_value."""
import pytest
from data_confidence import compute_confidence_flag, elect_value


# ── elect_value ────────────────────────────────────────────────────────────────

def test_elect_single_source_returns_unvalidated():
    r = elect_value({"polygon": 35.0})
    assert r.elected_value == pytest.approx(35.0)
    assert r.flag == "unvalidated"
    assert r.elected_by == ["polygon"]
    assert r.outliers == {}


def test_elect_two_sources_agree():
    r = elect_value({"polygon": 35.0, "yfinance": 36.0})  # 2.8% divergence
    assert r.flag == "ok"
    assert r.elected_value == pytest.approx(35.5)  # median of 2
    assert set(r.elected_by) == {"polygon", "yfinance"}
    assert r.outliers == {}


def test_elect_two_sources_diverge():
    # abs(20-80)/80 = 75% divergence → red
    r = elect_value({"polygon": 20.0, "yfinance": 80.0})
    assert r.flag == "red"
    assert r.max_divergence_pct == pytest.approx(75.0, rel=0.01)


def test_elect_three_sources_majority_cluster():
    """2 of 3 agree closely; 1 outlier → elected = median of cluster."""
    r = elect_value({
        "polygon": 35.0,
        "yfinance": 36.0,   # agrees with polygon (~2.9%)
        "akshare":  60.0,   # outlier (>50% off)
    })
    assert r.flag == "ok"
    assert r.elected_value == pytest.approx(35.5, rel=0.01)
    assert "akshare" in r.outliers
    assert set(r.elected_by) == {"polygon", "yfinance"}


def test_elect_three_sources_all_agree():
    r = elect_value({
        "polygon": 35.0,
        "yfinance": 35.5,
        "akshare":  34.8,
    })
    assert r.flag == "ok"
    assert r.n_sources == 3
    assert len(r.outliers) == 0
    assert len(r.elected_by) == 3


def test_elect_three_sources_all_disagree():
    """No majority cluster → flag red, return median of all."""
    r = elect_value({
        "polygon": 10.0,
        "yfinance": 50.0,
        "akshare":  200.0,
    })
    assert r.flag == "red"
    assert r.elected_value == pytest.approx(50.0)  # median of all 3


def test_elect_skips_none_and_zero():
    r = elect_value({"a": 35.0, "b": None, "c": 0.0, "d": -5.0})
    assert r.elected_value == pytest.approx(35.0)
    assert r.flag == "unvalidated"
    assert r.n_sources == 1


def test_elect_all_none_returns_unvalidated():
    r = elect_value({"a": None, "b": None})
    assert r.elected_value is None
    assert r.flag == "unvalidated"
    assert r.elected_by == []


def test_elect_custom_tolerance():
    """With tight tolerance=0.05 (5%), 30 vs 35 (16.7% off) should be outlier."""
    r = elect_value(
        {"a": 30.0, "b": 30.5, "c": 35.0},
        tolerance=0.05,
    )
    assert "c" in r.outliers
    assert set(r.elected_by) == {"a", "b"}


def test_ok_when_divergence_under_threshold():
    div_pct, flag = compute_confidence_flag(
        pairs=[(30.0, 32.0)],  # 6.25% divergence
        thresholds=(15.0, 50.0),
    )
    assert flag == "ok"
    assert div_pct == pytest.approx(6.25, rel=0.01)


def test_yellow_when_divergence_between_thresholds():
    div_pct, flag = compute_confidence_flag(
        pairs=[(30.0, 40.0)],  # 25% divergence
        thresholds=(15.0, 50.0),
    )
    assert flag == "yellow"
    assert div_pct == pytest.approx(25.0, rel=0.01)


def test_red_when_divergence_over_upper_threshold():
    div_pct, flag = compute_confidence_flag(
        pairs=[(30.0, 70.0)],  # 57.1% divergence
        thresholds=(15.0, 50.0),
    )
    assert flag == "red"
    assert div_pct == pytest.approx(57.14, rel=0.01)


def test_unvalidated_when_all_pairs_none():
    div_pct, flag = compute_confidence_flag(
        pairs=[(None, None), (None, 5.0)],
        thresholds=(15.0, 50.0),
    )
    assert flag == "unvalidated"
    assert div_pct is None


def test_unvalidated_when_reference_is_zero():
    div_pct, flag = compute_confidence_flag(
        pairs=[(10.0, 0.0)],
        thresholds=(15.0, 50.0),
    )
    assert flag == "unvalidated"


def test_unvalidated_when_negative_values():
    # Loss-making: negative computed and reference both skipped
    div_pct, flag = compute_confidence_flag(
        pairs=[(-10.0, -12.0)],
        thresholds=(15.0, 50.0),
    )
    assert flag == "unvalidated"


def test_uses_max_divergence_across_multiple_pairs():
    # pair 1: 4.76% (ok alone), pair 2: 28.57% (yellow) → uses max → yellow
    div_pct, flag = compute_confidence_flag(
        pairs=[(30.0, 31.5), (5.0, 7.0)],
        thresholds=(15.0, 50.0),
    )
    assert flag == "yellow"
    assert div_pct == pytest.approx(28.57, rel=0.01)


def test_custom_loose_thresholds():
    # 20% divergence → yellow with tight (15/50), ok with loose (30/100)
    _, flag_tight = compute_confidence_flag([(30.0, 36.0)], thresholds=(15.0, 50.0))
    _, flag_loose = compute_confidence_flag([(30.0, 36.0)], thresholds=(30.0, 100.0))
    assert flag_tight == "yellow"
    assert flag_loose == "ok"


def test_single_valid_pair_among_nones():
    # Only one pair has data — should still compute
    div_pct, flag = compute_confidence_flag(
        pairs=[(None, None), (30.0, 32.0)],
        thresholds=(15.0, 50.0),
    )
    assert flag == "ok"
    assert div_pct == pytest.approx(6.25, rel=0.01)


def test_empty_pairs_returns_unvalidated():
    div_pct, flag = compute_confidence_flag(pairs=[], thresholds=(15.0, 50.0))
    assert flag == "unvalidated"
    assert div_pct is None
