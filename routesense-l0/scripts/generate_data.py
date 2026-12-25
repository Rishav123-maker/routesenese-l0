"""Generate synthetic delivery records for Route Sense (L0).

Creates data/raw/deliveries_raw.csv with ~120 records across two areas
(Bengaluru and Mumbai) over a 2-week period in December 2026, including
deliberate data quality issues for downstream inspection and cleaning.
"""

from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 42
NUM_BASE_RECORDS = 117  # + 3 injected duplicates = 120 total rows
START_DATE = date(2026, 12, 1)
NUM_DAYS = 14

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "data" / "raw" / "deliveries_raw.csv"

AREAS = [
    "Bengaluru (Indiranagar & Koramangala)",
    "Mumbai (Bandra & Andheri)",
]

METHODS = ["bicycle", "scooter"]

WEATHER_CONDITIONS = ["clear", "cloudy", "fog", "light_rain"]
WEATHER_WEIGHTS = [0.45, 0.25, 0.20, 0.10]

SPEED_KMH = {
    "bicycle": 12.0,
    "scooter": 24.0,
}

OVERHEAD_MIN = {
    "bicycle": 4.0,
    "scooter": 5.0,
}

WEATHER_MULTIPLIER = {
    "clear": 1.00,
    "cloudy": 1.05,
    "fog": 1.20,
    "light_rain": 1.25,
}

AREA_MULTIPLIER = {
    "Bengaluru (Indiranagar & Koramangala)": 1.05,
    "Mumbai (Bandra & Andheri)": 1.10,
}

AREA_A_NOTES = [
    "100 Feet Road drop",
    "12th Main junction",
    "Koramangala 4th Block",
    "Sony World signal",
    "Routine dispatch",
    "",
]

AREA_B_NOTES = [
    "Linking Road drop",
    "Pali Hill lane",
    "Andheri West station road",
    "Lokhandwala market",
    "Routine dispatch",
    "",
]

COLUMNS = [
    "trip_id",
    "area",
    "delivery_method",
    "pickup_date",
    "pickup_time",
    "distance_km",
    "weather_condition",
    "estimated_eta_min",
    "actual_delivery_min",
    "delivery_status",
    "is_synthetic",
    "notes",
]


def is_peak_hour(hour: int, minute: int) -> bool:
    """Return True if pickup falls in lunch (12:00-14:00) or evening (18:00-20:30) rush."""
    total_minutes = hour * 60 + minute
    return (12 * 60 <= total_minutes <= 14 * 60) or (18 * 60 <= total_minutes <= 20 * 60 + 30)


def compute_pickup_eta(
    method: str,
    distance_km: float,
    weather: str,
    area: str,
    hour: int,
    minute: int,
) -> float:
    """Compute estimated ETA in minutes using only information known at pickup."""
    travel_min = (distance_km / SPEED_KMH[method]) * 60.0
    base_min = OVERHEAD_MIN[method] + travel_min
    peak_mult = 1.15 if is_peak_hour(hour, minute) else 1.00
    eta = base_min * WEATHER_MULTIPLIER[weather] * AREA_MULTIPLIER[area] * peak_mult
    return round(eta, 1)


def sample_actual_delivery_min(
    rng: random.Random,
    eta_min: float,
    method: str,
    weather: str,
    hour: int,
    minute: int,
) -> float:
    """Simulate actual delivery duration around the pickup ETA with realistic variance."""
    # Scooters experience slightly more variance in peak traffic; bicycles tire slightly in rain
    sigma = max(2.0, 0.12 * eta_min)
    bias = 0.0
    if method == "scooter" and is_peak_hour(hour, minute):
        bias += 1.5
    if method == "bicycle" and weather == "light_rain":
        bias += 2.0
    actual = rng.gauss(eta_min + bias, sigma)
    return round(max(3.0, actual), 1)


