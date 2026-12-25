# Data Cleaning Log

Source: `data/raw/deliveries_raw.csv` (left untouched)
Output: `data/cleaned/deliveries_cleaned.csv`

## Before-Cleaning Audit
- **Total raw rows**: 120
- **Exact duplicate rows**: 3
- **Missing values**:
  - `weather_condition`: 1
  - `actual_delivery_min`: 22
  - `notes`: 15
- **Formatting/casing issues**: 7 (RS-20261208 (area='  bengaluru (indiranagar & koramangala) '), RS-20261208 (method='Scooter'), RS-20261208 (status='Completed'), RS-20261210 (area='MUMBAI (BANDRA & ANDHERI)'), RS-20261210 (method='BICYCLE '), RS-20261210 (date='12/07/2026'), RS-20261211 (time='5:25 PM'))
- **Negative/implausible values**: 2 (RS-20261201 (actual_delivery_min=-12.5), RS-20261202 (distance_km=-2.3))
- **Extreme outliers**: 2 (RS-20261203 (actual_delivery_min=245.0), RS-20261204 (distance_km=84.5))
- **Logical/status issues**: 2 (RS-20261206 (status=completed, missing actual_delivery_min), RS-20261209 (status=cancelled, actual_delivery_min=18.4))

## Cleaning Rules & Row Counts

| Cleaning Action | Rows Affected | Rationale |
|---|---:|---|
| Drop exact duplicate rows | 3 | Remove repeated log entries while keeping first occurrence |
| Standardize `area` whitespace/casing | 2 | Map to canonical area labels |
| Standardize `delivery_method` casing/whitespace | 2 | Normalize to `bicycle` / `scooter` |
| Standardize `delivery_status` casing | 1 | Normalize to `completed` / `unfinished` / `cancelled` |
| Fill blank `weather_condition` as `unknown` | 1 | Avoid fabricating missing pickup weather |
| Standardize `pickup_date` to `YYYY-MM-DD` | 1 | Convert `MM/DD/YYYY` to ISO date format |
| Standardize `pickup_time` to `HH:MM` (24h) | 1 | Convert 12-hour `AM/PM` to 24-hour format |
| Clear `actual_delivery_min` on non-completed trips | 1 | Cancelled/unfinished orders have no valid completion time |
| Flag negative `actual_delivery_min` (`<= 0`) | 1 | Sensor/clock sync error; excluded from ETA scoring |
| Flag negative `distance_km` (`<= 0`) | 1 | Implausible distance; excluded from ETA scoring |
| Flag extreme `actual_delivery_min` (`> 120.0`) | 1 | App left running after drop; excluded from ETA scoring |
| Flag extreme `distance_km` (`> 25.0`) | 1 | Implausible local bicycle distance; excluded from ETA scoring |
| Flag `completed` trips missing `actual_delivery_min` | 1 | Cannot compute error without actual duration |

## Post-Cleaning Summary & Full Reconciliation (120 Original Entries)

Every original row in `data/raw/deliveries_raw.csv` (`120` rows) is accounted for:

| Category | Count | `is_valid_for_eta` | How Handled |
|---|---:|---|---|
| Exact duplicates dropped | 3 | — | Removed (`RS-20261212`, `RS-20261213`, `RS-20261214` duplicates) |
| Valid `completed` trips (checkable) | 90 | `True` | Included in ETA accuracy scoring (`quality_flag = ok`) |
| `unfinished` (still on the road / pending) | 11 | `False` | Retained with blank `actual_delivery_min`; excluded from ETA scoring |
| `cancelled` | 11 | `False` | Retained with blank `actual_delivery_min` (`RS-20261209` cleared) |
| Unresolved / flagged `completed` anomalies | 5 | `False` | Retained in `deliveries_cleaned.csv` with `quality_flag` for investigation |
| **Total Original Entries** | **120** | | **100% accounted for (`117` retained in `deliveries_cleaned.csv`)** |

## Difficult Case Decision: `RS-20261203` (`actual_delivery_min = 245.0`)
- **Context**: `RS-20261203` has `actual_delivery_min = 245.0` min with note `"App left running after drop"`.
- **Chosen Approach (Set aside via flag: `is_valid_for_eta = False`)**: Keep the row in `deliveries_cleaned.csv` with `quality_flag = extreme_actual_outlier`, but exclude it from MAE/RMSE/Bias calculations.
- **Alternative Considered (Winsorize/cap at `120.0` min or delete)**: Deleting hides a real rider-app UX bug from operations, while capping at `120.0` min fabricates an unverified completion time. Flagging preserves auditability without corrupting ETA metrics.

## What Still Cannot Be Verified
Without external GPS, OTP/POD, or weather station logs, we cannot verify:
- True dropoff time for `RS-20261203` (`245.0` min) or `RS-20261201` (`-12.5` min)
- True route distance for `RS-20261202` (`-2.30` km) or `RS-20261204` (`84.50` km on a bicycle)
- Missing completion time for `RS-20261206` or missing pickup weather for `RS-20261207` (`unknown`)
- Final arrival times for the `11` `unfinished` parcels still on the road / pending at cutoff
