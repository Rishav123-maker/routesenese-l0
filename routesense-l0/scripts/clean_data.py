"""Inspect and clean Route Sense raw delivery data.

Reads data/raw/deliveries_raw.csv (without modifying it), prints a
before-cleaning audit, applies documented cleaning rules, writes
data/cleaned/deliveries_cleaned.csv, and saves docs/cleaning_log.md.
"""

from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "deliveries_raw.csv"
CLEANED_PATH = ROOT / "data" / "cleaned" / "deliveries_cleaned.csv"
LOG_PATH = ROOT / "docs" / "cleaning_log.md"

AREA_CANONICAL = {
    "bengaluru (indiranagar & koramangala)": "Bengaluru (Indiranagar & Koramangala)",
    "mumbai (bandra & andheri)": "Mumbai (Bandra & Andheri)",
}

MAX_PLAUSIBLE_DISTANCE_KM = 25.0
MAX_PLAUSIBLE_ACTUAL_MIN = 120.0


def load_raw_rows(path: Path) -> list[dict[str, str]]:
    """Load CSV rows as dictionaries from the immutable raw file."""
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def audit_raw_data(rows: list[dict[str, str]]) -> dict[str, object]:
    """Compute before-cleaning audit statistics on the raw dataset."""
    total_rows = len(rows)
    columns = list(rows[0].keys()) if rows else []

    missing_counts = {
        col: sum(1 for r in rows if not r[col].strip())
        for col in columns
    }

    seen_rows: set[tuple[str, ...]] = set()
    exact_duplicates = 0
    for r in rows:
        key = tuple(r[c] for c in columns)
        if key in seen_rows:
            exact_duplicates += 1
        else:
            seen_rows.add(key)

    formatting_issues = []
    for r in rows:
        tid = r["trip_id"]
        if r["area"] != r["area"].strip() or r["area"].strip().lower() not in AREA_CANONICAL or r["area"] not in AREA_CANONICAL.values():
            formatting_issues.append(f"{tid} (area='{r['area']}')")
        if r["delivery_method"] not in ("bicycle", "scooter"):
            formatting_issues.append(f"{tid} (method='{r['delivery_method']}')")
        if r["delivery_status"] not in ("completed", "unfinished", "cancelled"):
            formatting_issues.append(f"{tid} (status='{r['delivery_status']}')")
        if "/" in r["pickup_date"]:
            formatting_issues.append(f"{tid} (date='{r['pickup_date']}')")
        if "M" in r["pickup_time"].upper():
            formatting_issues.append(f"{tid} (time='{r['pickup_time']}')")

    negative_values = []
    extreme_outliers = []
    logical_issues = []

    for r in rows:
        tid = r["trip_id"]
        dist = float(r["distance_km"]) if r["distance_km"].strip() else None
        actual = float(r["actual_delivery_min"]) if r["actual_delivery_min"].strip() else None
        status = r["delivery_status"].strip().lower()

        if dist is not None and dist <= 0:
            negative_values.append(f"{tid} (distance_km={dist})")
        elif dist is not None and dist > MAX_PLAUSIBLE_DISTANCE_KM:
            extreme_outliers.append(f"{tid} (distance_km={dist})")

        if actual is not None and actual <= 0:
            negative_values.append(f"{tid} (actual_delivery_min={actual})")
        elif actual is not None and actual > MAX_PLAUSIBLE_ACTUAL_MIN:
            extreme_outliers.append(f"{tid} (actual_delivery_min={actual})")

        if status in ("unfinished", "cancelled") and actual is not None:
            logical_issues.append(f"{tid} (status={status}, actual_delivery_min={actual})")
        if status == "completed" and actual is None:
            logical_issues.append(f"{tid} (status=completed, missing actual_delivery_min)")

    return {
        "total_rows": total_rows,
        "missing_counts": missing_counts,
        "exact_duplicates": exact_duplicates,
        "formatting_issues": formatting_issues,
        "negative_values": negative_values,
        "extreme_outliers": extreme_outliers,
        "logical_issues": logical_issues,
    }


def normalize_date(raw_date: str) -> tuple[str, bool]:
    """Normalize date strings to ISO YYYY-MM-DD."""
    s = raw_date.strip()
    if "/" in s:
        dt = datetime.strptime(s, "%m/%d/%Y")
        return dt.strftime("%Y-%m-%d"), True
    return s, False


def normalize_time(raw_time: str) -> tuple[str, bool]:
    """Normalize time strings to 24-hour HH:MM."""
    s = raw_time.strip()
    if "AM" in s.upper() or "PM" in s.upper():
        dt = datetime.strptime(s, "%I:%M %p")
        return dt.strftime("%H:%M"), True
    return s, False


