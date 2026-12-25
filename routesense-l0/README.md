# Route Sense (L0: Foundation and Dataset Preparation)

Synthetic local delivery dataset and ETA accuracy analysis covering two urban delivery zones:
- **Area A**: Bengaluru (Indiranagar & Koramangala)
- **Area B**: Mumbai (Bandra & Andheri)

## Project Structure

```text
routesense-l0/
├── data/
│   ├── raw/
│   │   ├── deliveries_raw.csv        # Immutable raw synthetic dataset (120 rows)
│   │   └── DATA_DICTIONARY.md        # Schema, pickup ETA formula & assumptions
│   └── cleaned/
│       ├── deliveries_cleaned.csv    # Cleaned dataset (117 unique rows, 90 valid for ETA)
│       └── eta_events.csv            # Event log linking multiple ETA messages to one trip_id
├── scripts/
│   ├── generate_data.py              # Generates raw synthetic data + deliberate anomalies
│   ├── clean_data.py                 # Audits, cleans, and flags raw data
│   ├── analyze_eta.py                # Computes MAE/RMSE/Bias/MAPE & tests hypothesis
│   ├── generate_charts.py            # Generates 4 matplotlib PNG charts
│   └── sensitivity_tests.py          # Runs Task 6 perturbation & robustness checks
├── docs/
│   ├── figures/                      # Saved PNG charts
│   ├── cleaning_log.md               # Row-level cleaning audit & counts
│   ├── record_investigation.md       # Task 3 anomaly & scenario investigation
│   ├── metrics_summary.md            # Overall, segmented, and hypothesis metrics
│   ├── sensitivity_tests.md          # Task 6 before/after perturbation results
│   ├── trip_walkthrough.md           # End-to-end trace of trip RS-20261216
│   ├── TECHNICAL_REPORT.md           # Full submission-ready technical report
│   ├── ASHAS_DECISION_GUIDE.md       # Task 7 advice, video script & reproduction guide
│   └── INTERVIEW_CHEATSHEET.md       # 2-minute camera-facing talking points
├── notebooks/                        # Optional exploratory notebooks
└── README.md
```

## Reproduce the Pipeline

Run the scripts in order from the project root (`python -m pip install matplotlib` if not already installed):

```bash
python scripts/clean_data.py
python scripts/analyze_eta.py
python scripts/generate_charts.py
python scripts/sensitivity_tests.py
```

*(Note: `data/raw/deliveries_raw.csv` is kept untouched; only re-run `scripts/generate_data.py` if you intentionally want to regenerate the raw dataset.)*

## Headline Results

- **Cleaning**: `120` raw rows → `3` exact duplicates removed (`117` unique rows) → `90` valid completed trips eligible for ETA accuracy scoring (`22` unfinished/cancelled + `5` flagged outliers/missing excluded).
- **Overall ETA Accuracy (`n = 90`)**: `MAE = 2.88 min`, `RMSE = 3.77 min`, `Bias = +0.77 min` (underestimated), `MAPE = 11.05%`.
- **Key Segment Insight**: `fog` (`MAE = 3.57 min`, `Bias = +1.10 min`) and `Bengaluru (Indiranagar & Koramangala)` (`MAE = 3.17 min`, `Bias = +0.86 min`) show the largest prediction errors.
- **Hypothesis Test**: Raising `fog` (`1.20 → 1.25`) + `+1.5 min` peak-scooter buffer cut overall bias (`+0.77 → +0.18 min`) but slightly raised MAE (`2.88 → 3.02 min`) due to over-correcting peak scooters, pointing toward a gentler calibration.
