"""
BRONZE LAYER - Raw ingestion for P02 Personal Finance Lakehouse.

This script reads the five generated landing datasets, preserves their
source values, adds ingestion metadata, copies the original files, and
writes Bronze Parquet datasets.

Expected location:
    p02_expense_tracker/data/bronze.py

Expected input:
    data/landing/accounts/accounts.parquet
    data/landing/budgets/budgets.xlsx
    data/landing/card_transactions/card_transactions.psv
    data/landing/merchants/merchants.xml
    data/landing/upi_transactions/upi_transactions.jsonl

Run from the p02_expense_tracker project root:
    python .\\data\\bronze.py
"""

from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import xml.etree.ElementTree as ET

import pandas as pd


# bronze.py is inside the data folder, so parents[1] is the project root.
PROJECT_DIR = Path(__file__).resolve().parents[1]
LANDING_DIR = PROJECT_DIR / "data" / "landing"
BRONZE_DIR = PROJECT_DIR / "data" / "bronze"


def create_batch_id():
    """Create one batch ID for this complete ingestion run."""
    return datetime.now(timezone.utc).strftime("BATCH_%Y%m%d_%H%M%S")



def add_bronze_metadata(df, source_file, batch_id, ingested_at):
    result = df.copy()
    result["_source_file"] = source_file
    result["_ingested_at"] = ingested_at
    result["_batch_id"] = batch_id
    return result


def read_accounts():
    return pd.read_parquet(
        LANDING_DIR / "accounts" / "accounts.parquet"
    )


def read_budgets():
    return pd.read_excel(
        LANDING_DIR / "budgets" / "budgets.xlsx",
        dtype=object
    )


def read_card_transactions():
    return pd.read_csv(
        LANDING_DIR / "card_transactions" / "card_transactions.psv",
        sep="|",
        dtype=str,
        keep_default_na=False
    )


def read_merchants():
    path = LANDING_DIR / "merchants" / "merchants.xml"
    root = ET.parse(path).getroot()

    rows = []
    for record in root.findall("record"):
        row = {}
        for child in record:
            row[child.tag] = child.text if child.text else ""
        rows.append(row)

    return pd.DataFrame(rows)



def read_upi_transactions():
    path = LANDING_DIR / "upi_transactions" / "upi_transactions.jsonl"

    rows = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if line.strip():
                rows.append({
                    "raw_record": line.rstrip("\r\n"),
                    "_source_line_number": line_number
                })

    return pd.DataFrame(rows)



def save_bronze_dataset(df, dataset_name, source_file, batch_id, ingested_at):
    output_dir = BRONZE_DIR / dataset_name
    output_dir.mkdir(parents=True, exist_ok=True)

    bronze_df = add_bronze_metadata(
        df, source_file, batch_id, ingested_at
    )

    output_path = output_dir / f"{dataset_name}_{batch_id}.parquet"
    bronze_df.to_parquet(output_path, index=False)

    print(f"[SUCCESS] {dataset_name}: {len(bronze_df):,} rows")
    print(f"Saved: {output_path}")

    return len(bronze_df)


def run_bronze():

    input_files = [
        LANDING_DIR / "accounts" / "accounts.parquet",
        LANDING_DIR / "budgets" / "budgets.xlsx",
        LANDING_DIR / "card_transactions" / "card_transactions.psv",
        LANDING_DIR / "merchants" / "merchants.xml",
        LANDING_DIR / "upi_transactions" / "upi_transactions.jsonl"
    ]

    missing = [str(p) for p in input_files if not p.is_file()]

    if missing:
        raise FileNotFoundError(
            "Missing files:\n" + "\n".join(missing)
        )

    BRONZE_DIR.mkdir(parents=True, exist_ok=True)

    batch_id = create_batch_id()
    ingested_at = datetime.now(timezone.utc).isoformat()

    source_copy_dir = BRONZE_DIR / "source_files" / batch_id
    source_copy_dir.mkdir(parents=True, exist_ok=True)

    for source_path in input_files:
        shutil.copy2(
            source_path,
            source_copy_dir / source_path.name
        )

    datasets = [
        ("accounts", "accounts.parquet", read_accounts),
        ("budgets", "budgets.xlsx", read_budgets),
        ("card_transactions", "card_transactions.psv", read_card_transactions),
        ("merchants", "merchants.xml", read_merchants),
        ("upi_transactions", "upi_transactions.jsonl", read_upi_transactions)
    ]

    print("=" * 60)
    print("STARTING BRONZE INGESTION")
    print(f"Batch ID: {batch_id}")
    print("=" * 60)

    total_rows = 0

    for name, source_file, reader in datasets:
        print(f"\nReading {source_file}...")

        df = reader()

        total_rows += save_bronze_dataset(
            df, name, source_file, batch_id, ingested_at
        )

    print("\n" + "=" * 60)
    print("BRONZE INGESTION COMPLETED SUCCESSFULLY")
    print(f"Total rows: {total_rows:,}")
    print("=" * 60)


if __name__ == "__main__":
    run_bronze()
