# Route Sense (L0: Foundation and Dataset Preparation)

Synthetic local delivery dataset and analysis project covering two urban delivery zones:
- **Area A**: Bengaluru (Indiranagar & Koramangala)
- **Area B**: Mumbai (Bandra & Andheri)

## Project Structure

```text
routesense-l0/
├── data/
│   ├── raw/            # Never modified after generation
│   └── cleaned/        # Output of cleaning scripts
├── scripts/            # Data generation, cleaning, and analysis scripts
├── notebooks/          # Exploratory notebooks
├── docs/               # Technical doc notes & screenshots
└── README.md
```

## Quick Start

1. Generate the raw synthetic dataset:
   ```bash
   python scripts/generate_data.py
   ```
2. Inspect [data/raw/DATA_DICTIONARY.md](data/raw/DATA_DICTIONARY.md) for column definitions, the pickup ETA formula, and modeling assumptions.
