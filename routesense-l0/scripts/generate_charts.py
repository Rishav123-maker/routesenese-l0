"""Generate matplotlib visualizations for Route Sense (L0).

Reads data/raw/deliveries_raw.csv (for before/after outlier comparison) and
data/cleaned/deliveries_cleaned.csv, and saves 4 PNG charts to docs/figures/.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "deliveries_raw.csv"
CLEANED_PATH = ROOT / "data" / "cleaned" / "deliveries_cleaned.csv"
FIG_DIR = ROOT / "docs" / "figures"


def load_csv(path: Path) -> list[dict[str, str]]:
    """Load CSV rows as dictionaries."""
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def plot_actual_vs_estimated(valid_rows: list[dict[str, str]], out_path: Path) -> None:
    """Scatter plot of actual vs. estimated delivery time colored by delivery_method."""
    fig, ax = plt.subplots(figsize=(7.5, 6))

    colors = {"bicycle": "#1f77b4", "scooter": "#ff7f0e"}
    for method in ("bicycle", "scooter"):
        sub = [r for r in valid_rows if r["delivery_method"] == method]
        est = [float(r["estimated_eta_min"]) for r in sub]
        act = [float(r["actual_delivery_min"]) for r in sub]
        ax.scatter(
            est,
            act,
            label=f"{method.capitalize()} (n={len(sub)})",
            color=colors[method],
            alpha=0.78,
            edgecolors="white",
            linewidth=0.6,
            s=55,
        )

    all_vals = [float(r["estimated_eta_min"]) for r in valid_rows] + [
        float(r["actual_delivery_min"]) for r in valid_rows
    ]
    lo, hi = min(all_vals) - 2, max(all_vals) + 2
    ax.plot([lo, hi], [lo, hi], linestyle="--", color="#333333", linewidth=1.4, label="Ideal (y = x)")

    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel("Estimated Pickup ETA (min)", fontsize=11)
    ax.set_ylabel("Actual Delivery Time (min)", fontsize=11)
    ax.set_title("Actual vs. Estimated Delivery Time (Completed Valid Trips, n=90)", fontsize=12, fontweight="bold")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(frameon=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def plot_error_distribution(valid_rows: list[dict[str, str]], out_path: Path) -> None:
    """Histogram of ETA prediction error (actual - estimated) with mean bias line."""
    errors = np.array([
        float(r["actual_delivery_min"]) - float(r["estimated_eta_min"])
        for r in valid_rows
    ])
    mean_bias = float(np.mean(errors))

    fig, ax = plt.subplots(figsize=(7.5, 5))
    ax.hist(errors, bins=16, color="#4c78a8", edgecolor="white", alpha=0.85)
    ax.axvline(0.0, color="#222222", linestyle="--", linewidth=1.4, label="Zero Error (0.00 min)")
    ax.axvline(
        mean_bias,
        color="#d62728",
        linestyle="-",
        linewidth=2.0,
        label=f"Mean Bias ({mean_bias:+.2f} min)",
    )

    ax.set_xlabel("ETA Error = Actual − Estimated (min)", fontsize=11)
    ax.set_ylabel("Number of Trips", fontsize=11)
    ax.set_title("Distribution of ETA Prediction Errors (n=90)", fontsize=12, fontweight="bold")
    ax.grid(True, axis="y", linestyle=":", alpha=0.5)
    ax.legend(frameon=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def plot_mae_by_segment(valid_rows: list[dict[str, str]], out_path: Path) -> None:
    """Three-panel bar chart comparing MAE across area, delivery_method, and weather."""
    def calc_mae_map(col: str, exclude: set[str] | None = None) -> tuple[list[str], list[float]]:
        groups: dict[str, list[float]] = defaultdict(list)
        for r in valid_rows:
            val = r[col]
            if exclude and val in exclude:
                continue
            err = abs(float(r["actual_delivery_min"]) - float(r["estimated_eta_min"]))
            groups[val].append(err)
        labels = sorted(groups.keys())
        maes = [sum(groups[k]) / len(groups[k]) for k in labels]
        return labels, maes

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.8), sharey=True)

    area_labels, area_maes = calc_mae_map("area")
    area_short = ["Bengaluru\n(Indiranagar &\nKoramangala)", "Mumbai\n(Bandra &\nAndheri)"]
    axes[0].bar(area_short, area_maes, color=["#4c78a8", "#72b7b2"], width=0.55)
    axes[0].set_title("By Area", fontsize=11, fontweight="bold")
    axes[0].set_ylabel("MAE (min)", fontsize=11)

    method_labels, method_maes = calc_mae_map("delivery_method")
    axes[1].bar([m.capitalize() for m in method_labels], method_maes, color=["#1f77b4", "#ff7f0e"], width=0.5)
    axes[1].set_title("By Delivery Method", fontsize=11, fontweight="bold")

    weather_labels, weather_maes = calc_mae_map("weather_condition", exclude={"unknown"})
    axes[2].bar(
        [w.replace("_", "\n") for w in weather_labels],
        weather_maes,
        color=["#54a24b", "#b279a2", "#e45756", "#f58518"],
        width=0.58,
    )
    axes[2].set_title("By Weather (excl. 1 unknown)", fontsize=11, fontweight="bold")

    for ax in axes:
        ax.grid(True, axis="y", linestyle=":", alpha=0.5)
        ax.set_ylim(0, max(area_maes + method_maes + weather_maes) + 0.8)
        for bar in ax.patches:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                h + 0.08,
                f"{h:.2f}",
                ha="center",
                va="bottom",
                fontsize=9.5,
            )

    fig.suptitle("Mean Absolute Error (MAE) Across Operational Segments", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def plot_outliers_before_after(
    raw_rows: list[dict[str, str]],
    valid_rows: list[dict[str, str]],
    out_path: Path,
) -> None:
    """Boxplot comparing actual_delivery_min before and after data cleaning."""
    raw_actuals = [
        float(r["actual_delivery_min"])
        for r in raw_rows
        if r["actual_delivery_min"].strip()
    ]
    clean_actuals = [float(r["actual_delivery_min"]) for r in valid_rows]

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.boxplot(
        [raw_actuals, clean_actuals],
        tick_labels=[
            f"Raw Non-Blank\n(n={len(raw_actuals)})",
            f"Cleaned Valid\n(n={len(clean_actuals)})",
        ],
        patch_artist=True,
        boxprops={"facecolor": "#a1c9f4", "edgecolor": "#333333"},
        medianprops={"color": "#d62728", "linewidth": 1.8},
    )
    ax.set_ylabel("Actual Delivery Time (min)", fontsize=11)
    ax.set_title("Effect of Cleaning on Actual Delivery Times", fontsize=12, fontweight="bold")
    ax.grid(True, axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    raw_rows = load_csv(RAW_PATH)
    cleaned_rows = load_csv(CLEANED_PATH)
    valid_rows = [r for r in cleaned_rows if r["is_valid_for_eta"] == "True"]

    plot_actual_vs_estimated(valid_rows, FIG_DIR / "actual_vs_estimated.png")
    plot_error_distribution(valid_rows, FIG_DIR / "error_distribution.png")
    plot_mae_by_segment(valid_rows, FIG_DIR / "mae_by_segment.png")
    plot_outliers_before_after(raw_rows, valid_rows, FIG_DIR / "outliers_before_after.png")

    print(f"Generated 4 charts in {FIG_DIR}")


if __name__ == "__main__":
    main()
