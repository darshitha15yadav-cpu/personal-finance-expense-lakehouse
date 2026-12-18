
from pathlib import Path

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Expense Analytics Dashboard",
    page_icon="💰",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent
GOLD_DIR = BASE_DIR / "data" / "gold"


# ============================================================
# LOAD LATEST GOLD DATASETS
# ============================================================

@st.cache_data
def load_gold(dataset_name):

    folder = GOLD_DIR / dataset_name

    files = list(folder.glob("*.parquet"))

    if not files:
        raise FileNotFoundError(
            f"No parquet files found in {folder}"
        )

    latest_file = max(
        files,
        key=lambda file: file.stat().st_mtime
    )

    return pd.read_parquet(latest_file)


# ============================================================
# LOAD ALL DATASETS
# ============================================================

@st.cache_data
def load_all_data():

    datasets = {
        "transactions": load_gold("gold_transaction_fact"),
        "customers": load_gold("gold_customer_summary"),
        "monthly": load_gold("gold_monthly_spending"),
        "category": load_gold("gold_category_spending"),
        "budget": load_gold("gold_budget_analysis"),
        "merchant": load_gold("gold_merchant_analysis"),
        "payment": load_gold("gold_payment_analysis")
    }

    return datasets


# ============================================================
# DASHBOARD
# ============================================================

st.title("💰 Personal Expense Analytics Dashboard")

st.markdown(
    "### Financial Insights | Transaction Analysis | Budget Monitoring"
)

st.caption(
    "Powered by Python, Pandas, NumPy, Plotly and Medallion Architecture"
)

try:
    data = load_all_data()

    transactions = data["transactions"].copy()
    customers = data["customers"].copy()
    budget = data["budget"].copy()

except Exception as error:

    st.error(f"Unable to load Gold datasets: {error}")
    st.stop()


# ============================================================
# DATA PREPARATION
# ============================================================

transactions["txn_ts"] = pd.to_datetime(
    transactions["txn_ts"],
    errors="coerce",
    utc=True
)

transactions["amount"] = pd.to_numeric(
    transactions["amount"],
    errors="coerce"
)

transactions["spend_amount"] = pd.to_numeric(
    transactions["spend_amount"],
    errors="coerce"
).fillna(0)

transactions["is_successful"] = (
    transactions["is_successful"].fillna(False).astype(bool)
)

transactions["year_month"] = (
    transactions["txn_ts"].dt.strftime("%Y-%m")
)


# ============================================================
# SIDEBAR FILTERS
# ============================================================

st.sidebar.title("🔎 Dashboard Filters")

min_date = transactions["txn_ts"].min().date()
max_date = transactions["txn_ts"].max().date()

date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(min_date, max_date)
)

cities = sorted(
    transactions["city_customer"].dropna().unique()
)

selected_cities = st.sidebar.multiselect(
    "Select City",
    cities,
    default=cities
)

categories = sorted(
    transactions["category"].dropna().unique()
)

selected_categories = st.sidebar.multiselect(
    "Select Category",
    categories,
    default=categories
)

payment_methods = sorted(
    transactions["payment_method"].dropna().unique()
)

selected_payments = st.sidebar.multiselect(
    "Payment Method",
    payment_methods,
    default=payment_methods
)

statuses = sorted(
    transactions["status"].dropna().unique()
)

selected_statuses = st.sidebar.multiselect(
    "Transaction Status",
    statuses,
    default=statuses
)


# ============================================================
# APPLY FILTERS
# ============================================================

filtered = transactions.copy()

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:

    start_date, end_date = date_range

    filtered = filtered[
        (filtered["txn_ts"].dt.date >= start_date)
        &
        (filtered["txn_ts"].dt.date <= end_date)
    ]

filtered = filtered[
    filtered["city_customer"].isin(selected_cities)
    &
    filtered["category"].isin(selected_categories)
    &
    filtered["payment_method"].isin(selected_payments)
    &
    filtered["status"].isin(selected_statuses)
]

successful = filtered[
    filtered["is_successful"]
].copy()


# ============================================================
# KEY PERFORMANCE INDICATORS
# ============================================================

st.subheader("📊 Key Performance Indicators")

total_transactions = len(filtered)

total_customers = filtered["account_id"].nunique()

total_spending = successful["spend_amount"].sum()

successful_transactions = len(successful)

success_rate = (
    successful_transactions / total_transactions * 100
    if total_transactions > 0 else 0
)

average_transaction = (
    successful["spend_amount"].mean()
    if successful_transactions > 0 else 0
)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Total Customers",
    f"{total_customers:,}"
)

col2.metric(
    "Total Transactions",
    f"{total_transactions:,}"
)

col3.metric(
    "Total Spending",
    f"₹{total_spending:,.2f}"
)

col4, col5, col6 = st.columns(3)

col4.metric(
    "Successful Transactions",
    f"{successful_transactions:,}"
)

col5.metric(
    "Success Rate",
    f"{success_rate:.2f}%"
)

col6.metric(
    "Average Transaction",
    f"₹{average_transaction:,.2f}"
)


st.divider()


# ============================================================
# MONTHLY SPENDING ANALYSIS
# ============================================================

st.subheader("📅 Monthly Spending Analysis")