def clean_rows(raw_rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], dict[str, int]]:
    """Apply deterministic cleaning rules and return cleaned rows plus action counts."""
    counts = Counter()
    seen_keys: set[tuple[str, ...]] = set()
    cleaned: list[dict[str, str]] = []

    raw_cols = list(raw_rows[0].keys()) if raw_rows else []

    for r in raw_rows:
        row_key = tuple(r[c] for c in raw_cols)
        if row_key in seen_keys:
            counts["duplicates_dropped"] += 1
            continue
        seen_keys.add(row_key)

        row = dict(r)

        # Standardize area
        area_norm = AREA_CANONICAL.get(row["area"].strip().lower(), row["area"].strip())
        if area_norm != row["area"]:
            counts["area_standardized"] += 1
        row["area"] = area_norm

        # Standardize delivery_method
        method_norm = row["delivery_method"].strip().lower()
        if method_norm != row["delivery_method"]:
            counts["method_standardized"] += 1
        row["delivery_method"] = method_norm

        # Standardize delivery_status
        status_norm = row["delivery_status"].strip().lower()
        if status_norm != row["delivery_status"]:
            counts["status_standardized"] += 1
        row["delivery_status"] = status_norm

        # Standardize weather_condition
        weather_norm = row["weather_condition"].strip().lower()
        if not weather_norm:
            weather_norm = "unknown"
            counts["weather_filled_unknown"] += 1
        row["weather_condition"] = weather_norm

        # Standardize pickup_date and pickup_time
        date_norm, date_changed = normalize_date(row["pickup_date"])
        if date_changed:
            counts["dates_standardized"] += 1
        row["pickup_date"] = date_norm

        time_norm, time_changed = normalize_time(row["pickup_time"])
        if time_changed:
            counts["times_standardized"] += 1
        row["pickup_time"] = time_norm

        # Clear actual_delivery_min on non-completed trips
        if row["delivery_status"] in ("unfinished", "cancelled") and row["actual_delivery_min"].strip():
            row["actual_delivery_min"] = ""
            counts["non_completed_actual_cleared"] += 1

        # Evaluate plausibility & ETA scoring eligibility
        dist = float(row["distance_km"])
        actual = float(row["actual_delivery_min"]) if row["actual_delivery_min"].strip() else None

        flags: list[str] = []
        if row["delivery_status"] != "completed":
            flags.append(f"status_{row['delivery_status']}")
        if dist <= 0:
            flags.append("negative_distance")
            counts["flagged_negative_distance"] += 1
        elif dist > MAX_PLAUSIBLE_DISTANCE_KM:
            flags.append("extreme_distance_outlier")
            counts["flagged_extreme_distance"] += 1

        if row["delivery_status"] == "completed":
            if actual is None:
                flags.append("missing_actual_time")
                counts["flagged_missing_actual"] += 1
            elif actual <= 0:
                flags.append("negative_actual_time")
                counts["flagged_negative_actual"] += 1
            elif actual > MAX_PLAUSIBLE_ACTUAL_MIN:
                flags.append("extreme_actual_outlier")
                counts["flagged_extreme_actual"] += 1

        is_valid_for_eta = (
            row["delivery_status"] == "completed"
            and actual is not None
            and 0 < actual <= MAX_PLAUSIBLE_ACTUAL_MIN
            and 0 < dist <= MAX_PLAUSIBLE_DISTANCE_KM
        )

        row["quality_flag"] = ";".join(flags) if flags else "ok"
        row["is_valid_for_eta"] = "True" if is_valid_for_eta else "False"
        cleaned.append(row)

    counts["final_rows"] = len(cleaned)
    counts["valid_for_eta_rows"] = sum(1 for r in cleaned if r["is_valid_for_eta"] == "True")
    return cleaned, dict(counts)


def print_audit_and_summary(audit: dict[str, object], counts: dict[str, int]) -> None:
    """Print before-cleaning audit and after-cleaning summary to stdout."""
    print("=== BEFORE-CLEANING AUDIT (data/raw/deliveries_raw.csv) ===")
    print(f"Total raw rows: {audit['total_rows']}")
    print(f"Exact duplicate rows: {audit['exact_duplicates']}")
    print("Missing values per column:")
    for col, n in audit["missing_counts"].items():
        if n > 0:
            print(f"  - {col}: {n}")
    print(f"Formatting/casing issues ({len(audit['formatting_issues'])}): {', '.join(audit['formatting_issues'])}")
    print(f"Negative/implausible values ({len(audit['negative_values'])}): {', '.join(audit['negative_values'])}")
    print(f"Extreme outliers ({len(audit['extreme_outliers'])}): {', '.join(audit['extreme_outliers'])}")
    print(f"Logical/status issues ({len(audit['logical_issues'])}): {', '.join(audit['logical_issues'])}")
    print()
    print("=== CLEANING SUMMARY ===")
    for k, v in counts.items():
        print(f"  - {k}: {v}")