def generate_base_records(rng: random.Random) -> list[dict[str, str]]:
    """Generate clean base delivery records before injecting data quality issues."""
    records: list[dict[str, str]] = []

    for idx in range(1, NUM_BASE_RECORDS + 1):
        trip_id = f"RS-{20261200 + idx:08d}"
        area = rng.choice(AREAS)
        method = rng.choices(METHODS, weights=[0.42, 0.58], k=1)[0]

        day_offset = rng.randint(0, NUM_DAYS - 1)
        pickup_dt = START_DATE + timedelta(days=day_offset)

        # Typical operating hours 08:00 to 21:45
        hour = rng.randint(8, 21)
        minute = rng.randint(0, 59) if hour < 21 else rng.randint(0, 45)

        if method == "bicycle":
            distance_km = round(rng.uniform(0.8, 5.5), 2)
        else:
            distance_km = round(rng.uniform(1.5, 12.0), 2)

        weather = rng.choices(WEATHER_CONDITIONS, weights=WEATHER_WEIGHTS, k=1)[0]
        eta_min = compute_pickup_eta(method, distance_km, weather, area, hour, minute)

        # ~87% completed, ~7% unfinished, ~6% cancelled
        status = rng.choices(
            ["completed", "unfinished", "cancelled"],
            weights=[0.87, 0.07, 0.06],
            k=1,
        )[0]

        if status == "completed":
            actual_min = str(
                sample_actual_delivery_min(rng, eta_min, method, weather, hour, minute)
            )
        else:
            actual_min = ""

        if status == "cancelled":
            note = rng.choice(["Customer cancelled before dispatch", "Order cancelled at pickup"])
        elif status == "unfinished":
            note = rng.choice(["Rider unreachable near drop", "Handover pending at cutoff"])
        else:
            note_pool = AREA_A_NOTES if area.startswith("Bengaluru") else AREA_B_NOTES
            note = rng.choice(note_pool)

        records.append(
            {
                "trip_id": trip_id,
                "area": area,
                "delivery_method": method,
                "pickup_date": pickup_dt.isoformat(),
                "pickup_time": f"{hour:02d}:{minute:02d}",
                "distance_km": f"{distance_km:.2f}",
                "weather_condition": weather,
                "estimated_eta_min": f"{eta_min:.1f}",
                "actual_delivery_min": actual_min,
                "delivery_status": status,
                "is_synthetic": "True",
                "notes": note,
            }
        )

    return records


def inject_quality_issues(rng: random.Random, records: list[dict[str, str]]) -> list[dict[str, str]]:
    """Inject realistic data quality issues for downstream cleaning tasks."""
    completed_indices = [i for i, r in enumerate(records) if r["delivery_status"] == "completed"]
    cancelled_indices = [i for i, r in enumerate(records) if r["delivery_status"] == "cancelled"]

    # 1. Negative actual delivery time (implausible value)
    idx_neg_time = completed_indices[0]
    records[idx_neg_time]["actual_delivery_min"] = "-12.5"
    records[idx_neg_time]["notes"] = "Sensor clock sync error?"

    # 2. Negative distance (implausible value)
    idx_neg_dist = completed_indices[1]
    records[idx_neg_dist]["distance_km"] = "-2.30"

    # 3. Extreme delivery time outlier
    idx_outlier_time = completed_indices[2]
    records[idx_outlier_time]["actual_delivery_min"] = "245.0"
    records[idx_outlier_time]["notes"] = "App left running after drop"

    # 4. Extreme distance outlier for a local bicycle trip
    idx_outlier_dist = completed_indices[3]
    records[idx_outlier_dist]["delivery_method"] = "bicycle"
    records[idx_outlier_dist]["distance_km"] = "84.50"

    # 5. Missing values on completed rows
    idx_missing_actual = completed_indices[4]
    records[idx_missing_actual]["actual_delivery_min"] = ""
    records[idx_missing_actual]["notes"] = "Missing completion timestamp"

    idx_missing_weather = completed_indices[5]
    records[idx_missing_weather]["weather_condition"] = ""

    # 6. Inconsistent formatting (whitespace, casing, date/time formats)
    idx_fmt_1 = completed_indices[6]
    records[idx_fmt_1]["area"] = "  bengaluru (indiranagar & koramangala) "
    records[idx_fmt_1]["delivery_method"] = "Scooter"
    records[idx_fmt_1]["delivery_status"] = "Completed"

    idx_fmt_2 = completed_indices[7]
    records[idx_fmt_2]["area"] = "MUMBAI (BANDRA & ANDHERI)"
    records[idx_fmt_2]["delivery_method"] = "BICYCLE "
    parsed_date = datetime.strptime(records[idx_fmt_2]["pickup_date"], "%Y-%m-%d")
    records[idx_fmt_2]["pickup_date"] = parsed_date.strftime("%m/%d/%Y")

    idx_fmt_3 = completed_indices[8]
    parsed_time = datetime.strptime(records[idx_fmt_3]["pickup_time"], "%H:%M")
    records[idx_fmt_3]["pickup_time"] = parsed_time.strftime("%I:%M %p").lstrip("0")

    # 7. Logical inconsistency: cancelled order with populated actual_delivery_min
    if cancelled_indices:
        idx_cancelled = cancelled_indices[0]
        records[idx_cancelled]["actual_delivery_min"] = "18.4"

    # 8. Inject 3 duplicate rows
    dup_sources = [completed_indices[9], completed_indices[10], completed_indices[11]]
    for src_idx in dup_sources:
        insert_pos = rng.randint(0, len(records))
        records.insert(insert_pos, dict(records[src_idx]))

    return records


def main() -> None:
    """Generate and write data/raw/deliveries_raw.csv."""
    rng = random.Random(SEED)
    records = generate_base_records(rng)
    records = inject_quality_issues(rng, records)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(records)

    print(f"Generated {len(records)} rows -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
