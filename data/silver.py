
"""
SILVER LAYER - Personal Finance Lakehouse
Medallion Architecture: Bronze -> Silver

Libraries: Pandas, NumPy, PyArrow
"""

from pathlib import Path
from datetime import datetime, timezone
import json

import pandas as pd
import numpy as np


# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parents[1]
BRONZE_DIR = PROJECT_DIR / "data" / "bronze"
SILVER_DIR = PROJECT_DIR / "data" / "silver"

RUN_ID = datetime.now(timezone.utc).strftime(
    "SILVER_%Y%m%d_%H%M%S"
)

TIMESTAMP = datetime.now(timezone.utc).isoformat()

quarantine_records = {}


# ==================================================
# 2. COMMON FUNCTIONS
# ==================================================

def load_bronze(name):

    folder = BRONZE_DIR / name
    files = list(folder.glob("*.parquet"))

    if not files:
        raise FileNotFoundError(f"No Bronze file: {name}")

    latest = max(files, key=lambda x: x.stat().st_mtime)

    print(f"Loading Bronze: {name}")

    return pd.read_parquet(latest)


def clean_text(series):

    return (
        series.astype("string")
        .str.strip()
        .replace("", pd.NA)
    )


def clean_amount(series):

    values = (
        series.astype("string")
        .str.strip()
        .str.replace(",", "", regex=False)
    )

    return pd.to_numeric(values, errors="coerce")


def separate_invalid(df, mask, dataset, reason):

    mask = mask.fillna(True)

    valid = df.loc[~mask].copy()
    rejected = df.loc[mask].copy()

    if not rejected.empty:

        rejected["_rejection_reason"] = reason

        quarantine_records.setdefault(dataset, []).append(
            rejected
        )

    return valid


def save_silver(df, name):

    folder = SILVER_DIR / name
    folder.mkdir(parents=True, exist_ok=True)

    result = df.copy()

    result["_silver_run_id"] = RUN_ID
    result["_silver_processed_at"] = TIMESTAMP

    output = folder / f"{name}_{RUN_ID}.parquet"

    result.to_parquet(output, index=False)

    print(f"[SILVER SUCCESS] {name}: {len(result):,} records")
    print(f"Saved: {output}")


def save_quarantine():

    folder = SILVER_DIR / "quarantine"
    folder.mkdir(parents=True, exist_ok=True)

    total = 0

    for name, frames in quarantine_records.items():

        result = pd.concat(frames, ignore_index=True)

        output = folder / f"{name}_quarantine_{RUN_ID}.parquet"

        result.to_parquet(output, index=False)

        total += len(result)

        print(f"[QUARANTINE] {name}: {len(result):,}")

    print(f"Total quarantined: {total:,}")


def duplicate_check(df, column, dataset):

    mask = df[column].duplicated(keep="first")

    return separate_invalid(
        df, mask, dataset,
        f"Duplicate {column}"
    )


# ==================================================
# 3. ACCOUNTS
# ==================================================

def process_accounts():

    df = load_bronze("accounts")

    print("\nCLEANING ACCOUNTS")

    for col in ["account_id", "customer_name", "city"]:
        df[col] = clean_text(df[col])

    df["city"] = df["city"].str.title()

    df["monthly_income"] = clean_amount(df["monthly_income"])

    df["opened_date"] = pd.to_datetime(
        df["opened_date"],
        errors="coerce"
    )

    invalid = (
        df["account_id"].isna()
        | df["customer_name"].isna()
        | df["city"].isna()
        | df["opened_date"].isna()
    )

    df = separate_invalid(
        df, invalid, "accounts",
        "Missing required account field"
    )

    df = duplicate_check(df, "account_id", "accounts")

    invalid_income = (
        df["monthly_income"].notna()
        & (
            ~np.isfinite(df["monthly_income"])
            | (df["monthly_income"] < 0)
        )
    )

    df = separate_invalid(
        df, invalid_income, "accounts",
        "Invalid monthly income"
    )

    df["income_missing_flag"] = df["monthly_income"].isna()

    save_silver(df, "accounts")

    return df


# ==================================================
# 4. MERCHANTS
# ==================================================

def process_merchants():

    df = load_bronze("merchants")

    print("\nCLEANING MERCHANTS")

    for col in ["merchant_id", "merchant_name", "category", "city"]:
        df[col] = clean_text(df[col])

    df["category"] = df["category"].str.lower()
    df["city"] = df["city"].str.title()

    invalid = (
        df["merchant_id"].isna()
        | df["merchant_name"].isna()
        | df["category"].isna()
        | df["city"].isna()
    )

    df = separate_invalid(
        df, invalid, "merchants",
        "Missing required merchant field"
    )

    df = duplicate_check(df, "merchant_id", "merchants")

    save_silver(df, "merchants")

    return df


