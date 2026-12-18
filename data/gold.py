
"""
GOLD LAYER - Personal Finance Lakehouse
Medallion Architecture: Bronze -> Silver -> Gold

Run from project root:
    python .\data\gold.py

Libraries:
    Pandas, NumPy, PyArrow
"""

from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import numpy as np


# --------------------------------------------------
# 1. PATH CONFIGURATION
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parents[1]

SILVER_DIR = PROJECT_DIR / "data" / "silver"
GOLD_DIR = PROJECT_DIR / "data" / "gold"

RUN_ID = datetime.now(timezone.utc).strftime(
    "GOLD_%Y%m%d_%H%M%S"
)

GOLD_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. LOAD LATEST SILVER DATA
# --------------------------------------------------

def load_silver(dataset):

    folder = SILVER_DIR / dataset
    files = list(folder.glob("*.parquet"))

    if not files:
        raise FileNotFoundError(
            f"No Silver Parquet file found for {dataset}"
        )

    latest_file = max(
        files,
        key=lambda file: file.stat().st_mtime
    )

    print(f"Loading Silver: {dataset}")

    return pd.read_parquet(latest_file)


# --------------------------------------------------
# 3. SAVE GOLD DATASETS
# --------------------------------------------------

def save_gold(df, dataset):

    folder = GOLD_DIR / dataset
    folder.mkdir(parents=True, exist_ok=True)

    df = df.copy()

    df["_gold_run_id"] = RUN_ID
    df["_gold_created_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    output = folder / f"{dataset}_{RUN_ID}.parquet"

    df.to_parquet(output, index=False)

    print(
        f"[GOLD SUCCESS] {dataset}: "
        f"{len(df):,} records"
    )

    print(f"Saved: {output}")


# --------------------------------------------------
# 4. LOAD ALL SILVER DATASETS
# --------------------------------------------------

def load_all_data():

    print("\nLOADING SILVER DATASETS")

    accounts = load_silver("accounts")
    merchants = load_silver("merchants")
    budgets = load_silver("budgets")

    cards = load_silver("card_transactions")
    upi = load_silver("upi_transactions")

    return accounts, merchants, budgets, cards, upi


# --------------------------------------------------
# 5. COMBINE CARD AND UPI TRANSACTIONS
# --------------------------------------------------

def combine_transactions(cards, upi):

    print("\nCOMBINING CARD AND UPI TRANSACTIONS")

    card_df = cards.copy()
    upi_df = upi.copy()

    card_df["payment_method"] = "CARD"
    upi_df["payment_method"] = "UPI"

    columns = [
        "txn_id",
        "account_id",
        "merchant_id",
        "txn_ts",
        "amount",
        "status",
        "payment_method"
    ]

    card_df = card_df[columns]
    upi_df = upi_df[columns]

    transactions = pd.concat(
        [card_df, upi_df],
        ignore_index=True
    )

    transactions["txn_ts"] = pd.to_datetime(
        transactions["txn_ts"],
        errors="coerce",
        utc=True
    )

    transactions["amount"] = pd.to_numeric(
        transactions["amount"],
        errors="coerce"
    )

    transactions["status"] = (
        transactions["status"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    transactions["payment_method"] = (
        transactions["payment_method"].str.upper()
    )

    transactions["year"] = (
        transactions["txn_ts"].dt.year
    )

    transactions["month"] = (
        transactions["txn_ts"].dt.month
    )

    transactions["year_month"] = (
        transactions["txn_ts"].dt.strftime("%Y-%m")
    )

    # Successful payment definition
    transactions["is_successful"] = (
        (
            (transactions["payment_method"] == "CARD")
            & transactions["status"].isin(
                ["APPROVED", "SUCCESS"]
            )
        )
        |
        (
            (transactions["payment_method"] == "UPI")
            & (transactions["status"] == "SUCCESS")
        )
    )

    transactions["spend_amount"] = np.where(
        transactions["is_successful"],
        transactions["amount"],
        0
    )

    print(
        f"Combined transactions: "
        f"{len(transactions):,}"
    )

    return transactions


# --------------------------------------------------
# 6. ENRICH TRANSACTIONS
# --------------------------------------------------

def enrich_transactions(
    transactions,
    accounts,
    merchants
):

    print("\nENRICHING TRANSACTIONS")

    account_columns = [
        "account_id",
        "customer_name",
        "city",
        "monthly_income"
    ]

    merchant_columns = [
        "merchant_id",
        "merchant_name",
        "category",
        "city"
    ]

    transactions = transactions.merge(
        accounts[account_columns],
        on="account_id",
        how="left"
    )

    transactions = transactions.merge(
        merchants[merchant_columns],
        on="merchant_id",
        how="left",
        suffixes=("_customer", "_merchant")
    )

    transactions["category"] = (
        transactions["category"]
        .fillna("Unknown")
        .str.lower()
    )

    save_gold(
        transactions,
        "gold_transaction_fact"
    )

    return transactions


# --------------------------------------------------
# 7. CUSTOMER SUMMARY
# --------------------------------------------------

def create_customer_summary(
    transactions,
    accounts
):

    print("\nCREATING CUSTOMER SUMMARY")

    successful = transactions[
        transactions["is_successful"]
    ]

    summary = successful.groupby(
        "account_id"
    ).agg(
        total_spending=("spend_amount", "sum"),
        total_transactions=("txn_id", "count"),
        average_transaction=("spend_amount", "mean")
    ).reset_index()

    summary = accounts.merge(
        summary,
        on="account_id",
        how="left"
    )

    summary[
        [
            "total_spending",
            "total_transactions",
            "average_transaction"
        ]
    ] = summary[
        [
            "total_spending",
            "total_transactions",
            "average_transaction"
        ]
    ].fillna(0)

    summary["spending_to_income_ratio"] = np.where(
        summary["monthly_income"].notna()
        & (summary["monthly_income"] > 0),

        (
            summary["total_spending"]
            / summary["monthly_income"]
        ) * 100,

        np.nan
    )

    save_gold(
        summary,
        "gold_customer_summary"
    )


# --------------------------------------------------
# 8. MONTHLY SPENDING ANALYSIS
# --------------------------------------------------

def create_monthly_spending(transactions):

    print("\nCREATING MONTHLY SPENDING ANALYSIS")

    successful = transactions[
        transactions["is_successful"]
    ].copy()

    monthly = successful.groupby(
        ["year_month", "year", "month"]
    ).agg(
        total_spending=("spend_amount", "sum"),
        total_transactions=("txn_id", "count"),
        unique_customers=("account_id", "nunique")
    ).reset_index()

    monthly = monthly.sort_values("year_month")

    save_gold(
        monthly,
        "gold_monthly_spending"
    )


# --------------------------------------------------
# 9. CATEGORY SPENDING ANALYSIS
# --------------------------------------------------

def create_category_spending(transactions):

    print("\nCREATING CATEGORY SPENDING")

    successful = transactions[
        transactions["is_successful"]
    ]

    category = successful.groupby(
        "category"
    ).agg(
        total_spending=("spend_amount", "sum"),
        total_transactions=("txn_id", "count"),
        unique_customers=("account_id", "nunique")
    ).reset_index()

    total = category["total_spending"].sum()

    category["spending_percentage"] = np.where(
        total > 0,
        category["total_spending"] / total * 100,
        0
    )

    category = category.sort_values(
        "total_spending",
        ascending=False
    )

    save_gold(
        category,
        "gold_category_spending"
    )


# --------------------------------------------------
# 10. BUDGET VS ACTUAL SPENDING
# --------------------------------------------------

def create_budget_analysis(
    transactions,
    budgets
):

    print("\nCREATING BUDGET ANALYSIS")

    successful = transactions[
        transactions["is_successful"]
    ]

    actual = successful.groupby(
        ["account_id", "year_month", "category"]
    ).agg(
        actual_spending=("spend_amount", "sum")
    ).reset_index()

    # Get unique months from transaction data
    months = successful[
        ["year_month"]
    ].drop_duplicates()

    months["month"] = pd.to_datetime(
        months["year_month"] + "-01"
    ).dt.month

    # Generate a monthly budget comparison
    budget_comparison = months.merge(
        budgets,
        how="cross"
    )

    budget_comparison = budget_comparison.merge(
        actual,
        on=[
            "account_id",
            "year_month",
            "category"
        ],
        how="left"
    )

    budget_comparison["actual_spending"] = (
        budget_comparison["actual_spending"].fillna(0)
    )

    budget_comparison["remaining_budget"] = (
        budget_comparison["monthly_budget"]
        - budget_comparison["actual_spending"]
    )

    budget_comparison["budget_usage_percentage"] = np.where(
        budget_comparison["monthly_budget"] > 0,

        (
            budget_comparison["actual_spending"]
            / budget_comparison["monthly_budget"]
        ) * 100,

        np.nan
    )

    budget_comparison["budget_status"] = np.select(
        [
            budget_comparison["remaining_budget"] < 0,
            budget_comparison["remaining_budget"] == 0
        ],
        [
            "OVER_BUDGET",
            "BUDGET_EXHAUSTED"
        ],
        default="WITHIN_BUDGET"
    )

    save_gold(
        budget_comparison,
        "gold_budget_analysis"
    )


# --------------------------------------------------
# 11. MERCHANT ANALYSIS
# --------------------------------------------------

def create_merchant_analysis(transactions):

    print("\nCREATING MERCHANT ANALYSIS")

    successful = transactions[
        transactions["is_successful"]
    ]

    merchant = successful.groupby(
        [
            "merchant_id",
            "merchant_name",
            "category",
            "city_merchant"
        ],
        dropna=False
    ).agg(
        total_revenue=("spend_amount", "sum"),
        total_transactions=("txn_id", "count"),
        unique_customers=("account_id", "nunique"),
        average_transaction=("spend_amount", "mean")
    ).reset_index()

    merchant = merchant.sort_values(
        "total_revenue",
        ascending=False
    )

    save_gold(
        merchant,
        "gold_merchant_analysis"
    )


# --------------------------------------------------
# 12. PAYMENT METHOD ANALYSIS
# --------------------------------------------------

def create_payment_analysis(transactions):

    print("\nCREATING PAYMENT METHOD ANALYSIS")

    payment = transactions.groupby(
        ["payment_method", "status"]
    ).agg(
        total_transactions=("txn_id", "count"),
        total_amount=("amount", "sum"),
        successful_spending=("spend_amount", "sum")
    ).reset_index()

    save_gold(
        payment,
        "gold_payment_analysis"
    )


# --------------------------------------------------
# 13. MAIN GOLD PIPELINE
# --------------------------------------------------

def run_gold():

    print("\n" + "=" * 65)
    print("STARTING GOLD LAYER")
    print("=" * 65)

    (
        accounts,
        merchants,
        budgets,
        cards,
        upi
    ) = load_all_data()

    transactions = combine_transactions(
        cards,
        upi
    )

    transactions = enrich_transactions(
        transactions,
        accounts,
        merchants
    )

    create_customer_summary(
        transactions,
        accounts
    )

    create_monthly_spending(
        transactions
    )

    create_category_spending(
        transactions
    )

    create_budget_analysis(
        transactions,
        budgets
    )

    create_merchant_analysis(
        transactions
    )

    create_payment_analysis(
        transactions
    )

    print("\n" + "=" * 65)
    print("GOLD LAYER COMPLETED SUCCESSFULLY")
    print("=" * 65)

    print("\nGold datasets created:")
    for folder in GOLD_DIR.iterdir():
        if folder.is_dir():
            print(" -", folder.name)


# --------------------------------------------------
# 14. EXECUTE
# --------------------------------------------------

if __name__ == "__main__":
    run_gold()
