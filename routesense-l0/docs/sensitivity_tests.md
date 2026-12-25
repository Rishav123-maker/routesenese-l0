# Task 6: Sensitivity & Robustness Tests

All tests were run on separate in-memory copies of `data/cleaned/deliveries_cleaned.csv` via [scripts/sensitivity_tests.py](../scripts/sensitivity_tests.py).

## Before vs. After Comparison

| Scenario | n | MAE (min) | RMSE (min) | Bias (min) | MAPE (%) |
|---|---:|---:|---:|---:|---:|
| Baseline (`is_valid_for_eta = True`) | 90 | 2.88 | 3.77 | +0.77 | 11.05% |
| Test 1: `RS-20261216` estimate `41.8 -> 15.0` min (arrival fixed) | 90 | 3.17 | 5.34 | +1.07 | 11.61% |
| Test 2: `RS-20261291` estimate `19.7 -> 1182.0` (seconds) | 90 | 15.76 | 122.44 | -12.14 | 72.41% |
| Test 3: Add 1 exact duplicate of `RS-20261216` (no dedup) | 91 | 2.96 | 3.91 | +0.88 | 11.15% |
| Test 4: Re-include `RS-20261201` (-12.5) & `RS-20261203` (245.0) | 92 | 5.27 | 21.52 | +2.69 | 9.58% |

## Predictions vs. Findings

1. **Test 1 (One estimate lowered `41.8 -> 15.0` min, arrival fixed at `52.4` min)**:
   - *Prediction*: Error on `RS-20261216` jumps from `+10.6` to `+37.4` min, nudging MAE and Bias up by `~0.30` min and spiking RMSE.
   - *Actual*: MAE `2.88 -> 3.17`, Bias `+0.77 -> +1.07`, RMSE `3.77 -> 5.34`. Conclusion (underestimation) holds, though one bad quote noticeably inflates RMSE.
2. **Test 2 (Unit mismatch: `RS-20261291` `19.7` min converted to `1182.0` seconds)**:
   - *Prediction*: A single un-normalized seconds value will catastrophically swing Bias negative and explode RMSE.
   - *Actual*: Bias flips from `+0.77` to `-12.14` min and RMSE jumps to `122.44` min—completely reversing the conclusion from underestimation to massive overestimation. Unit validation is mandatory.
3. **Test 3 (Exact duplicate row added)**:
   - *Prediction*: With deduplication, zero difference; without deduplication, 1 extra copy of `RS-20261216` (`+10.6` error) shifts metrics by `~0.10` min.
   - *Actual*: Without deduplication (`n=91`), MAE shifts slightly (`2.88 -> 2.96`), Bias `+0.77 -> +0.88`. With `clean_data.py` deduplication, there is zero effect.
4. **Test 4 (Re-including extreme anomalies `RS-20261201` `-12.5` & `RS-20261203` `245.0`)**:
   - *Prediction*: Extreme values will dominate squared error (RMSE) and distort mean bias.
   - *Actual*: MAE jumps `2.88 -> 5.27`, RMSE explodes `3.77 -> 21.52`, and Bias triples `+0.77 -> +2.69`.

## Would I Change My Advice?
No—the core advice (Asha slightly underestimates by `~0.77` min on average, especially in `fog` and `Bengaluru`) is **robust to single-row noise and duplicates**, **provided** the pipeline enforces unit checks (minutes vs. seconds) and outlier/status flags (`is_valid_for_eta = True`).