# ==================================================
# 5. BUDGETS
# ==================================================

def process_budgets(accounts):

    df = load_bronze("budgets")

    print("\nCLEANING BUDGETS")

    df["account_id"] = clean_text(df["account_id"])
    df["category"] = clean_text(df["category"]).str.lower()

    df["monthly_budget"] = clean_amount(df["monthly_budget"])

    invalid = (
        df["account_id"].isna()
        | df["category"].isna()
        | df["monthly_budget"].isna()
        | ~np.isfinite(df["monthly_budget"])
        | (df["monthly_budget"] < 0)
    )

    df = separate_invalid(
        df, invalid, "budgets",
        "Missing or invalid budget"
    )

    invalid_account = ~df["account_id"].isin(accounts["account_id"])

    df = separate_invalid(
        df, invalid_account, "budgets",
        "Unknown account_id"
    )

    duplicate = df.duplicated(
        subset=["account_id", "category"],
        keep="first"
    )

    df = separate_invalid(
        df, duplicate, "budgets",
        "Duplicate account and category"
    )

    save_silver(df, "budgets")

    return df


# ==================================================
# 6. CARD TRANSACTIONS
# ==================================================

def process_card_transactions(accounts, merchants):

    df = load_bronze("card_transactions")

    print("\nCLEANING CARD TRANSACTIONS")

    text_columns = [
        "txn_id", "account_id", "merchant_id",
        "currency", "channel", "status"
    ]

    for col in text_columns:
        df[col] = clean_text(df[col])

    # Clean amount, including thousands separators.
    df["amount"] = clean_amount(df["amount"])

    # Parse timestamps.
    df["txn_ts"] = pd.to_datetime(
        df["txn_ts"],
        errors="coerce",
        utc=True,
        format="mixed"
    )

    # Normalize currency.
    df["currency"] = df["currency"].str.upper()

    df["currency"] = df["currency"].replace({
        "RS": "INR",
        "₹": "INR"
    })

    # Normalize channels.
    df["channel"] = df["channel"].str.upper()

    df["channel"] = df["channel"].replace({
        "E-COM": "ECOM",
        "E_COM": "ECOM",
        "POS": "POS"
    })

    # Normalize statuses.
    df["status"] = df["status"].str.upper()

    df["status"] = df["status"].replace({
        "APPROVED": "APPROVED",
        "SUCCESSFUL": "SUCCESS"
    })

    # Required fields.
    invalid = (
        df["txn_id"].isna()
        | df["account_id"].isna()
        | df["merchant_id"].isna()
        | df["txn_ts"].isna()
        | df["amount"].isna()
        | df["currency"].isna()
        | df["channel"].isna()
        | df["status"].isna()
    )

    df = separate_invalid(
        df, invalid, "card_transactions",
        "Missing required field or invalid timestamp/amount"
    )

    # Amount validation.
    invalid_amount = (
        ~np.isfinite(df["amount"])
        | (df["amount"] < 0)
    )

    df = separate_invalid(
        df, invalid_amount, "card_transactions",
        "Negative or non-finite amount"
    )

    # Currency validation.
    # USD is quarantined until an approved FX rate is available.
    invalid_currency = df["currency"] != "INR"

    df = separate_invalid(
        df, invalid_currency, "card_transactions",
        "Unsupported currency; FX conversion unavailable"
    )

    valid_statuses = [
        "SUCCESS", "APPROVED",
        "DECLINED", "FAILED", "PENDING"
    ]

    invalid_status = ~df["status"].isin(valid_statuses)

    df = separate_invalid(
        df, invalid_status, "card_transactions",
        "Unknown card transaction status"
    )

    invalid_account = ~df["account_id"].isin(accounts["account_id"])

    df = separate_invalid(
        df, invalid_account, "card_transactions",
        "Unknown account_id"
    )

    invalid_merchant = ~df["merchant_id"].isin(merchants["merchant_id"])

    df = separate_invalid(
        df, invalid_merchant, "card_transactions",
        "Unknown merchant_id"
    )

    df = duplicate_check(df, "txn_id", "card_transactions")

    save_silver(df, "card_transactions")

    return df


# ==================================================
# 7. UPI TRANSACTIONS
# ==================================================

