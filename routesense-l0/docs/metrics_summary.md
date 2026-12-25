# ETA Accuracy Metrics Summary

Evaluated strictly on `completed` deliveries with `is_valid_for_eta = True` (`n = 90`).
Error is defined as `actual_delivery_min - estimated_eta_min` (positive Bias = underestimated ETA).

## Overall Accuracy

| Metric | Value |
|---|---:|
| Valid Completed Trips (`n`) | 90 |
| MAE (Mean Absolute Error) | 2.88 min |
| RMSE (Root Mean Squared Error) | 3.77 min |
| Bias (Mean Error) | +0.77 min (Underestimated) |
| MAPE (Mean Absolute % Error) | 11.05% |

## Breakdown by Area

| Segment | n | MAE (min) | RMSE (min) | Bias (min) | MAPE (%) | Direction |
|---|---:|---:|---:|---:|---:|---|
| Bengaluru (Indiranagar & Koramangala) | 44 | 3.17 | 4.15 | +0.86 | 12.30% | Underestimated |
| Mumbai (Bandra & Andheri) | 46 | 2.59 | 3.37 | +0.69 | 9.84% | Underestimated |

## Breakdown by Delivery Method

| Segment | n | MAE (min) | RMSE (min) | Bias (min) | MAPE (%) | Direction |
|---|---:|---:|---:|---:|---:|---|
| bicycle | 22 | 1.90 | 2.67 | +1.01 | 8.14% | Underestimated |
| scooter | 68 | 3.19 | 4.06 | +0.70 | 11.99% | Underestimated |

## Breakdown by Weather Condition

| Segment | n | MAE (min) | RMSE (min) | Bias (min) | MAPE (%) | Direction |
|---|---:|---:|---:|---:|---:|---|
| clear | 42 | 2.45 | 3.25 | +1.07 | 10.62% | Underestimated |
| cloudy | 22 | 3.21 | 4.27 | +0.11 | 10.95% | Near-neutral |
| fog | 14 | 3.57 | 4.46 | +1.10 | 11.99% | Underestimated |
| light_rain | 11 | 3.19 | 3.76 | +0.59 | 12.53% | Underestimated |
| unknown | 1 | 0.30 | 0.30 | +0.30 | 1.51% | Underestimated |

## Hypothesis Test: Pickup Formula Calibration

**Adjustment tested (pickup-only inputs):**
1. Increase `fog` weather multiplier from `1.20` to `1.25`.
2. Add a `+1.5 min` peak-hour traffic buffer for `scooter` pickups.

| Scope | Metric | Baseline | Adjusted | Change |
|---|---|---:|---:|---:|
| Overall (`n=90`) | MAE | 2.88 min | 3.02 min | +0.14 min |
| Overall (`n=90`) | RMSE | 3.77 min | 3.90 min | +0.13 min |
| Overall (`n=90`) | Bias | +0.77 min | +0.18 min | -0.59 min |
| Overall (`n=90`) | MAPE | 11.05% | 11.89% | +0.84% |
| Fog (`n=14`) | MAE | 3.57 min | 3.73 min | +0.16 min |
| Fog (`n=14`) | Bias | +1.10 min | -0.44 min | -1.54 min |
| Peak Scooter (`n=21`) | MAE | 3.86 min | 3.95 min | +0.09 min |
| Peak Scooter (`n=21`) | Bias | +0.62 min | -1.06 min | -1.68 min |
