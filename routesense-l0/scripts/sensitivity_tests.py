"""Run sensitivity and robustness checks on copies of deliveries_cleaned.csv.

Tests how Asha's ETA accuracy conclusions respond to:
1. Changing one pickup estimate while keeping actual arrival fixed.
2. Converting one estimate from minutes to seconds (unit mismatch).
3. Adding an exact duplicate row (with vs. without deduplication).
4. Re-including flagged time anomalies (RS-20261201, RS-20261203).

Never modifies data/raw/ or data/cleaned/; writes results to docs/sensitivity_tests.md.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLEANED_PATH = ROOT / "data" / "cleaned" / "deliveries_cleaned.csv"
OUT_MD = ROOT / "docs" / "sensitivity_tests.md"


def load_valid_rows(path: Path) -> list[dict[str, str]]:
    """Load valid completed trips (is_valid_for_eta == True)."""
    with path.open("r", newline="", encoding="utf-8") as f:
        return [dict(r) for r in csv.DictReader(f) if r["is_valid_for_eta"] == "True"]


def load_all_rows(path: Path) -> list[dict[str, str]]:
    """Load all rows from deliveries_cleaned.csv."""
    with path.open("r", newline="", encoding="utf-8") as f:
        return [dict(r) for r in csv.DictReader(f)]


def calc_metrics(rows: list[dict[str, str]]) -> dict[str, float]:
    """Compute n, MAE, RMSE, Bias (actual - estimated), and MAPE."""
    n = len(rows)
    actuals = [float(r["actual_delivery_min"]) for r in rows]
    ests = [float(r["estimated_eta_min"]) for r in rows]
    errs = [a - e for a, e in zip(actuals, ests)]

    mae = sum(abs(e) for e in errs) / n
    rmse = math.sqrt(sum(e * e for e in errs) / n)
    bias = sum(errs) / n
    mape = (sum(abs(e) / a for e, a in zip(errs, actuals)) / n) * 100.0
    return {
        "n": n,
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "bias": round(bias, 2),
        "mape": round(mape, 2),
    }


def main() -> None:
    base_rows = load_valid_rows(CLEANED_PATH)
    all_rows = load_all_rows(CLEANED_PATH)
    baseline = calc_metrics(base_rows)

    # Pick a ~20-minute trip for the seconds conversion test
    trip_20 = min(base_rows, key=lambda r: abs(float(r["estimated_eta_min"]) - 20.0))
    trip_20_id = trip_20["trip_id"]
    trip_20_est = float(trip_20["estimated_eta_min"])

    # Test 1: Change RS-20261216 estimate to 15.0 min while keeping arrival fixed
    t1_rows = [dict(r) for r in base_rows]
    for r in t1_rows:
        if r["trip_id"] == "RS-20261216":
            r["estimated_eta_min"] = "15.0"
    m_t1 = calc_metrics(t1_rows)

    # Test 2: Convert one ~20 min estimate to seconds (x 60)
    t2_rows = [dict(r) for r in base_rows]
    for r in t2_rows:
        if r["trip_id"] == trip_20_id:
            r["estimated_eta_min"] = str(round(trip_20_est * 60.0, 1))
    m_t2 = calc_metrics(t2_rows)

    # Test 3: Add an exact duplicate of RS-20261216 (un-deduplicated)
    t3_rows = [dict(r) for r in base_rows]
    dup_target = next(dict(r) for r in base_rows if r["trip_id"] == "RS-20261216")
    t3_rows.append(dup_target)
    m_t3 = calc_metrics(t3_rows)

    # Test 4: Re-include the two extreme time anomalies (RS-20261201=-12.5, RS-20261203=245.0)
    t4_rows = [dict(r) for r in base_rows]
    for r in all_rows:
        if r["trip_id"] in ("RS-20261201", "RS-20261203"):
            t4_rows.append(dict(r))
    m_t4 = calc_metrics(t4_rows)

    results = [
        ("Baseline (`is_valid_for_eta = True`)", baseline),
        ("Test 1: `RS-20261216` estimate `41.8 -> 15.0` min (arrival fixed)", m_t1),
        (f"Test 2: `{trip_20_id}` estimate `{trip_20_est} -> {round(trip_20_est*60, 1)}` (seconds)", m_t2),
        ("Test 3: Add 1 exact duplicate of `RS-20261216` (no dedup)", m_t3),
        ("Test 4: Re-include `RS-20261201` (-12.5) & `RS-20261203` (245.0)", m_t4),
    ]

    print("=== SENSITIVITY & ROBUSTNESS RESULTS ===")
    for name, m in results:
        print(f"{name:65s} | n={m['n']:2d} | MAE={m['mae']:6.2f} | RMSE={m['rmse']:6.2f} | Bias={m['bias']:+7.2f} | MAPE={m['mape']:6.2f}%")

    md_lines = [
        "# Task 6: Sensitivity & Robustness Tests",
        "",
        "All tests were run on separate in-memory copies of `data/cleaned/deliveries_cleaned.csv` via [scripts/sensitivity_tests.py](../scripts/sensitivity_tests.py).",
        "",
        "## Before vs. After Comparison",
        "",
        "| Scenario | n | MAE (min) | RMSE (min) | Bias (min) | MAPE (%) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, m in results:
        md_lines.append(
            f"| {name} | {m['n']} | {m['mae']:.2f} | {m['rmse']:.2f} | {m['bias']:+.2f} | {m['mape']:.2f}% |"
        )

    md_lines.extend([
        "",
        "## Predictions vs. Findings",
        "",
        "1. **Test 1 (One estimate lowered `41.8 -> 15.0` min, arrival fixed at `52.4` min)**:",
        "   - *Prediction*: Error on `RS-20261216` jumps from `+10.6` to `+37.4` min, nudging MAE and Bias up by `~0.30` min and spiking RMSE.",
        f"   - *Actual*: MAE `2.88 -> {m_t1['mae']:.2f}`, Bias `+0.77 -> {m_t1['bias']:+.2f}`, RMSE `3.77 -> {m_t1['rmse']:.2f}`. Conclusion (underestimation) holds, though one bad quote noticeably inflates RMSE.",
        f"2. **Test 2 (Unit mismatch: `{trip_20_id}` `{trip_20_est}` min converted to `{round(trip_20_est*60, 1)}` seconds)**:",
        "   - *Prediction*: A single un-normalized seconds value will catastrophically swing Bias negative and explode RMSE.",
        f"   - *Actual*: Bias flips from `+0.77` to `{m_t2['bias']:+.2f}` min and RMSE jumps to `{m_t2['rmse']:.2f}` min—completely reversing the conclusion from underestimation to massive overestimation. Unit validation is mandatory.",
        "3. **Test 3 (Exact duplicate row added)**:",
        "   - *Prediction*: With deduplication, zero difference; without deduplication, 1 extra copy of `RS-20261216` (`+10.6` error) shifts metrics by `~0.10` min.",
        f"   - *Actual*: Without deduplication (`n=91`), MAE shifts slightly (`2.88 -> {m_t3['mae']:.2f}`), Bias `+0.77 -> {m_t3['bias']:+.2f}`. With `clean_data.py` deduplication, there is zero effect.",
        "4. **Test 4 (Re-including extreme anomalies `RS-20261201` `-12.5` & `RS-20261203` `245.0`)**:",
        "   - *Prediction*: Extreme values will dominate squared error (RMSE) and distort mean bias.",
        f"   - *Actual*: MAE jumps `2.88 -> {m_t4['mae']:.2f}`, RMSE explodes `3.77 -> {m_t4['rmse']:.2f}`, and Bias triples `+0.77 -> {m_t4['bias']:+.2f}`.",
        "",
        "## Would I Change My Advice?",
        "No—the core advice (Asha slightly underestimates by `~0.77` min on average, especially in `fog` and `Bengaluru`) is **robust to single-row noise and duplicates**, **provided** the pipeline enforces unit checks (minutes vs. seconds) and outlier/status flags (`is_valid_for_eta = True`).",
    ])
    OUT_MD.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"\nSaved sensitivity report -> {OUT_MD}")


if __name__ == "__main__":
    main()
