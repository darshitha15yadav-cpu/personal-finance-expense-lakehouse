"""Generate >=100 MB of raw landing data for the Personal Finance / Expense lakehouse.

landing/
  accounts/accounts.parquet                 Parquet - core-banking account master
  merchants/merchants.xml                   XML     - merchant master from the card network
  budgets/budgets.xlsx                      Excel   - budgets entered by customers in the app
  card_transactions/card_transactions.psv   PSV     - pipe-delimited card switch export (~70%)
  upi_transactions/upi_transactions.jsonl   JSONL   - nested UPI payment events (~30%)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from common.datagen import cli, dirty, fill_until, fmt_dates, ids, variants, write_file  # noqa: E402

CATEGORY_MEAN_INR = {"Groceries": 800, "Dining": 600, "Fuel": 1500, "Shopping": 2500, "Utilities": 1800,
                     "Entertainment": 700, "Health": 1200, "Travel": 5000}
CITIES = ["Mumbai", "Delhi", "Bengaluru", "Chennai", "Pune", "Hyderabad", "Kolkata"]
USD_INR = 83.0
YEAR_START = pd.Timestamp("2025-01-01")


def generate(landing, target_mb=100, seed=42):
    landing = Path(landing)
    rng = np.random.default_rng(seed)
    n_acc, n_merch = 2000, 400
    acc_ids = ids("AC", np.arange(1, n_acc + 1))
    merch_ids = ids("M", np.arange(1, n_merch + 1), 4)
    cats = np.array(list(CATEGORY_MEAN_INR))
    merch_cat = rng.choice(cats, n_merch)
    merch_mean = np.array([CATEGORY_MEAN_INR[c] for c in merch_cat])

    accounts = pd.DataFrame({
        "account_id": acc_ids,
        "customer_name": [f"Customer {i}" for i in range(1, n_acc + 1)],
        "city": rng.choice(CITIES, n_acc),
        "monthly_income": rng.lognormal(11.2, 0.45, n_acc).round(-2),
        "opened_date": fmt_dates(pd.Timestamp("2015-01-01") + pd.to_timedelta(rng.integers(0, 3500, n_acc), unit="D"), rng, alt_rate=0),
    })
    write_file(dirty(accounts, rng, rate=0.01, nulls=["monthly_income"]), landing / "accounts" / "accounts.parquet", "parquet")
    write_file(pd.DataFrame({"merchant_id": merch_ids, "merchant_name": [f"{c} Hub {i}" for i, c in enumerate(merch_cat, 1)],
                             "category": variants(merch_cat, {c: [c, c.upper(), c.lower()] for c in cats}, rng),
                             "city": rng.choice(CITIES, n_merch)}),
               landing / "merchants" / "merchants.xml", "xml")
    bud = pd.MultiIndex.from_product([acc_ids, cats], names=["account_id", "category"]).to_frame(index=False)
    bud["monthly_budget"] = (bud["category"].map(CATEGORY_MEAN_INR) * 6 * rng.uniform(0.6, 1.5, len(bud))).round(-2)
    write_file(bud, landing / "budgets" / "budgets.xlsx", "xlsx")

    def when(rng, size):
        secs = rng.integers(0, 365 * 86400, size)
        return YEAR_START + pd.to_timedelta(secs, unit="s"), secs

    def card(rng, start, size):
        a, m = rng.integers(0, n_acc, size), rng.integers(0, n_merch, size)
        usd = rng.random(size) < 0.03
        amt = np.where(usd, rng.gamma(2.0, merch_mean[m] / 2) / USD_INR, rng.gamma(2.0, merch_mean[m] / 2)).round(2)
        amt_str = amt.astype(str).astype(object)
        comma = rng.random(size) < 0.1
        amt_str[comma] = [f"{x:,.2f}" for x in amt[comma]]
        ts, _ = when(rng, size)
        df = pd.DataFrame({
            "txn_id": ids("C", np.arange(start + 1, start + size + 1), 9),
            "account_id": acc_ids[a], "merchant_id": merch_ids[m],
            "txn_ts": fmt_dates(ts, rng, "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M"),
            "amount": amt_str,
            "currency": np.where(usd, rng.choice(["USD", "usd"], size), rng.choice(["INR", "inr", "Rs"], size)),
            "channel": variants(rng.choice(["POS", "ECOM"], size, p=[0.6, 0.4]), {"POS": ["POS", "pos"], "ECOM": ["ECOM", "e-com"]}, rng),
            "status": variants(np.where(rng.random(size) < 0.96, "S", "F"), {"S": ["SUCCESS", "success", "Approved"], "F": ["FAILED", "declined"]}, rng),
        })
        return dirty(df, rng, rate=0.003, nulls=["amount", "merchant_id"], corrupt={"amount": ["-150.00", "N/A"], "account_id": ["AC99999"]})

    def upi(rng, start, size):
        a, m = rng.integers(0, n_acc, size), rng.integers(0, n_merch, size)
        _, secs = when(rng, size)
        df = pd.DataFrame({
            "txn_id": ids("U", np.arange(start + 1, start + size + 1), 9),
            "payer__account_id": acc_ids[a],
            "payer__vpa": np.char.add(acc_ids[a].astype(str), "@okbank").astype(object),
            "payee__merchant_id": merch_ids[m],
            "amount": rng.gamma(2.0, merch_mean[m] / 4).round(2),
            "txn_epoch": int(YEAR_START.timestamp()) + secs,
            "status": rng.choice(["success", "SUCCESS", "failure"], size, p=[0.6, 0.37, 0.03]),
        })
        return dirty(df, rng, rate=0.003, nulls=["amount"], corrupt={"txn_epoch": ["0", "not-a-time"]})

    fill_until(landing / "card_transactions" / "card_transactions.psv", card, target_mb * 0.7, "psv", seed=seed + 1)
    fill_until(landing / "upi_transactions" / "upi_transactions.jsonl", upi, target_mb * 0.3, "jsonl", seed=seed + 2)


if __name__ == "__main__":
    cli(generate, Path(__file__).resolve().parent)
