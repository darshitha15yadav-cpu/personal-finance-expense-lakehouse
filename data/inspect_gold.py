
from pathlib import Path
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
GOLD_DIR = PROJECT_DIR / "data" / "gold"

print("\n" + "=" * 65)
print("GOLD DATASET INSPECTION")
print("=" * 65)

for folder in GOLD_DIR.iterdir():

    if not folder.is_dir() or folder.name in ["reports"]:
        continue

    files = list(folder.glob("*.parquet"))

    if not files:
        continue

    latest_file = max(files, key=lambda f: f.stat().st_mtime)
    df = pd.read_parquet(latest_file)

    print("\n" + "=" * 65)
    print("DATASET:", folder.name)
    print("=" * 65)

    print("Total records:", len(df))
    print("\nColumns:")
    print(df.columns.tolist())

    print("\nData types:")
    print(df.dtypes)

    print("\nFirst 5 records:")
    print(df.head().to_string(index=False))

    print("\nMissing values:")
    print(df.isna().sum().to_string())

print("\n" + "=" * 65)
print("GOLD INSPECTION COMPLETED")
print("=" * 65)
