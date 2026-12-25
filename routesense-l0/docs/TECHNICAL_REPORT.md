# Route Sense (L0) — Technical Report

## 1. Dataset Overview
- **Project**: Route Sense (L0: Foundation and Dataset Preparation)
- **Synthetic Data Disclosure**: All records are **synthetic** (`is_synthetic = True`), generated reproducibly (`SEED = 42`) by [scripts/generate_data.py](../scripts/generate_data.py) and stored immutably in [data/raw/deliveries_raw.csv](../data/raw/deliveries_raw.csv).
- **Scope**: `120` raw delivery records (`117` unique trips + `3` injected duplicates) spanning `2026-12-01` to `2026-12-14` across two urban zones:
  - `Bengaluru (Indiranagar & Koramangala)`
  - `Mumbai (Bandra & Andheri)`
- **Pickup ETA Formula (No Future Leakage)**: Computed strictly from pickup-time inputs (`delivery_method`, `distance_km`, `weather_condition`, `area`, `pickup_time`) as documented in [DATA_DICTIONARY.md](../data/raw/DATA_DICTIONARY.md).

---

## 2. Data Quality Issues & Cleaning Decisions

Running [scripts/clean_data.py](../scripts/clean_data.py) on the untouched raw CSV identified and resolved the following issues (full counts in [cleaning_log.md](cleaning_log.md)):

| Issue Category | Raw Findings | Cleaning Decision |
|---|---|---|
| Exact duplicates | `3` duplicate rows (`RS-20261212`, `RS-20261213`, `RS-20261214`) | Dropped duplicates, keeping first occurrence (`117` unique rows) |
| Formatting & casing | `2` area strings, `2` method strings, `1` status string, `1` `MM/DD/YYYY` date, `1` 12-hour `AM/PM` time | Standardized to canonical area names, lowercase enums, ISO `YYYY-MM-DD`, and 24-hour `HH:MM` |
| Missing values | `1` blank `weather_condition`; `1` `completed` row missing `actual_delivery_min` (`RS-20261206`) | Filled blank weather as `unknown`; flagged `RS-20261206` as invalid for ETA scoring |
| Logical inconsistency | `1` `cancelled` row (`RS-20261209`) had `actual_delivery_min = 18.4` | Cleared `actual_delivery_min` on non-completed trips |
| Negative / extreme outliers | `RS-20261201` (`actual = -12.5`), `RS-20261202` (`dist = -2.30`), `RS-20261203` (`actual = 245.0`), `RS-20261204` (`dist = 84.50`) | Retained in `deliveries_cleaned.csv` with `quality_flag` and `is_valid_for_eta = False` |
| Non-completed trips | `11` `unfinished` + `11` `cancelled` trips | Retained for operational tracking; excluded from ETA accuracy scoring |

After cleaning, **`90` completed deliveries** (`is_valid_for_eta = True`) are eligible for ETA accuracy evaluation. To support in-transit ETA updates without double-counting deliveries, [eta_events.csv](../data/cleaned/eta_events.csv) models ETA messages as a child event log (`estimate_id`, `estimate_seq`, `estimate_stage`, `estimated_at`, `estimated_eta_min`, `eta_unit`, `trigger_new_info`) linked to a single `trip_id` (demonstrated on `RS-20261216` and `RS-20261211`).

![Effect of Cleaning on Actual Delivery Times](figures/outliers_before_after.png)

---

## 3. Parcel Journey Walkthrough
A step-by-step trace of trip `RS-20261216` (`scooter`, `11.26 km`, `fog`, `08:07` in Bengaluru) is documented in [trip_walkthrough.md](trip_walkthrough.md). Its pickup ETA was `41.8 min` while actual delivery took `52.4 min` (`+10.6 min` error), illustrating how morning fog and long-distance variance compound into underestimation.

---

## 4. ETA Accuracy Analysis

Evaluated on the `90` valid completed trips via [scripts/analyze_eta.py](../scripts/analyze_eta.py) (full tables in [metrics_summary.md](metrics_summary.md)):

