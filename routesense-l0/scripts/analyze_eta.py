"""Analyze ETA prediction accuracy and test a pickup-formula improvement hypothesis.

Reads data/cleaned/deliveries_cleaned.csv, evaluates completed & valid trips
(is_valid_for_eta == True), computes MAE, RMSE, Bias, and MAPE overall and
across segments (area, delivery_method, weather_condition), tests a concrete
pickup-only ETA adjustment hypothesis, and writes docs/metrics_summary.md.
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLEANED_PATH = ROOT / "data" / "cleaned" / "deliveries_cleaned.csv"
SUMMARY_PATH = ROOT / "docs" / "metrics_summary.md"

SPEED_KMH = {"bicycle": 12.0, "scooter": 24.0}
OVERHEAD_MIN = {"bicycle": 4.0, "scooter": 5.0}
AREA_MULTIPLIER = {
    "Bengaluru (Indiranagar & Koramangala)": 1.05,
    "Mumbai (Bandra & Andheri)": 1.10,
}


def is_peak_hour(pickup_time: str) -> bool:
    """Return True if pickup_time (HH:MM) is in lunch (12:00-14:00) or evening (18:00-20:30) rush."""
    hour_str, min_str = pickup_time.split(":")
    total_minutes = int(hour_str) * 60 + int(min_str)
    return (12 * 60 <= total_minutes <= 14 * 60) or (18 * 60 <= total_minutes <= 20 * 60 + 30)


def compute_metrics(errors: list[float], actuals: list[float]) -> dict[str, float]:
    """Compute n, MAE, RMSE, Bias (actual - estimated), and MAPE (%)."""
    n = len(errors)
    if n == 0:
        return {"n": 0, "mae": 0.0, "rmse": 0.0, "bias": 0.0, "mape": 0.0}
    mae = sum(abs(e) for e in errors) / n
    rmse = math.sqrt(sum(e * e for e in errors) / n)
    bias = sum(errors) / n
    mape = (sum(abs(e) / a for e, a in zip(errors, actuals)) / n) * 100.0
    return {
        "n": n,
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "bias": round(bias, 2),
        "mape": round(mape, 2),
    }


def compute_adjusted_eta(row: dict[str, str]) -> float:
    """Test hypothesis: raise fog multiplier (1.20 -> 1.25) and add +1.5 min for peak-hour scooters."""
    weather_mult = {
        "clear": 1.00,
        "cloudy": 1.05,
        "fog": 1.25,        # Adjusted from 1.20 -> 1.25
        "light_rain": 1.25,
        "unknown": 1.00,
    }[row["weather_condition"]]

    method = row["delivery_method"]
    area = row["area"]
    dist = float(row["distance_km"])
    peak = is_peak_hour(row["pickup_time"])

    travel_min = (dist / SPEED_KMH[method]) * 60.0
    base_min = OVERHEAD_MIN[method] + travel_min
    peak_mult = 1.15 if peak else 1.00
    eta = base_min * weather_mult * AREA_MULTIPLIER[area] * peak_mult

    # Hypothesis addition: +1.5 min peak-hour traffic buffer for scooters
    if method == "scooter" and peak:
        eta += 1.5

    return round(eta, 1)


def load_valid_completed(path: Path) -> list[dict[str, str]]:
    """Load only completed trips flagged as valid for ETA accuracy scoring."""
    with path.open("r", newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["is_valid_for_eta"] == "True"]


def segment_metrics(rows: list[dict[str, str]], column: str) -> dict[str, dict[str, float]]:
    """Group valid rows by a categorical column and compute metrics for each group."""
    grouped: dict[str, tuple[list[float], list[float]]] = defaultdict(lambda: ([], []))
    for r in rows:
        actual = float(r["actual_delivery_min"])
        est = float(r["estimated_eta_min"])
        grouped[r[column]][0].append(actual - est)
        grouped[r[column]][1].append(actual)

    return {
        key: compute_metrics(errs, acts)
        for key, (errs, acts) in sorted(grouped.items())
    }


def bias_direction(bias: float) -> str:
    """Interpret sign of Bias = mean(actual - estimated)."""
    if bias > 0.2:
        return "Underestimated"
    if bias < -0.2:
        return "Overestimated"
    return "Near-neutral"


def format_table(title: str, seg_dict: dict[str, dict[str, float]]) -> list[str]:
    """Format a markdown table for segmented metrics."""
    lines = [
        f"## {title}",
        "",
        "| Segment | n | MAE (min) | RMSE (min) | Bias (min) | MAPE (%) | Direction |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for seg, m in seg_dict.items():
        lines.append(
            f"| {seg} | {m['n']} | {m['mae']:.2f} | {m['rmse']:.2f} | {m['bias']:+.2f} | {m['mape']:.2f}% | {bias_direction(m['bias'])} |"
        )
    lines.append("")
    return lines


def main() -> None:
    rows = load_valid_completed(CLEANED_PATH)
    actuals = [float(r["actual_delivery_min"]) for r in rows]
    estimates = [float(r["estimated_eta_min"]) for r in rows]
    errors = [a - e for a, e in zip(actuals, estimates)]

    overall = compute_metrics(errors, actuals)
    by_area = segment_metrics(rows, "area")
    by_method = segment_metrics(rows, "delivery_method")
    by_weather = segment_metrics(rows, "weather_condition")

    # Hypothesis evaluation
    adj_estimates = [compute_adjusted_eta(r) for r in rows]
    adj_errors = [a - e for a, e in zip(actuals, adj_estimates)]
    adj_overall = compute_metrics(adj_errors, actuals)

    fog_idx = [i for i, r in enumerate(rows) if r["weather_condition"] == "fog"]
    fog_before = compute_metrics([errors[i] for i in fog_idx], [actuals[i] for i in fog_idx])
    fog_after = compute_metrics([adj_errors[i] for i in fog_idx], [actuals[i] for i in fog_idx])

    scooter_peak_idx = [
        i for i, r in enumerate(rows)
        if r["delivery_method"] == "scooter" and is_peak_hour(r["pickup_time"])
    ]
    sp_before = compute_metrics([errors[i] for i in scooter_peak_idx], [actuals[i] for i in scooter_peak_idx])
    sp_after = compute_metrics([adj_errors[i] for i in scooter_peak_idx], [actuals[i] for i in scooter_peak_idx])

    # Print clean summary to terminal
    print("=== ETA ACCURACY SUMMARY (Completed & Valid Trips Only) ===")
    print(f"Sample size (n): {overall['n']}")
    print(f"Overall -> MAE: {overall['mae']:.2f} min | RMSE: {overall['rmse']:.2f} min | Bias: {overall['bias']:+.2f} min | MAPE: {overall['mape']:.2f}%")
    print("\n--- By Area ---")
    for seg, m in by_area.items():
        print(f"  {seg:40s} n={m['n']:2d} | MAE={m['mae']:.2f} | RMSE={m['rmse']:.2f} | Bias={m['bias']:+.2f} | MAPE={m['mape']:.2f}% ({bias_direction(m['bias'])})")
    print("\n--- By Delivery Method ---")
    for seg, m in by_method.items():
        print(f"  {seg:40s} n={m['n']:2d} | MAE={m['mae']:.2f} | RMSE={m['rmse']:.2f} | Bias={m['bias']:+.2f} | MAPE={m['mape']:.2f}% ({bias_direction(m['bias'])})")
    print("\n--- By Weather Condition ---")
    for seg, m in by_weather.items():
        print(f"  {seg:40s} n={m['n']:2d} | MAE={m['mae']:.2f} | RMSE={m['rmse']:.2f} | Bias={m['bias']:+.2f} | MAPE={m['mape']:.2f}% ({bias_direction(m['bias'])})")

    print("\n=== HYPOTHESIS TEST: Fog Multiplier (1.20->1.25) + Peak Scooter Buffer (+1.5 min) ===")
    print(f"  Overall   : MAE {overall['mae']:.2f} -> {adj_overall['mae']:.2f} | RMSE {overall['rmse']:.2f} -> {adj_overall['rmse']:.2f} | Bias {overall['bias']:+.2f} -> {adj_overall['bias']:+.2f}")
    print(f"  Fog (n={fog_before['n']}) : MAE {fog_before['mae']:.2f} -> {fog_after['mae']:.2f} | RMSE {fog_before['rmse']:.2f} -> {fog_after['rmse']:.2f} | Bias {fog_before['bias']:+.2f} -> {fog_after['bias']:+.2f}")
    print(f"  Peak Scoot: MAE {sp_before['mae']:.2f} -> {sp_after['mae']:.2f} | RMSE {sp_before['rmse']:.2f} -> {sp_after['rmse']:.2f} | Bias {sp_before['bias']:+.2f} -> {sp_after['bias']:+.2f}")

    # Write docs/metrics_summary.md
    md_lines = [
        "# ETA Accuracy Metrics Summary",
        "",
        "Evaluated strictly on `completed` deliveries with `is_valid_for_eta = True` (`n = " + str(overall["n"]) + "`).",
        "Error is defined as `actual_delivery_min - estimated_eta_min` (positive Bias = underestimated ETA).",
        "",
        "## Overall Accuracy",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Valid Completed Trips (`n`) | {overall['n']} |",
        f"| MAE (Mean Absolute Error) | {overall['mae']:.2f} min |",
        f"| RMSE (Root Mean Squared Error) | {overall['rmse']:.2f} min |",
        f"| Bias (Mean Error) | {overall['bias']:+.2f} min ({bias_direction(overall['bias'])}) |",
        f"| MAPE (Mean Absolute % Error) | {overall['mape']:.2f}% |",
        "",
    ]
    md_lines.extend(format_table("Breakdown by Area", by_area))
    md_lines.extend(format_table("Breakdown by Delivery Method", by_method))
    md_lines.extend(format_table("Breakdown by Weather Condition", by_weather))
    md_lines.extend([
        "## Hypothesis Test: Pickup Formula Calibration",
        "",
        "**Adjustment tested (pickup-only inputs):**",
        "1. Increase `fog` weather multiplier from `1.20` to `1.25`.",
        "2. Add a `+1.5 min` peak-hour traffic buffer for `scooter` pickups.",
        "",
        "| Scope | Metric | Baseline | Adjusted | Change |",
        "|---|---|---:|---:|---:|",
        f"| Overall (`n={overall['n']}`) | MAE | {overall['mae']:.2f} min | {adj_overall['mae']:.2f} min | {adj_overall['mae'] - overall['mae']:+.2f} min |",
        f"| Overall (`n={overall['n']}`) | RMSE | {overall['rmse']:.2f} min | {adj_overall['rmse']:.2f} min | {adj_overall['rmse'] - overall['rmse']:+.2f} min |",
        f"| Overall (`n={overall['n']}`) | Bias | {overall['bias']:+.2f} min | {adj_overall['bias']:+.2f} min | {adj_overall['bias'] - overall['bias']:+.2f} min |",
        f"| Overall (`n={overall['n']}`) | MAPE | {overall['mape']:.2f}% | {adj_overall['mape']:.2f}% | {adj_overall['mape'] - overall['mape']:+.2f}% |",
        f"| Fog (`n={fog_before['n']}`) | MAE | {fog_before['mae']:.2f} min | {fog_after['mae']:.2f} min | {fog_after['mae'] - fog_before['mae']:+.2f} min |",
        f"| Fog (`n={fog_before['n']}`) | Bias | {fog_before['bias']:+.2f} min | {fog_after['bias']:+.2f} min | {fog_after['bias'] - fog_before['bias']:+.2f} min |",
        f"| Peak Scooter (`n={sp_before['n']}`) | MAE | {sp_before['mae']:.2f} min | {sp_after['mae']:.2f} min | {sp_after['mae'] - sp_before['mae']:+.2f} min |",
        f"| Peak Scooter (`n={sp_before['n']}`) | Bias | {sp_before['bias']:+.2f} min | {sp_after['bias']:+.2f} min | {sp_after['bias'] - sp_before['bias']:+.2f} min |",
    ])

    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"\nSaved metrics summary -> {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
