# data-confidence

Generic cross-source confidence scoring for numeric data pipelines.

Compare the same metric from two independent sources. Get back a divergence percentage and a confidence flag (`ok` / `yellow` / `red` / `unvalidated`). No domain knowledge required — works for financial data, sensor readings, ETL validation, or anything numeric.

## Install

```bash
# From GitHub
pip install git+https://github.com/QSkills2026/data-confidence.git

# In requirements.txt
data-confidence @ git+https://github.com/QSkills2026/data-confidence.git

# Local editable (for development)
pip install -e /path/to/data-confidence
```

## Quick start

```python
from data_confidence import compute_confidence_flag

divergence_pct, flag = compute_confidence_flag(
    pairs=[(30.0, 32.0)],       # (computed_value, reference_value)
    thresholds=(15.0, 50.0),    # (ok_max_pct, red_min_pct)
)
# divergence_pct = 6.25
# flag = 'ok'
```

## API

### `compute_confidence_flag(pairs, thresholds) -> (float | None, str)`

**Parameters**

| Name | Type | Description |
|------|------|-------------|
| `pairs` | `list[tuple[float \| None, float \| None]]` | List of `(computed, reference)` value pairs. Any pair where either value is `None`, zero, or negative is skipped. |
| `thresholds` | `tuple[float, float]` | `(ok_max, red_min)` as percentages. Divergence below `ok_max` → `'ok'`; between the two → `'yellow'`; above `red_min` → `'red'`. Default: `(15.0, 50.0)`. |

**Returns** `(max_divergence_pct, flag)`

| `flag` | Meaning |
|--------|---------|
| `'ok'` | Divergence below `ok_max` — sources agree |
| `'yellow'` | Divergence between thresholds — investigate |
| `'red'` | Divergence above `red_min` — sources disagree significantly |
| `'unvalidated'` | No valid pairs to compare (all None / zero / negative) |

`max_divergence_pct` is `None` when flag is `'unvalidated'`.

**Divergence formula** (per pair): `abs(computed - reference) / reference * 100`

The returned divergence is the **maximum** across all valid pairs.

## Examples

```python
from data_confidence import compute_confidence_flag

# Single pair — sources agree
compute_confidence_flag([(30.0, 32.0)])
# → (6.25, 'ok')

# Single pair — yellow zone
compute_confidence_flag([(30.0, 40.0)])
# → (25.0, 'yellow')

# Single pair — red zone
compute_confidence_flag([(30.0, 70.0)])
# → (57.14..., 'red')

# Multiple pairs — uses worst divergence
compute_confidence_flag([(30.0, 31.5), (5.0, 7.0)])
# pair 1: 4.76%,  pair 2: 28.57%  →  max = 28.57%
# → (28.57..., 'yellow')

# All None — nothing to compare
compute_confidence_flag([(None, None), (None, 5.0)])
# → (None, 'unvalidated')

# Looser thresholds for less reliable reference sources
compute_confidence_flag([(30.0, 36.0)], thresholds=(30.0, 100.0))
# 16.7% divergence — ok under loose thresholds
# → (16.67..., 'ok')
```

## Choosing thresholds

Thresholds are percentage divergence cutoffs. Pick them based on how reliable your reference source is:

| Reference source quality | Suggested thresholds |
|--------------------------|----------------------|
| High reliability (e.g. two authoritative APIs) | `(10.0, 30.0)` |
| Standard (default) | `(15.0, 50.0)` |
| Lower reliability (scraped data, regional APIs) | `(30.0, 100.0)` |

## Usage pattern: domain wrapper

If your project has domain-specific logic (e.g. market-aware thresholds), write a thin wrapper rather than scattering threshold values across the codebase:

```python
# your_project/validators.py
from data_confidence import compute_confidence_flag
from typing import Optional

def validate_pe_pb(
    computed_pe: Optional[float],
    ref_pe: Optional[float],
    computed_pb: Optional[float],
    ref_pb: Optional[float],
    market: str = "US",
) -> tuple[Optional[float], str]:
    """Compare computed PE/PB against a reference source."""
    thresholds = (30.0, 100.0) if market in ("HK", "CN") else (15.0, 50.0)
    return compute_confidence_flag(
        pairs=[(computed_pe, ref_pe), (computed_pb, ref_pb)],
        thresholds=thresholds,
    )
```

## Real-world integration example

```python
from data_confidence import compute_confidence_flag
import yfinance as yf

def validate_computed_pe(ticker: str, computed_pe: float, computed_pb: float):
    info = yf.Ticker(ticker).info
    yf_pe = info.get("trailingPE")
    yf_pb = info.get("priceToBook")

    divergence_pct, flag = compute_confidence_flag(
        pairs=[
            (computed_pe, float(yf_pe) if yf_pe else None),
            (computed_pb, float(yf_pb) if yf_pb else None),
        ],
        thresholds=(15.0, 50.0),
    )

    if flag == "red":
        print(f"WARNING: {ticker} data diverges {divergence_pct:.0f}% from yfinance")
    elif flag == "yellow":
        print(f"NOTICE: {ticker} data diverges {divergence_pct:.0f}% — investigate")

    return divergence_pct, flag
```

## What it does NOT do

- No knowledge of financial metrics, units, or market conventions
- No fetching data from any source — you pass in already-fetched values
- No logging, alerting, or side effects — pure function, returns a tuple

## License

MIT
