# P02 — Personal Finance & Expense Lakehouse (Banking)

**Problem.** A bank receives card transactions from the card switch as a pipe-delimited file, and UPI payments as nested JSON events.
The two feeds use different schemas, currencies and timestamp styles (formatted strings vs epoch seconds). Customers set budgets in the app.
Build one conformed transaction table and the analytics behind a budgeting product.

## Architecture

```
 accounts.parquet ─┐                                   accounts / merchants / budgets
 merchants.xml    ─┤                                          │
 budgets.xlsx     ─┼─▶ BRONZE ─▶ conform_transactions() ──────┼──▶ SILVER transactions ─▶ GOLD monthly_category_spend
 card_*.psv  70%  ─┤            card: txn_ts string            │    (currency→INR,         budget_utilization (OK/WARN/OVER)
 upi_*.jsonl 30%  ─┘            upi : epoch → ts, payer.* →    │     status/channel std,    savings_rate · spend_forecast (polyfit)
                                      account_id, payee.* →    │     FK + range checks)     category_trend · channel_mix
                                      merchant_id (UNION)      └─▶ quarantine              spend_anomalies (z-score)
```

## Input files

| Source | Format | Share | Injected issues |
|---|---|---|---|
| accounts | Parquet | small | missing income |
| merchants | XML | small | category case drift (`GROCERIES`, `dining`) |
| budgets | XLSX | small | — |
| card_transactions | PSV | ~70% | `1,234.50` thousands separators, `USD/usd/Rs/inr`, `Approved/declined`, `-150.00`, `N/A`, unknown account, `dd/mm/yyyy` dates |
| upi_transactions | JSONL nested `payer`, `payee` | ~30% | epoch `0` / `not-a-time`, missing amount |

## Silver rules
`unknown_account`, `unknown_merchant`, `bad_amount`, `bad_currency`, `bad_status`, `bad_timestamp`, `missing_income`, `missing_category`, `bad_budget`

## Gold tables
`monthly_category_spend`, `budget_utilization`, `savings_rate`, `spend_forecast`, `category_trend`, `channel_mix`, `spend_anomalies`

## Run
```bash
python p02_expense_tracker/run_pipeline.py --sample && pytest p02_expense_tracker -v
```

## Extensions
Recurring-payment (subscription) detection, a merchant fuzzy-matching dimension, and incremental daily loads that use `_batch_id`.
