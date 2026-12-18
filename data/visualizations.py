
"""
GOLD LAYER VISUALIZATION
Personal Finance and Expense Lakehouse

Libraries: Pandas, NumPy, Matplotlib
Run from project root:
    python .\data\visualizations.py
"""

from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt


# --------------------------------------------------
# 1. PATH CONFIGURATION
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parents[1]

GOLD_DIR = PROJECT_DIR / "data" / "gold"
OUTPUT_DIR = PROJECT_DIR / "data" / "charts"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. LOAD LATEST GOLD DATASET
# --------------------------------------------------

def load_gold(dataset_name):

    folder = GOLD_DIR / dataset_name

    files = list(folder.glob("*.parquet"))

    if not files:
        raise FileNotFoundError(
            f"No Parquet file found in {folder}"
        )

    latest_file = max(
        files,
        key=lambda file: file.stat().st_mtime
    )

    print(f"Loading: {dataset_name}")

    return pd.read_parquet(latest_file)


# --------------------------------------------------
# 3. LOAD ALL GOLD DATASETS
# --------------------------------------------------

print("\n" + "=" * 60)
print("STARTING GOLD DATA VISUALIZATION")
print("=" * 60)

monthly = load_gold("gold_monthly_spending")
category = load_gold("gold_category_spending")
customer = load_gold("gold_customer_summary")
budget = load_gold("gold_budget_analysis")
merchant = load_gold("gold_merchant_analysis")
payment = load_gold("gold_payment_analysis")


# --------------------------------------------------
# 4. MONTHLY SPENDING TREND
# --------------------------------------------------

print("\nCreating monthly spending visualization...")

monthly = monthly.sort_values("year_month")

plt.figure(figsize=(12, 6))

plt.plot(
    monthly["year_month"],
    monthly["total_spending"] / 100000,
    marker="o",
    linewidth=2
)

plt.title("Monthly Customer Spending Trend")
plt.xlabel("Month")
plt.ylabel("Spending (Lakhs INR)")
plt.xticks(rotation=45)
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "monthly_spending.png",
    dpi=300
)

plt.close()


# --------------------------------------------------
# 5. CATEGORY SPENDING ANALYSIS
# --------------------------------------------------

print("Creating category spending visualization...")

category = category.sort_values(
    "total_spending",
    ascending=False
)

plt.figure(figsize=(11, 6))

plt.bar(
    category["category"],
    category["total_spending"] / 100000
)

plt.title("Spending by Category")
plt.xlabel("Category")
plt.ylabel("Spending (Lakhs INR)")
plt.xticks(rotation=35)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "category_spending.png",
    dpi=300
)

plt.close()


# --------------------------------------------------
# 6. CUSTOMER SPENDING ANALYSIS
# --------------------------------------------------

print("Creating customer spending visualization...")

top_customers = customer.nlargest(
    10,
    "total_spending"
)

plt.figure(figsize=(12, 6))

plt.bar(
    top_customers["account_id"],
    top_customers["total_spending"] / 1000
)

plt.title("Top 10 Customers by Spending")
plt.xlabel("Customer Account")
plt.ylabel("Total Spending (Thousand INR)")
plt.xticks(rotation=45)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "top_customers.png",
    dpi=300
)

plt.close()


# --------------------------------------------------
# 7. BUDGET VS ACTUAL SPENDING
# --------------------------------------------------

print("Creating budget analysis visualization...")

budget_summary = budget.groupby(
    "category"
).agg(
    total_budget=("monthly_budget", "sum"),
    actual_spending=("actual_spending", "sum")
).reset_index()

x = np.arange(len(budget_summary))
width = 0.35

plt.figure(figsize=(12, 6))

plt.bar(
    x - width / 2,
    budget_summary["total_budget"] / 100000,
    width,
    label="Budget"
)

plt.bar(
    x + width / 2,
    budget_summary["actual_spending"] / 100000,
    width,
    label="Actual Spending"
)

plt.title("Budget vs Actual Spending by Category")
plt.xlabel("Category")
plt.ylabel("Amount (Lakhs INR)")
plt.xticks(
    x,
    budget_summary["category"],
    rotation=35
)

plt.legend()
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "budget_vs_actual.png",
    dpi=300
)

plt.close()


# --------------------------------------------------
# 8. MERCHANT REVENUE ANALYSIS
# --------------------------------------------------

print("Creating merchant analysis visualization...")

top_merchants = merchant.nlargest(
    10,
    "total_revenue"
)

plt.figure(figsize=(12, 6))

plt.barh(
    top_merchants["merchant_name"],
    top_merchants["total_revenue"] / 100000
)

plt.title("Top 10 Merchants by Revenue")
plt.xlabel("Revenue (Lakhs INR)")
plt.ylabel("Merchant")

plt.gca().invert_yaxis()
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "merchant_revenue.png",
    dpi=300
)

plt.close()


# --------------------------------------------------
# 9. PAYMENT METHOD ANALYSIS
# --------------------------------------------------

print("Creating payment method visualization...")

payment_summary = payment.groupby(
    "payment_method"
)["total_transactions"].sum()

plt.figure(figsize=(8, 6))

plt.pie(
    payment_summary,
    labels=payment_summary.index,
    autopct="%1.1f%%",
    startangle=90
)

plt.title("Transaction Distribution by Payment Method")
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "payment_method.png",
    dpi=300
)

plt.close()


# --------------------------------------------------
# 10. PAYMENT STATUS ANALYSIS
# --------------------------------------------------

print("Creating payment status visualization...")

status_summary = payment.groupby(
    "status"
)["total_transactions"].sum()

plt.figure(figsize=(9, 6))

plt.bar(
    status_summary.index,
    status_summary.values
)

plt.title("Transaction Distribution by Payment Status")
plt.xlabel("Payment Status")
plt.ylabel("Number of Transactions")

plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "payment_status.png",
    dpi=300
)

plt.close()


# --------------------------------------------------
# 11. GENERATE ANALYTICS SUMMARY
# --------------------------------------------------

print("\nGenerating analytics summary...")

summary = pd.DataFrame({
    "Metric": [
        "Total Customers",
        "Total Transactions",
        "Total Spending",
        "Total Merchants",
        "Total Categories",
        "Total Budget Records",
        "Total Successful Spending"
    ],

    "Value": [
        len(customer),
        int(monthly["total_transactions"].sum()),
        round(monthly["total_spending"].sum(), 2),
        len(merchant),
        len(category),
        len(budget),
        round(
            payment["successful_spending"].sum(),
            2
        )
    ]
})

summary.to_csv(
    OUTPUT_DIR / "analytics_summary.csv",
    index=False
)

print("\nANALYTICS SUMMARY")
print(summary.to_string(index=False))


# --------------------------------------------------
# 12. FINAL OUTPUT
# --------------------------------------------------

print("\n" + "=" * 60)
print("VISUALIZATION COMPLETED SUCCESSFULLY")
print("=" * 60)

print("\nGenerated files:")

for file in sorted(OUTPUT_DIR.iterdir()):
    print(" -", file.name)

print("\nOutput folder:")
print(OUTPUT_DIR)
