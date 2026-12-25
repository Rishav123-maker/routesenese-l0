# Parcel Journey Walkthrough: `RS-20261216`

This walkthrough traces one completed delivery from [deliveries_cleaned.csv](../data/cleaned/deliveries_cleaned.csv) end-to-end, verifying that `estimated_eta_min` uses **only information available at pickup** (no future leakage).

---

## 1. Known Inputs at Pickup

| Field | Value | Source / Timing |
|---|---|---|
| `trip_id` | `RS-20261216` | Assigned at dispatch |
| `area` | `Bengaluru (Indiranagar & Koramangala)` | Pickup/drop zone |
| `delivery_method` | `scooter` | Assigned rider vehicle |
| `pickup_date` | `2026-12-08` | Pickup timestamp |
| `pickup_time` | `08:07` | Pickup timestamp (off-peak) |
| `distance_km` | `11.26` | Route distance at pickup |
| `weather_condition` | `fog` | Observed weather at pickup |
| `notes` | `Koramangala 4th Block` | Dispatch note |

---

## 2. Step-by-Step Pickup ETA Calculation

Using the documented formula in [DATA_DICTIONARY.md](../data/raw/DATA_DICTIONARY.md):

$$\text{estimated\_eta\_min} = \text{round}\left(\left(\text{overhead} + \frac{\text{distance\_km}}{\text{speed\_kmh}} \times 60\right) \times M_{\text{weather}} \times M_{\text{area}} \times M_{\text{peak}}, \, 1\right)$$

1. **Base travel time** (`scooter` speed = `24.0 km/h`):
   $$\frac{11.26}{24.0} \times 60 = 28.15\text{ min}$$
2. **Add pickup & handoff overhead** (`scooter` = `5.0 min`):
   $$5.0 + 28.15 = 33.15\text{ min}$$
3. **Apply pickup-time multipliers**:
   - Weather (`fog`): $M_{\text{weather}} = 1.20$
   - Area (`Bengaluru (Indiranagar & Koramangala)`): $M_{\text{area}} = 1.05$
   - Peak hour (`08:07` is outside `12:00–14:00` and `18:00–20:30`): $M_{\text{peak}} = 1.00$
   $$33.15 \times 1.20 \times 1.05 \times 1.00 = 41.769\text{ min} \xrightarrow{\text{round}(1)} \mathbf{41.8\text{ min}}$$

This matches `estimated_eta_min = 41.8` in the dataset.

---

## 3. Actual Outcome & Prediction Error

- **Delivery Status**: `completed`
- **Actual Delivery Time (`actual_delivery_min`)**: `52.4 min`
- **Prediction Error (`actual - estimated`)**:
  $$52.4 - 41.8 = \mathbf{+10.6\text{ min}}$$

The pickup model **underestimated** this delivery by `10.6` minutes (`20.2%` of actual duration).

---

## 4. Why Did This Gap Happen?

1. **Longer-distance scooter exposure in morning fog**: At `11.26 km` (near the top of the `1.5–12.0 km` scooter range), proportional travel-time variance ($\sigma = 0.12 \times 41.8 \approx 5.02\text{ min}$) is large, and `08:07` morning fog slows visibility across arterial junctions toward `Koramangala 4th Block`.
2. **Systematic `fog` & Bengaluru underestimation**: In the segment analysis ([metrics_summary.md](metrics_summary.md)), `fog` has the highest MAE (`3.57 min`) and highest Bias (`+1.10 min`) of any weather condition, and `Bengaluru (Indiranagar & Koramangala)` has higher MAE (`3.17 min`) and Bias (`+0.86 min`) than Mumbai (`2.59 min`, `+0.69 min`).