if not successful.empty:

    monthly = (
        successful.groupby("year_month")
        .agg(
            total_spending=("spend_amount", "sum"),
            total_transactions=("txn_id", "count")
        )
        .reset_index()
        .sort_values("year_month")
    )

    fig = px.line(
        monthly,
        x="year_month",
        y="total_spending",
        markers=True,
        title="Monthly Spending Trend",
        labels={
            "year_month": "Month",
            "total_spending": "Spending (₹)"
        }
    )

    fig.update_layout(
        template="plotly_white",
        hovermode="x unified"
    )

    st.plotly_chart(fig, use_container_width=True)

else:
    st.info("No successful transactions for the selected filters.")


# ============================================================
# CATEGORY ANALYSIS
# ============================================================

st.divider()

st.subheader("🛒 Category-wise Spending")

if not successful.empty:

    category_data = (
        successful.groupby("category")
        .agg(
            total_spending=("spend_amount", "sum"),
            transactions=("txn_id", "count")
        )
        .reset_index()
        .sort_values("total_spending", ascending=False)
    )

    col1, col2 = st.columns(2)

    with col1:

        fig = px.pie(
            category_data,
            names="category",
            values="total_spending",
            hole=0.45,
            title="Spending Distribution by Category"
        )

        st.plotly_chart(fig, use_container_width=True)

    with col2:

        fig = px.bar(
            category_data,
            x="category",
            y="total_spending",
            color="category",
            title="Category Spending Comparison"
        )

        st.plotly_chart(fig, use_container_width=True)

    st.dataframe(
        category_data,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# CUSTOMER ANALYSIS
# ============================================================

st.divider()

st.subheader("👥 Top Customers by Spending")

if not successful.empty:

    customer_data = (
        successful.groupby("account_id")
        .agg(
            total_spending=("spend_amount", "sum"),
            transaction_count=("txn_id", "count")
        )
        .reset_index()
        .sort_values(
            "total_spending",
            ascending=False
        )
        .head(10)
    )

    customer_data = customer_data.merge(
        customers[["account_id", "customer_name", "city"]],
        on="account_id",
        how="left"
    )

    fig = px.bar(
        customer_data,
        x="customer_name",
        y="total_spending",
        color="city",
        title="Top 10 Customers by Spending"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(
        customer_data,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# BUDGET ANALYSIS
# ============================================================

st.divider()

st.subheader("💳 Budget vs Actual Spending")

if not budget.empty:

    budget_summary = (
        budget.groupby("category")
        .agg(
            total_budget=("monthly_budget", "sum"),
            actual_spending=("actual_spending", "sum")
        )
        .reset_index()
    )

    col1, col2 = st.columns(2)

    with col1:

        fig = go.Figure()

        fig.add_trace(
            go.Bar(
                name="Budget",
                x=budget_summary["category"],
                y=budget_summary["total_budget"]
            )
        )

        fig.add_trace(
            go.Bar(
                name="Actual Spending",
                x=budget_summary["category"],
                y=budget_summary["actual_spending"]
            )
        )

        fig.update_layout(
            barmode="group",
            title="Budget vs Actual Spending",
            template="plotly_white"
        )

        st.plotly_chart(fig, use_container_width=True)

    with col2:

        budget_summary["remaining_budget"] = (
            budget_summary["total_budget"]
            - budget_summary["actual_spending"]
        )

        st.dataframe(
            budget_summary,
            use_container_width=True,
            hide_index=True
        )


# ============================================================
# MERCHANT ANALYSIS
# ============================================================

st.divider()

st.subheader("🏪 Merchant Performance")

if not successful.empty:

    merchant_data = (
        successful.groupby("merchant_name")
        .agg(
            revenue=("spend_amount", "sum"),
            transactions=("txn_id", "count")
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
        .head(10)
    )

    fig = px.bar(
        merchant_data,
        x="merchant_name",
        y="revenue",
        title="Top 10 Merchants by Revenue"
    )

    st.plotly_chart(fig, use_container_width=True)


# ============================================================
# PAYMENT ANALYSIS
# ============================================================

st.divider()

st.subheader("💰 Payment Method Analysis")

if not filtered.empty:

    payment_data = (
        filtered.groupby("payment_method")
        .agg(
            total_transactions=("txn_id", "count"),
            successful_transactions=("is_successful", "sum")
        )
        .reset_index()
    )

    fig = px.bar(
        payment_data,
        x="payment_method",
        y="total_transactions",
        color="payment_method",
        title="Transactions by Payment Method"
    )

    st.plotly_chart(fig, use_container_width=True)

    status_data = (
        filtered.groupby("status")
        .size()
        .reset_index(name="transactions")
    )

    fig = px.pie(
        status_data,
        names="status",
        values="transactions",
        hole=0.4,
        title="Transaction Status Distribution"
    )

    st.plotly_chart(fig, use_container_width=True)


# ============================================================
# RAW TRANSACTION DATA
# ============================================================

st.divider()

st.subheader("📋 Transaction Details")

st.dataframe(
    filtered.head(500),
    use_container_width=True,
    hide_index=True
)

csv_data = filtered.to_csv(index=False).encode("utf-8")

st.download_button(
    label="⬇️ Download Filtered Transactions CSV",
    data=csv_data,
    file_name="expense_transactions.csv",
    mime="text/csv"
)


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.markdown(
    """
    <div style="text-align:center">
        <p><b>Personal Expense Analytics System</b></p>
        <p>Built using Python | Pandas | NumPy | Plotly | Streamlit</p>
        <p>Data Engineering Pipeline: Bronze → Silver → Gold</p>
    </div>
    """,
    unsafe_allow_html=True
)
