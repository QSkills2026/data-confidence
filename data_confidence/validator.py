"""
data_confidence.validator
~~~~~~~~~~~~~~~~~~~~~~~~~
Generic cross-source confidence scoring for numeric data pipelines.

Compare the same metric from multiple source pairs and classify divergence
into confidence levels: ok / yellow / red / unvalidated.
"""
from __future__ import annotations

from typing import Optional


def compute_confidence_flag(
    pairs: list[tuple[Optional[float], Optional[float]]],
    thresholds: tuple[float, float] = (15.0, 50.0),
) -> tuple[Optional[float], str]:
    """
    Score data confidence by comparing (computed, reference) value pairs.

    For each pair, computes ``abs(computed - reference) / reference * 100``.
    Returns the maximum divergence across all valid pairs and a confidence flag.

    Parameters
    ----------
    pairs:
        List of (computed, reference) tuples. Pairs where either value is
        None, zero, or negative are skipped. If no valid pairs remain,
        returns (None, 'unvalidated').
    thresholds:
        (ok_max, yellow_max). Divergence below ok_max → 'ok',
        between ok_max and yellow_max → 'yellow', above → 'red'.
        Default (15.0, 50.0) suits financial data with reputable sources.

    Returns
    -------
    (max_divergence_pct, flag)
        flag ∈ {'ok', 'yellow', 'red', 'unvalidated'}

    Examples
    --------
    >>> compute_confidence_flag([(30.0, 32.0)], thresholds=(15.0, 50.0))
    (6.25, 'ok')

    >>> # Looser thresholds for less reliable reference sources (e.g. HK/CN markets)
    >>> compute_confidence_flag([(30.0, 36.0)], thresholds=(30.0, 100.0))
    (16.666..., 'ok')
    """
    t_ok, t_red = thresholds
    divergences: list[float] = []

    for computed, reference in pairs:
        if (
            computed is not None
            and reference is not None
            and computed > 0
            and reference > 0
        ):
            pct = abs(computed - reference) / reference * 100.0
            divergences.append(pct)

    if not divergences:
        return None, "unvalidated"

    max_div = max(divergences)
    if max_div < t_ok:
        return max_div, "ok"
    if max_div < t_red:
        return max_div, "yellow"
    return max_div, "red"
