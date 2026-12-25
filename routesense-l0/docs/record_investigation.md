# Task 3: Records Worth Investigating

## 1. Scenario Questions

### A. Parcel collected at `11:50 pm` and delivered at `12:10 am` ("arrived before it left")
- **What to check first**:
  1. **Midnight date rollover**: Did the delivery timestamp keep the same `pickup_date` (`23:50` → `00:10` on the *same* date) instead of advancing to the next calendar day (`+1 day`), turning a `+20 min` trip into `-1,420 min`?
  2. **12h vs. 24h / AM-PM parsing**: Was `12:10 am` parsed as `12:10` (noon) or `00:10`, or were pickup and dropoff timestamps swapped?
  3. **Timezone / clock sync**: Were pickup and dropoff logged in different timezones or on an unsynced device clock?
- **Evidence that settles it**: Raw server/app UTC timestamps (with full date + timezone), rider GPS track showing movement from `23:50` to `00:10`, and customer/OTP handoff log.

### B. Two entries that look almost identical — are they the same event?
- **How to decide**:
  1. **Primary key & identifiers**: Compare `trip_id`, order ID, and customer/recipient ID. Identical `trip_id` + identical fields = duplicate log ingestion.
  2. **Timestamps & sequence**: Check if two rows occurred seconds apart (retry/double-tap) vs. distinct pickup times (e.g., two separate orders or a re-dispatch).
  3. **Operational logs**: Check rider GPS breadcrumbs, payment/POD (proof-of-delivery) photo/OTP, and dispatch webhook logs.
- **Evidence that settles it**: Dispatch/webhook event IDs, proof-of-delivery signature/OTP timestamp, and rider GPS trajectory.

---

## 2. Specific Records Investigated in Our Dataset

From [deliveries_raw.csv](../data/raw/deliveries_raw.csv) and [cleaning_log.md](cleaning_log.md):

| `trip_id` | Observed Anomaly | Impact on Report if Unchecked | Evidence Needed to Settle Doubt |
|---|---|---|---|
| `RS-20261201` | `actual_delivery_min = -12.5` (`Sensor clock sync error?`) | Pulls mean bias negative and inflates MAE/RMSE | Raw UTC pickup/dropoff timestamps & device clock offset log |
| `RS-20261202` | `distance_km = -2.30` | Breaks distance-based segmentation and speed checks | Route polyline / GPS odometer log from dispatch |
| `RS-20261203` | `actual_delivery_min = 245.0` (`App left running after drop`) | Heavily skews RMSE (squared error) and overall mean duration | Rider GPS stop-time at dropoff & customer OTP/POD timestamp |
| `RS-20261204` | `distance_km = 84.50` on a `bicycle` | Distorts bicycle distance distribution and speed plausibility | Geocoded pickup/dropoff coordinates & route polyline |
| `RS-20261206` | `completed` status with blank `actual_delivery_min` | Causes silent NaN/drop errors or biased completion counts | Rider app completion event or customer confirmation timestamp |
| `RS-20261209` | `cancelled` status with `actual_delivery_min = 18.4` | Mixes cancelled trips into completed ETA accuracy scoring | Cancellation reason code & dispatch audit log |
| `RS-20261212`, `RS-20261213`, `RS-20261214` | Exact duplicate rows in raw CSV | Double-counts 3 completed trips, biasing volume and accuracy | Ingestion/ETL batch logs and unique `trip_id` constraint |