def write_cleaned_csv(rows: list[dict[str, str]], path: Path) -> None:
    """Write cleaned rows to data/cleaned/deliveries_cleaned.csv."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_cleaning_log(audit: dict[str, object], counts: dict[str, int], path: Path) -> None:
    """Write a markdown summary of all cleaning actions to docs/cleaning_log.md."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Data Cleaning Log",
        "",
        "Source: `data/raw/deliveries_raw.csv` (left untouched)",
        "Output: `data/cleaned/deliveries_cleaned.csv`",
        "",
        "## Before-Cleaning Audit",
        f"- **Total raw rows**: {audit['total_rows']}",
        f"- **Exact duplicate rows**: {audit['exact_duplicates']}",
        "- **Missing values**:",
    ]
    for col, n in audit["missing_counts"].items():
        if n > 0:
            lines.append(f"  - `{col}`: {n}")
    lines.extend([
        f"- **Formatting/casing issues**: {len(audit['formatting_issues'])} ({', '.join(audit['formatting_issues'])})",
        f"- **Negative/implausible values**: {len(audit['negative_values'])} ({', '.join(audit['negative_values'])})",
        f"- **Extreme outliers**: {len(audit['extreme_outliers'])} ({', '.join(audit['extreme_outliers'])})",
        f"- **Logical/status issues**: {len(audit['logical_issues'])} ({', '.join(audit['logical_issues'])})",
        "",
        "## Cleaning Rules & Row Counts",
        "",
        "| Cleaning Action | Rows Affected | Rationale |",
        "|---|---:|---|",
        f"| Drop exact duplicate rows | {counts.get('duplicates_dropped', 0)} | Remove repeated log entries while keeping first occurrence |",
        f"| Standardize `area` whitespace/casing | {counts.get('area_standardized', 0)} | Map to canonical area labels |",
        f"| Standardize `delivery_method` casing/whitespace | {counts.get('method_standardized', 0)} | Normalize to `bicycle` / `scooter` |",
        f"| Standardize `delivery_status` casing | {counts.get('status_standardized', 0)} | Normalize to `completed` / `unfinished` / `cancelled` |",
        f"| Fill blank `weather_condition` as `unknown` | {counts.get('weather_filled_unknown', 0)} | Avoid fabricating missing pickup weather |",
        f"| Standardize `pickup_date` to `YYYY-MM-DD` | {counts.get('dates_standardized', 0)} | Convert `MM/DD/YYYY` to ISO date format |",
        f"| Standardize `pickup_time` to `HH:MM` (24h) | {counts.get('times_standardized', 0)} | Convert 12-hour `AM/PM` to 24-hour format |",
        f"| Clear `actual_delivery_min` on non-completed trips | {counts.get('non_completed_actual_cleared', 0)} | Cancelled/unfinished orders have no valid completion time |",
        f"| Flag negative `actual_delivery_min` (`<= 0`) | {counts.get('flagged_negative_actual', 0)} | Sensor/clock sync error; excluded from ETA scoring |",
        f"| Flag negative `distance_km` (`<= 0`) | {counts.get('flagged_negative_distance', 0)} | Implausible distance; excluded from ETA scoring |",
        f"| Flag extreme `actual_delivery_min` (`> {MAX_PLAUSIBLE_ACTUAL_MIN}`) | {counts.get('flagged_extreme_actual', 0)} | App left running after drop; excluded from ETA scoring |",
        f"| Flag extreme `distance_km` (`> {MAX_PLAUSIBLE_DISTANCE_KM}`) | {counts.get('flagged_extreme_distance', 0)} | Implausible local bicycle distance; excluded from ETA scoring |",
        f"| Flag `completed` trips missing `actual_delivery_min` | {counts.get('flagged_missing_actual', 0)} | Cannot compute error without actual duration |",
        "",
        "## Post-Cleaning Summary",
        f"- **Unique rows retained in `deliveries_cleaned.csv`**: {counts['final_rows']}",
        f"- **Valid completed trips for ETA accuracy scoring (`is_valid_for_eta = True`)**: {counts['valid_for_eta_rows']}",
        "- **Non-completed trips (`unfinished` / `cancelled`)**: Kept in `deliveries_cleaned.csv` for operational tracking, excluded from ETA accuracy metrics.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    raw_rows = load_raw_rows(RAW_PATH)
    audit = audit_raw_data(raw_rows)
    cleaned, counts = clean_rows(raw_rows)
    print_audit_and_summary(audit, counts)
    write_cleaned_csv(cleaned, CLEANED_PATH)
    write_cleaning_log(audit, counts, LOG_PATH)
    print(f"\nSaved cleaned dataset -> {CLEANED_PATH}")
    print(f"Saved cleaning log    -> {LOG_PATH}")


if __name__ == "__main__":
    main()
