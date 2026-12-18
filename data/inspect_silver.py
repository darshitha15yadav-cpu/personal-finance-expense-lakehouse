
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
QUARANTINE_DIR = BASE_DIR / "silver" / "quarantine"

for file in QUARANTINE_DIR.glob("*.parquet"):

    print("\n" + "=" * 65)
    print("DATASET:", file.name)
    print("=" * 65)

    df = pd.read_parquet(file)

    print("Total rejected:", len(df))

    if "_rejection_reason" in df.columns:

        print("\nREJECTION REASONS:")
        print(df["_rejection_reason"].value_counts())

    # Inspect actual transaction statuses
    if "status" in df.columns:

        print("\nACTUAL STATUS VALUES:")
        print(df["status"].value_counts(dropna=False))

    # Inspect currencies
    if "currency" in df.columns:

        print("\nACTUAL CURRENCY VALUES:")
        print(df["currency"].value_counts(dropna=False))

    # Inspect channels
    if "channel" in df.columns:

        print("\nACTUAL CHANNEL VALUES:")
        print(df["channel"].value_counts(dropna=False))

    # Inspect rejected amounts
    if "amount" in df.columns:

        print("\nAMOUNT SAMPLE:")
        print(df["amount"].head(10).to_list())

    # Inspect timestamps
    if "txn_ts" in df.columns:

        print("\nTIMESTAMP SAMPLE:")
        print(df["txn_ts"].head(10).to_list())

print("\nINSPECTION COMPLETED")