- **Overall**: `MAE = 2.88 min`, `RMSE = 3.77 min`, `Bias = +0.77 min`, `MAPE = 11.05%`.
- **Systematic Underestimation**: Overall Bias is `+0.77 min` (`actual > estimated`), and every major segment shows positive bias:
  - **By Area**: Bengaluru (`MAE = 3.17 min`, `Bias = +0.86 min`) has larger errors than Mumbai (`MAE = 2.59 min`, `Bias = +0.69 min`).
  - **By Method**: Scooters have higher absolute error (`MAE = 3.19 min`, `RMSE = 4.06 min`, `Bias = +0.70 min`) than bicycles (`MAE = 1.90 min`, `RMSE = 2.67 min`, `Bias = +1.01 min`), reflecting longer scooter trip distances.
  - **By Weather**: `fog` is the worst-performing weather segment (`MAE = 3.57 min`, `RMSE = 4.46 min`, `Bias = +1.10 min`), followed by `cloudy` (`MAE = 3.21 min`) and `light_rain` (`MAE = 3.19 min`).

| Actual vs. Estimated | Error Distribution |
|---|---|
| ![Actual vs Estimated](figures/actual_vs_estimated.png) | ![Error Distribution](figures/error_distribution.png) |

![MAE by Segment](figures/mae_by_segment.png)

---

## 5. Hypothesis Test Results

**Hypothesis**: Increasing the `fog` weather multiplier (`1.20 → 1.25`) and adding a `+1.5 min` peak-hour traffic buffer for `scooter` pickups (using only pickup-time inputs) will reduce overall Bias and improve `fog` / peak-scooter accuracy.

| Scope | Metric | Baseline | Adjusted | Change |
|---|---|---:|---:|---:|
| Overall (`n=90`) | MAE | `2.88 min` | `3.02 min` | `+0.14 min` |
| Overall (`n=90`) | RMSE | `3.77 min` | `3.90 min` | `+0.13 min` |
| Overall (`n=90`) | Bias | `+0.77 min` | `+0.18 min` | `-0.59 min` |
| Overall (`n=90`) | MAPE | `11.05%` | `11.55%` | `+0.50%` |
| Fog (`n=14`) | MAE | `3.57 min` | `3.73 min` | `+0.16 min` |
| Fog (`n=14`) | Bias | `+1.10 min` | `-0.44 min` | `-1.54 min` |
| Peak Scooter (`n=19`) | MAE | `3.86 min` | `3.95 min` | `+0.09 min` |
| Peak Scooter (`n=19`) | Bias | `+0.62 min` | `-1.06 min` | `-1.68 min` |

**Interpretation**: The adjustment eliminated 77% of overall positive bias (`+0.77 → +0.18 min`), **but** slightly increased MAE (`2.88 → 3.02 min`) because a flat `+1.5 min` peak-scooter buffer over-corrected peak-hour scooter trips (`Bias: +0.62 → -1.06 min`). A smaller, targeted calibration (e.g., `+0.75 min` uniform offset or `fog = 1.23` without a `+1.5 min` scooter step) would center bias without inflating MAE.

---

## 6. Limitations
1. **Synthetic Data**: While grounded in realistic urban delivery assumptions, the dataset (`n = 90` valid trips) is synthetic and small; segment sample sizes like `fog` (`n = 14`) and `light_rain` (`n = 11`) have wide variance.
2. **Coarse Features**: Zone-level multipliers (`Bengaluru` vs. `Mumbai`) do not capture micro-route bottlenecks, traffic signal density, or rider-specific speed differences.

---

## 7. Final Recommendations
1. **Keep `data/raw/` immutable** and enforce the automated validation flags (`is_valid_for_eta`) in downstream pipelines so sensor/app outliers (`-12.5`, `245.0`) never skew SLA reporting.
2. **Apply a gentler pickup calibration** (e.g., `+0.75 min` baseline offset or `fog = 1.23` rather than `+1.5 min` peak-scooter step) and validate on a larger sample before production rollout.
3. **Investigate Bengaluru arterial & fog delays**: Focus operational routing improvements on long-distance scooter trips in Bengaluru during morning fog.
