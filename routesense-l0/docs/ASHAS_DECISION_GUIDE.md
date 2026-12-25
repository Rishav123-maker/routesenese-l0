# Task 7: Asha's Decision Guide & 10–15 Min Video Script

## 1. What Asha Should Keep, Change, and Investigate Further

| Action | Recommendation | Supporting Evidence |
|---|---|---|
| **Keep doing** | Keep computing `estimated_eta_min` strictly from **pickup-time inputs** (`delivery_method`, `distance_km`, `weather_condition`, `area`, `pickup_time`) and keep `data/raw/` immutable. | Prevents future leakage; [DATA_DICTIONARY.md](../data/raw/DATA_DICTIONARY.md), [trip_walkthrough.md](trip_walkthrough.md). |
| **Keep doing** | Keep tracking in-transit updates separately in [eta_events.csv](../data/cleaned/eta_events.csv) and filtering ETA accuracy to `is_valid_for_eta = True` (`n = 90`). | Prevents double-counting deliveries and keeps `245.0` / `-12.5` min outliers from distorting RMSE (`3.77` vs `21.52` min in [sensitivity_tests.md](sensitivity_tests.md)). |
| **Change** | **Add a small, gentle calibration** (e.g., `+0.75 min` baseline buffer or `fog = 1.23`) rather than a large `+1.5 min` peak-scooter step, and **tell the next customer a range** (e.g., `ETA ± 3 min` for scooters, `ETA ± 2 min` for bicycles). | Overall Bias is `+0.77 min` (underestimated) and MAE is `2.88 min` (`1.90` bicycle vs `3.19` scooter). Testing `+1.5 min` over-corrected peak scooters (`+0.62 → -1.06 min`, [metrics_summary.md](metrics_summary.md)). |
| **Change** | Enforce **unit checks (`eta_unit = minutes`)**, **deduplication**, and **app-timer guardrails** at ingestion. | A single un-normalized seconds value (`1182.0`) flipped Bias to `-12.14 min` and RMSE to `122.44 min` ([sensitivity_tests.md](sensitivity_tests.md)). |
| **Investigate further** | Audit **Bengaluru arterial & morning `fog` delays**, the **`RS-20261203` app-left-running bug**, and the **`11` `unfinished` trips**. | `fog` has the highest MAE (`3.57 min`, Bias `+1.10 min`) and Bengaluru (`3.17 min`) lags Mumbai (`2.59 min`). |

---

## 2. Assumptions & Excluded Trips Summary
- **Synthetic dataset**: All `120` raw rows (`is_synthetic = True`) cover `2026-12-01` to `2026-12-14` across Bengaluru and Mumbai.
- **Left out of ETA accuracy (`30` raw rows / `27` unique rows)**:
  - `3` exact duplicates (`RS-20261212`, `RS-20261213`, `RS-20261214`) dropped.
  - `11` `unfinished` and `11` `cancelled` trips retained in [deliveries_cleaned.csv](../data/cleaned/deliveries_cleaned.csv) with blank `actual_delivery_min`.
  - `5` flagged `completed` anomalies (`RS-20261201`, `RS-20261202`, `RS-20261203`, `RS-20261204`, `RS-20261206`) retained with `quality_flag` and `is_valid_for_eta = False` ([cleaning_log.md](cleaning_log.md)).

---

## 3. 10–15 Minute Video Walkthrough Outline

1. **0:00–2:00 | Project Goal, Assumptions & Pickup Formula**
   - Show [README.md](../README.md) and [DATA_DICTIONARY.md](../data/raw/DATA_DICTIONARY.md). Explain `is_synthetic = True` and why `estimated_eta_min` uses only pickup-time inputs.
2. **2:00–4:30 | Raw Audit, Cleaning Decisions & `eta_events.csv`**
   - Run `python scripts/clean_data.py` and walk through [cleaning_log.md](cleaning_log.md): `120 → 117 → 90` valid trips, why `RS-20261203` (`245.0` min) was flagged rather than deleted or capped, and how [eta_events.csv](../data/cleaned/eta_events.csv) handles second in-transit estimates.
3. **4:30–7:00 | End-to-End Single Trip Check (`RS-20261216`)**
   - Walk through [trip_walkthrough.md](trip_walkthrough.md): verify `41.8 min` from pickup inputs (`11.26 km`, `scooter`, `fog`, `08:07`, Bengaluru) vs. `52.4 min` actual (`+10.6 min` error).
4. **7:00–10:00 | Accuracy Metrics & Visuals**
   - Run `python scripts/analyze_eta.py` and `python scripts/generate_charts.py`. Show [metrics_summary.md](metrics_summary.md) and the 4 PNGs in `docs/figures/` (`MAE = 2.88`, `RMSE = 3.77`, `Bias = +0.77`, `fog` worst at `3.57`).
5. **10:00–12:30 | Sensitivity & Hypothesis Tests**
   - Run `python scripts/sensitivity_tests.py` and show [sensitivity_tests.md](sensitivity_tests.md) (15-min quote test, 1,200-sec unit mismatch, duplicate test, and outlier re-inclusion) plus the `fog`/peak-scooter calibration test.
6. **12:30–14:00 | Limits & Final Advice to Asha**
   - Note limits (synthetic `n = 90`, small weather subgroups like `fog` `n = 14`, coarse area multipliers) and summarize Keep / Change / Investigate.

---

## 4. Student Reproduction Checklist
Another student can reproduce every number from the project root:
```bash
python -m pip install matplotlib
python scripts/clean_data.py
python scripts/analyze_eta.py
python scripts/generate_charts.py
python scripts/sensitivity_tests.py
```
Then inspect `RS-20261216` in [deliveries_cleaned.csv](../data/cleaned/deliveries_cleaned.csv) and [trip_walkthrough.md](trip_walkthrough.md).
