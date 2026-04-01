"""
data_confidence.validator
~~~~~~~~~~~~~~~~~~~~~~~~~
Generic cross-source confidence scoring for numeric data pipelines.

Two entry points:

compute_confidence_flag(pairs, thresholds)
    Pairwise comparison (2 sources). Returns (max_divergence_pct, flag).

elect_value(sources, tolerance, ok_threshold, red_threshold)
    Multi-source election (2+ sources). Finds the majority cluster and
    returns an ElectionResult with the elected value and confidence metadata.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Optional


# ── ElectionResult ─────────────────────────────────────────────────────────────

@dataclass
class ElectionResult:
    """Result of a multi-source election.

    Attributes
    ----------
    elected_value:
        The chosen value (median of majority cluster, or median of all
        sources when no majority). None when no valid sources exist.
    elected_by:
        Names of sources whose values fell within the majority cluster.
    outliers:
        Mapping of source name → value for sources excluded from the cluster.
    flag:
        Confidence level: 'ok' | 'yellow' | 'red' | 'unvalidated'.
    max_divergence_pct:
        Maximum pairwise divergence (%) within the elected cluster, or
        between the two sources if only 2 are available. None when
        fewer than 2 valid sources exist.
    n_sources:
        Number of sources with valid (non-None, positive) values.
    """
    elected_value: Optional[float]
    elected_by: list[str]
    outliers: dict[str, float]
    flag: str
    max_divergence_pct: Optional[float]
    n_sources: int


# ── elect_value ────────────────────────────────────────────────────────────────

def elect_value(
    sources: dict[str, Optional[float]],
    tolerance: float = 0.15,
    ok_threshold: float = 15.0,
    red_threshold: float = 50.0,
) -> ElectionResult:
    """
    Multi-source election: pick the value that the majority of sources agree on.

    Algorithm
    ---------
    1. Filter sources to those with a positive, non-None value.
    2. If 0 or 1 valid source: return it with flag='unvalidated' (no comparison).
    3. Compute the median of all valid values.
    4. Build a *cluster* of sources whose value is within ``tolerance`` (fraction)
       of the median. E.g. tolerance=0.15 means within ±15%.
    5. If the cluster contains a **strict majority** (> n/2 sources): elect the
       median of the cluster values.
    6. If no strict majority cluster: fall back to the global median of all values
       and flag as 'red' (sources fundamentally disagree).
    7. Classify the flag by the maximum pairwise divergence *within* the cluster:
       - < ok_threshold%  → 'ok'
       - < red_threshold% → 'yellow'
       - ≥ red_threshold% → 'red'

    Parameters
    ----------
    sources:
        Mapping of source name → value. None, zero, and negative values
        are ignored.
    tolerance:
        Fraction of the median within which two values are considered
        "agreeing". Default 0.15 (15%).
    ok_threshold:
        Max intra-cluster divergence (%) to be rated 'ok'. Default 15.0.
    red_threshold:
        Divergence (%) above which the cluster is rated 'red'. Default 50.0.

    Returns
    -------
    ElectionResult

    Examples
    --------
    >>> r = elect_value({"polygon": 35.0, "yfinance": 36.0, "akshare": 60.0})
    >>> r.flag
    'ok'
    >>> r.elected_by
    ['polygon', 'yfinance']
    >>> "akshare" in r.outliers
    True
    """
    # 1. Filter to valid (positive, non-None) values
    valid: dict[str, float] = {
        name: val
        for name, val in sources.items()
        if val is not None and val > 0
    }

    n = len(valid)

    # 0 valid sources
    if n == 0:
        return ElectionResult(
            elected_value=None,
            elected_by=[],
            outliers={},
            flag="unvalidated",
            max_divergence_pct=None,
            n_sources=0,
        )

    # 1 valid source — no comparison possible
    if n == 1:
        name, val = next(iter(valid.items()))
        return ElectionResult(
            elected_value=val,
            elected_by=[name],
            outliers={},
            flag="unvalidated",
            max_divergence_pct=None,
            n_sources=1,
        )

    vals = list(valid.values())
    median = statistics.median(vals)

    # 2 sources — pairwise comparison, elect the median (midpoint)
    if n == 2:
        names = list(valid.keys())
        v0, v1 = vals
        div_pct = abs(v0 - v1) / max(v0, v1) * 100.0
        elected = statistics.median(vals)
        if div_pct < ok_threshold:
            flag = "ok"
        elif div_pct < red_threshold:
            flag = "yellow"
        else:
            flag = "red"
        return ElectionResult(
            elected_value=elected,
            elected_by=names,
            outliers={},
            flag=flag,
            max_divergence_pct=div_pct,
            n_sources=2,
        )

    # 3+ sources — cluster election
    cluster: dict[str, float] = {
        name: val
        for name, val in valid.items()
        if abs(val - median) / median <= tolerance
    }
    outliers: dict[str, float] = {
        name: val for name, val in valid.items() if name not in cluster
    }

    # Require strict majority (> n/2)
    if len(cluster) > n / 2:
        cluster_vals = list(cluster.values())
        elected = statistics.median(cluster_vals)
        # Max pairwise divergence within cluster
        if len(cluster_vals) >= 2:
            max_div = max(
                abs(a - b) / max(a, b) * 100.0
                for i, a in enumerate(cluster_vals)
                for b in cluster_vals[i + 1:]
            )
        else:
            max_div = 0.0
        if max_div < ok_threshold:
            flag = "ok"
        elif max_div < red_threshold:
            flag = "yellow"
        else:
            flag = "red"
        return ElectionResult(
            elected_value=elected,
            elected_by=list(cluster.keys()),
            outliers=outliers,
            flag=flag,
            max_divergence_pct=max_div,
            n_sources=n,
        )

    # No majority — sources fundamentally disagree; return global median, flag red
    max_div = max(
        abs(a - b) / max(a, b) * 100.0
        for i, a in enumerate(vals)
        for b in vals[i + 1:]
    )
    return ElectionResult(
        elected_value=median,
        elected_by=[],
        outliers=dict(valid),
        flag="red",
        max_divergence_pct=max_div,
        n_sources=n,
    )


# ── compute_confidence_flag (pairwise, kept for backward compat) ───────────────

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
