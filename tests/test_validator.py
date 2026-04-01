"""Tests for data_confidence.compute_confidence_flag."""
import pytest
from data_confidence import compute_confidence_flag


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
