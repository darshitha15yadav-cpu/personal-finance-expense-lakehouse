
"""
GOLD LAYER - DATA QUALITY VALIDATION
Personal Finance & Expense Lakehouse

Validates all Gold datasets created by gold.py.
Uses Pandas and NumPy.
"""

from pathlib import Path

import pandas as pd
import numpy as np


# --------------------------------------------------
# 1. PATH CONFIGURATION
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parents[1]
GOLD_DIR = PROJECT_DIR / "data" / "gold"

DATASETS = [
    "gold_transaction_fact",
    "gold_customer_summary",
    "gold_monthly_spending",
    "gold_category_spending",
    "gold_budget_analysis",
    "gold_merchant_analysis",
    "gold_payment_analysis"
]


# --------------------------------------------------
# 2. LOAD LATEST GOLD DATASET
# --------------------------------------------------

def load_gold(dataset_name):

    folder = GOLD_DIR / dataset_name

    files = list(folder.glob("*.parquet"))

    if not files:
        raise FileNotFoundError(
            f"No Gold Parquet file found for {dataset_name}"
        )

    latest_file = max(
        files,
        key=lambda file: file.stat().st_mtime
    )

    return pd.read_parquet(latest_file)


# --------------------------------------------------
# 3. VALIDATION FUNCTIONS
# --------------------------------------------------

def check(condition, description):

    if condition:
        print(f"[PASS] {description}")
    else:
        print(f"[FAIL] {description}")


# --------------------------------------------------
# 4. MAIN VALIDATION
# --------------------------------------------------

def validate_gold():

    print("=" * 60)
    print("GOLD DATA QUALITY VALIDATION")
    print("=" * 60)

    data = {}

    for dataset in DATASETS:

        data[dataset] = load_gold(dataset)

    transactions = data["gold_transaction_fact"]
    customers = data["gold_customer_summary"]
    monthly = data["gold_monthly_spending"]
    categories = data["gold_category_spending"]
    budgets = data["gold_budget_analysis"]
    merchants = data["gold_merchant_analysis"]
    payments = data["gold_payment_analysis"]

    # --------------------------------------------------
    # RECORD COUNTS
    # --------------------------------------------------

    print("\n1. RECORD COUNTS")

    for name, df in data.items():
        print(f"{name}: {len(df):,} rows")

    # --------------------------------------------------
    # TRANSACTION VALIDATION
    # --------------------------------------------------

    print("\n2. TRANSACTION CHECKS")

    check(
        transactions["txn_id"].notna().all(),
        "Transaction IDs are present"
    )

    check(
        transactions["txn_id"].is_unique,
        "Transaction IDs are unique"
    )

    check(
        transactions["txn_ts"].notna().all(),
        "Transaction timestamps are valid"
    )

    check(
        transactions["amount"].notna().all(),
        "Transaction amounts are present"
    )

    amounts = pd.to_numeric(
        transactions["amount"],
        errors="coerce"
    )

    check(
        np.isfinite(amounts).all(),
        "Transaction amounts are finite"
    )

    check(
        (amounts >= 0).all(),
        "No negative transaction amounts"
    )

    check(
        transactions["account_id"].notna().all(),
        "Transaction account IDs are present"
    )

    check(
        transactions["merchant_id"].notna().all(),
        "Transaction merchant IDs are present"
    )

    # --------------------------------------------------
    # CUSTOMER VALIDATION
    # --------------------------------------------------

    print("\n3. CUSTOMER CHECKS")

    check(
        customers["account_id"].is_unique,
        "One row per customer"
    )

    check(
        customers["income_missing_flag"].equals(
            customers["monthly_income"].isna()
        ),
        "Missing income flags are correct"
    )

    check(
        (customers["total_spending"] >= 0).all(),
        "Customer spending is non-negative"
    )

    # --------------------------------------------------
    # MONTHLY VALIDATION
    # --------------------------------------------------

    print("\n4. MONTHLY ANALYSIS CHECKS")

    check(
        len(monthly) == 12,
        "12 monthly records available"
    )

    check(
        monthly["year_month"].is_unique,
        "Monthly periods are unique"
    )

    check(
        (monthly["total_spending"] >= 0).all(),
        "Monthly spending is non-negative"
    )

    # --------------------------------------------------
    # CATEGORY VALIDATION
    # --------------------------------------------------

    print("\n5. CATEGORY CHECKS")

    check(
        categories["category"].is_unique,
        "Category records are unique"
    )

    check(
        np.isclose(
            categories["spending_percentage"].sum(),
            100,
            atol=0.01
        ),
        "Category spending percentages total 100%"
    )

    # --------------------------------------------------
    # BUDGET VALIDATION
    # --------------------------------------------------

    print("\n6. BUDGET CHECKS")

    check(
        not budgets.duplicated(
            ["year_month", "account_id", "category"]
        ).any(),
        "No duplicate account-category-month combinations"
    )

    expected_remaining = (
        budgets["monthly_budget"]
        - budgets["actual_spending"]
    )

    check(
        np.allclose(
            budgets["remaining_budget"],
            expected_remaining,
            equal_nan=True
        ),
        "Remaining budget is calculated correctly"
    )

    expected_percentage = np.where(
        budgets["monthly_budget"] > 0,
        (
            budgets["actual_spending"]
            / budgets["monthly_budget"]
        ) * 100,
        np.nan
    )

    check(
        np.allclose(
            budgets["budget_usage_percentage"],
            expected_percentage,
            equal_nan=True
        ),
        "Budget usage percentage is calculated correctly"
    )

    # --------------------------------------------------
    # MERCHANT VALIDATION
    # --------------------------------------------------

    print("\n7. MERCHANT CHECKS")

    check(
        merchants["merchant_id"].is_unique,
        "Merchant IDs are unique"
    )

    check(
        (merchants["total_transactions"] >= 0).all(),
        "Merchant transaction counts are valid"
    )

    # --------------------------------------------------
    # PAYMENT VALIDATION
    # --------------------------------------------------

    print("\n8. PAYMENT CHECKS")

    check(
        not payments.duplicated(
            ["payment_method", "status"]
        ).any(),
        "Payment method and status combinations are unique"
    )

    check(
        (payments["total_transactions"] >= 0).all(),
        "Payment transaction counts are valid"
    )

    # --------------------------------------------------
    # FINAL SUMMARY
    # --------------------------------------------------

    print("\n9. FINAL SUMMARY")

    print(f"Total transactions: {len(transactions):,}")
    print(f"Total customers: {len(customers):,}")
    print(f"Total monthly records: {len(monthly):,}")
    print(f"Total categories: {len(categories):,}")
    print(f"Total budget records: {len(budgets):,}")
    print(f"Total merchants: {len(merchants):,}")

    print("\n" + "=" * 60)
    print("GOLD VALIDATION COMPLETED")
    print("=" * 60)


# --------------------------------------------------
# 5. EXECUTION
# --------------------------------------------------

if __name__ == "__main__":
    validate_gold()