def process_upi_transactions(accounts, merchants):

    df = load_bronze("upi_transactions")

    print("\nFLATTENING AND CLEANING UPI TRANSACTIONS")

    records = []
    invalid_json = []

    for raw in df["raw_record"]:

        try:
            records.append(json.loads(raw))
            invalid_json.append(False)

        except (json.JSONDecodeError, TypeError):
            records.append({})
            invalid_json.append(True)

    parsed = pd.json_normalize(records, sep="_")

    metadata = df[
        [
            "_source_line_number",
            "_source_file",
            "_ingested_at",
            "_batch_id"
        ]
    ].reset_index(drop=True)

    df = pd.concat(
        [parsed, metadata],
        axis=1
    )

    df["_invalid_json"] = invalid_json

    df = df.rename(columns={
        "payer_account_id": "account_id",
        "payer_vpa": "payer_vpa",
        "payee_merchant_id": "merchant_id"
    })

    required_columns = [
        "txn_id", "account_id", "merchant_id",
        "payer_vpa", "status", "amount", "txn_epoch"
    ]

    for col in required_columns:
        if col not in df.columns:
            df[col] = pd.NA

    for col in ["txn_id", "account_id", "merchant_id",
                "payer_vpa", "status"]:

        df[col] = clean_text(df[col])

    df["amount"] = clean_amount(df["amount"])

    df["txn_epoch"] = pd.to_numeric(
        df["txn_epoch"],
        errors="coerce"
    )

    # Invalid JSON.
    df = separate_invalid(
        df,
        df["_invalid_json"],
        "upi_transactions",
        "Invalid JSON record"
    )

    # Timestamp validation.
    invalid_epoch = (
        df["txn_epoch"].isna()
        | (df["txn_epoch"] <= 0)
    )

    df = separate_invalid(
        df, invalid_epoch, "upi_transactions",
        "Invalid or zero UPI epoch timestamp"
    )

    df["txn_ts"] = pd.to_datetime(
        df["txn_epoch"],
        unit="s",
        errors="coerce",
        utc=True
    )

    # Required fields.
    invalid = (
        df["txn_id"].isna()
        | df["account_id"].isna()
        | df["merchant_id"].isna()
        | df["amount"].isna()
        | df["txn_ts"].isna()
        | df["status"].isna()
    )

    df = separate_invalid(
        df, invalid, "upi_transactions",
        "Missing required field or invalid timestamp/amount"
    )

    # Amount validation.
    invalid_amount = (
        ~np.isfinite(df["amount"])
        | (df["amount"] < 0)
    )

    df = separate_invalid(
        df, invalid_amount, "upi_transactions",
        "Negative or non-finite amount"
    )

    # Normalize status.
    df["status"] = df["status"].str.upper()

    valid_statuses = ["SUCCESS", "FAILED", "PENDING"]

    invalid_status = ~df["status"].isin(valid_statuses)

    df = separate_invalid(
        df, invalid_status, "upi_transactions",
        "Unknown UPI transaction status"
    )

    # Validate account references.
    invalid_account = ~df["account_id"].isin(accounts["account_id"])

    df = separate_invalid(
        df, invalid_account, "upi_transactions",
        "Unknown account_id"
    )

    # Validate merchant references.
    invalid_merchant = ~df["merchant_id"].isin(merchants["merchant_id"])

    df = separate_invalid(
        df, invalid_merchant, "upi_transactions",
        "Unknown merchant_id"
    )

    df = duplicate_check(df, "txn_id", "upi_transactions")

    # Explicit project assumption:
    # UPI sample amounts are treated as INR.
    df["currency"] = "INR"
    df["channel"] = "UPI"

    save_silver(df, "upi_transactions")

    return df


# ==================================================
# 8. MAIN PIPELINE
# ==================================================

def run_silver():

    print("\n" + "=" * 65)
    print("STARTING SILVER LAYER")
    print("=" * 65)

    SILVER_DIR.mkdir(parents=True, exist_ok=True)

    accounts = process_accounts()

    merchants = process_merchants()

    budgets = process_budgets(accounts)

    cards = process_card_transactions(
        accounts, merchants
    )

    upi = process_upi_transactions(
        accounts, merchants
    )

    save_quarantine()

    # Processing report.
    summary = pd.DataFrame({
        "dataset": [
            "accounts",
            "merchants",
            "budgets",
            "card_transactions",
            "upi_transactions"
        ],
        "valid_records": [
            len(accounts),
            len(merchants),
            len(budgets),
            len(cards),
            len(upi)
        ]
    })

    report_dir = SILVER_DIR / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)

    report = report_dir / f"silver_summary_{RUN_ID}.csv"

    summary.to_csv(report, index=False)

    print("\nSILVER PROCESSING SUMMARY")
    print(summary.to_string(index=False))

    print("\nReport:", report)

    print("\n" + "=" * 65)
    print("SILVER LAYER COMPLETED SUCCESSFULLY")
    print("=" * 65)


if __name__ == "__main__":
    run_silver()
