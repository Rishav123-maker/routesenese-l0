# Data Dictionary: `deliveries_raw.csv`

## Overview
- **Project**: Route Sense (L0: Foundation and Dataset Preparation)
- **Dataset**: `data/raw/deliveries_raw.csv`
- **Synthetic**: Yes (`is_synthetic = True` for all records). Generated reproducibly by [scripts/generate_data.py](../../scripts/generate_data.py) (`SEED = 42`).
- **Date Range**: 2026-12-01 to 2026-12-14 (14 days).
- **Geographic Areas**:
  - `Bengaluru (Indiranagar & Koramangala)` — Area A
  - `Mumbai (Bandra & Andheri)` — Area B
- **Record Count**: ~120 rows (117 base records + 3 injected duplicate rows).

> [!NOTE]
> `data/raw/deliveries_raw.csv` is immutable. It intentionally contains realistic data quality issues (duplicate rows, missing values, negative/implausible numbers, extreme outliers, inconsistent casing/whitespace, mixed date/time formats, and a logical status mismatch) for inspection and cleaning in downstream tasks.

---

## Column Definitions

| Column | Type | Description |
|---|---|---|
| `trip_id` | string | Unique delivery identifier (`RS-2026120XXX`). |
| `area` | string | Delivery zone (`Bengaluru (Indiranagar & Koramangala)` or `Mumbai (Bandra & Andheri)`). |
| `delivery_method` | string | Vehicle type used (`bicycle` or `scooter`). |
| `pickup_date` | string | Date of pickup (standard ISO `YYYY-MM-DD`; raw data includes deliberate format variations). |
| `pickup_time` | string | Time of pickup in 24-hour `HH:MM` format (operating window `08:00`–`21:45`; raw data includes deliberate format variations). |
| `distance_km` | float | Estimated route distance in kilometers known at pickup. |
| `weather_condition` | string | Observed weather at pickup (`clear`, `cloudy`, `fog`, `light_rain`). |
| `estimated_eta_min` | float | Pickup-time ETA prediction in minutes, computed strictly from pickup-time inputs. |
| `actual_delivery_min` | float / blank | Actual observed delivery duration in minutes. Left blank for `unfinished` and `cancelled` deliveries. |
| `delivery_status` | string | Outcome status: `completed` (~87%), `unfinished` (~7%), or `cancelled` (~6%). |
| `is_synthetic` | boolean | Always `True` to mark synthetic origin. |
| `notes` | string | Optional operational or anomaly notes. |

---

## Pickup ETA Formula

The `estimated_eta_min` is calculated **strictly from information available at pickup** (`delivery_method`, `distance_km`, `weather_condition`, `area`, and `pickup_time`):

$$\text{estimated\_eta\_min} = \text{round}\left(\left(\text{overhead} + \frac{\text{distance\_km}}{\text{speed\_kmh}} \times 60\right) \times M_{\text{weather}} \times M_{\text{area}} \times M_{\text{peak}}, \, 1\right)$$

### Parameters & Assumptions

1. **Speed & Pickup/Handoff Overhead**
   - `bicycle`: `12.0 km/h` base speed, `4.0 min` overhead (typical distance `0.8`–`5.5 km`).
   - `scooter`: `24.0 km/h` base speed, `5.0 min` overhead (typical distance `1.5`–`12.0 km`).
2. **Weather Multiplier ($M_{\text{weather}}$)**
   - `clear`: `1.00`
   - `cloudy`: `1.05`
   - `fog`: `1.20` (early morning winter mist)
   - `light_rain`: `1.25`
3. **Area Congestion Multiplier ($M_{\text{area}}$)**
   - `Bengaluru (Indiranagar & Koramangala)`: `1.05` (arterial junction traffic)
   - `Mumbai (Bandra & Andheri)`: `1.10` (dense commercial corridor traffic)
4. **Peak-Hour Multiplier ($M_{\text{peak}}$)**
   - `1.15` during lunch rush (`12:00`–`14:00`) and evening rush (`18:00`–`20:30`).
   - `1.00` during off-peak hours.
5. **Actual Delivery Simulation**
   - For `completed` trips, `actual_delivery_min` is sampled around `estimated_eta_min` with proportional Gaussian noise ($\sigma = \max(2.0, 0.12 \times \text{ETA})$), plus slight systematic delays for scooters during peak hours (`+1.5 min`) and bicycles in light rain (`+2.0 min`).
