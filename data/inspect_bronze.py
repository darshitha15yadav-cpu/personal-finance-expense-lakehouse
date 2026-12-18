
import pandas as pd
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
BRONZE_DIR = PROJECT_DIR / "data" / "bronze"

datasets = [
    "accounts",
    "budgets",
    "card_transactions",
    "merchants",
    "upi_transactions"
]

print("=" * 70)
print("BRONZE DATASET SCHEMA INSPECTION")
print("=" * 70)

for dataset in datasets:

    folder = BRONZE_DIR / dataset

    files = list(folder.glob("*.parquet"))

    if not files:
        print(f"\nNo Parquet file found for {dataset}")
        continue

    # Use the latest Bronze batch
    file_path = max(files, key=lambda p: p.stat().st_mtime)

    df = pd.read_parquet(file_path)

    print("\n" + "=" * 70)
    print("DATASET:", dataset.upper())
    print("=" * 70)

    print("\nTotal rows:", len(df))
    print("\nColumns:")
    print(df.columns.tolist())

    print("\nData types:")
    print(df.dtypes)

    print("\nFirst 3 records:")
    print(df.head(3).to_string(index=False))

    print("\nMissing values:")
    print(df.isna().sum().to_string())

    # Inspect the nested JSON structure stored in UPI raw_record
    if dataset == "upi_transactions" and "raw_record" in df.columns:
        print("\nUPI JSON STRUCTURE:")

        for raw_record in df["raw_record"].head(2):
            try:
                record = json.loads(raw_record)
                print(json.dumps(record, indent=2))
            except (json.JSONDecodeError, TypeError):
                print("Invalid JSON record:", raw_record)

print("\n" + "=" * 70)
print("SCHEMA INSPECTION COMPLETED")
print("=" * 70)
