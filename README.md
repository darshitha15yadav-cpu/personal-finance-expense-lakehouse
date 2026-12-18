# P02 --- Personal Finance & Expense Lakehouse (Banking)

## 1. Project overview

This project builds a small personal-finance data lakehouse using
**Python, Pandas, NumPy and the Medallion Architecture**.

A bank receives transaction data from two different systems:

-   Card transactions arrive in a pipe-separated (`.psv`) file.
-   UPI transactions arrive as nested JSON Lines (`.jsonl`) events.
-   Customer account details, merchant details and monthly budgets
    arrive as separate reference datasets.

The sources have different schemas, date formats, currencies, status
values and data-quality issues. The goal is to ingest the raw files,
create one standardized transaction dataset, validate it, and produce
financial analytics for a budgeting product.

### Main objectives

1.  Ingest raw data without losing the original source records.
2.  Clean and standardize card and UPI transactions.
3.  Validate transactions against account and merchant reference data.
4.  Quarantine invalid records with clear rejection reasons.
5.  Generate monthly spending, budget and customer-finance analytics.
6.  Use NumPy for forecasting and statistical anomaly detection.

------------------------------------------------------------------------

## 2. Technology stack

  -----------------------------------------------------------------------
  Technology                          Purpose
  ----------------------------------- -----------------------------------
  Python                              Pipeline implementation and
                                      orchestration

  Pandas                              Reading files, data cleaning,
                                      joins, grouping and aggregation

  NumPy                               Numerical calculations, linear
                                      trend forecasting and Z-scores

  XML parser                          Reading the merchant XML file
  (`xml.etree.ElementTree`)           

  Parquet                             Efficient storage for processed
                                      datasets

  pytest                              Pipeline and data-quality testing
  -----------------------------------------------------------------------

**Pandas is the main data-processing library. NumPy is used for
numerical analysis in the Gold layer.** Python's XML and JSON libraries
can be used to parse those source formats before converting the records
into Pandas DataFrames.

------------------------------------------------------------------------

## 3. Input datasets

The following are the actual sample files supplied with this project.

  --------------------------------------------------------------------------
  File                       Actual format           Description
  -------------------------- ----------------------- -----------------------
  `accounts.csv`             CSV                     Customer account
                                                     details and monthly
                                                     income

  `budgets.csv`              CSV                     Monthly spending
                                                     budgets by account and
                                                     category

  `card_transactions.psv`    Pipe-separated          Card transaction events

  `merchants.xml`            XML                     Merchant ID, name,
                                                     category and city

  `upi_transactions.jsonl`   JSON Lines              UPI events with nested
                                                     payer and payee fields
  --------------------------------------------------------------------------

> Note: The original project outline mentioned Parquet accounts and XLSX
> budgets. The uploaded sample files are `accounts.csv` and
> `budgets.csv`, so this README documents the supplied files. The
> pipeline can later be extended to support the other formats.

### Sample-data issues to handle

  -----------------------------------------------------------------------
  Dataset                 Issue in the supplied   Expected handling
                          sample                  
  ----------------------- ----------------------- -----------------------
  Accounts                `AC00003` has missing   Keep the account; flag
                          monthly income          missing income for
                                                  finance metrics

  Merchants               Category values have    Normalize category
                          inconsistent casing,    names
                          such as `GROCERIES` and 
                          `dining`                

  Merchants               Merchant `M0005` has a  Flag the
                          missing category        merchant/category issue

  Card                    Amount contains         Parse correctly as a
                          thousands separator,    number
                          e.g. `2,100.00`         

  Card                    Currency values include Normalize currency
                          `INR`, `inr`, `Rs` and  codes; convert USD
                          `USD`                   using a configured FX
                                                  rate

  Card                    Status values include   Standardize status
                          `SUCCESS`, `success`,   values
                          `Approved` and          
                          `declined`              

  Card                    Channel values include  Standardize channel
                          `POS`, `pos`, `ECOM`    values
                          and `e-com`             

  Card                    Date values use more    Parse supported formats
                          than one format         into one datetime type

  Card                    Negative amount         Flag for business-rule
                          `-150.00`               review; do not silently
                                                  change its sign

  Card                    Amount `N/A`            Quarantine as
                                                  `bad_amount`

  Card                    Account `AC99999` does  Quarantine as
                          not exist in accounts   `unknown_account`

  Card                    Merchant `M0009` does   Quarantine as
                          not exist in merchants  `unknown_merchant`

  Card                    Transaction ID          Identify and handle
                          `C000000001` occurs     duplicate record
                          twice                   

  UPI                     Nested                  Flatten into common
                          `payer.account_id` and  account and merchant
                          `payee.merchant_id`     columns

  UPI                     `txn_epoch` is supplied Convert valid epoch
                          as epoch seconds        values to datetime

  UPI                     `txn_epoch` contains    Quarantine as
                          `not-a-time`            `bad_timestamp`
  -----------------------------------------------------------------------

The sample files are deliberately small and contain test cases. Do not
assume they represent production-scale data.

------------------------------------------------------------------------

## 4. Medallion Architecture

The pipeline has three main layers:

``` text
                         SOURCE DATA
        accounts.csv | budgets.csv | merchants.xml
        card_transactions.psv | upi_transactions.jsonl
                              |
                              v
                    +-------------------+
                    |   BRONZE LAYER    |
                    | Raw ingestion     |
                    | Preserve sources  |
                    +-------------------+
                              |
                              v
                    +-------------------+
                    |   SILVER LAYER    |
                    | Clean and validate|
                    | Conform card + UPI|
                    +-------------------+
                         |           |
                         v           v
                    Clean data    Quarantine
                         |
                         v
                    +-------------------+
                    |    GOLD LAYER     |
                    | Financial metrics |
                    | Trends and insights|
                    +-------------------+
                              |
                              v
                    Analytics / Dashboard
```

### A. BRONZE LAYER --- Raw ingestion

**Purpose:** Bring all source data into the lakehouse while preserving
the original information.

#### What to do

1.  Read `accounts.csv` and `budgets.csv` with `pandas.read_csv()`.
2.  Read `card_transactions.psv` using `sep="|"`.
3.  Parse `merchants.xml` using `xml.etree.ElementTree`, then convert
    the records into a DataFrame.
4.  Read `upi_transactions.jsonl` using `pandas.read_json(lines=True)`.
5.  Preserve the original nested UPI fields at this stage.
6.  Add ingestion metadata, such as:
    -   `_source_file`
    -   `_ingested_at`
    -   `_batch_id`
7.  Save the ingested datasets into the Bronze directory.

#### What NOT to do

-   Do not remove duplicates.
-   Do not replace missing values.
-   Do not normalize currency or status.
-   Do not remove invalid transactions.
-   Do not overwrite the original source values.

Bronze should retain the raw information so that transformations can be
repeated and audited.

#### Suggested Bronze outputs

``` text
data/
└── bronze/
    ├── accounts/
    │   └── accounts_raw.parquet
    ├── budgets/
    │   └── budgets_raw.parquet
    ├── merchants/
    │   └── merchants_raw.parquet
    ├── card_transactions/
    │   └── card_transactions_raw.parquet
    └── upi_transactions/
        └── upi_transactions_raw.parquet
```

You may also retain the original input files separately. The Parquet
files above are Bronze copies, not cleaned Silver datasets.

------------------------------------------------------------------------

### B. SILVER LAYER --- Cleaning, transformation and validation

**Purpose:** Convert the raw source records into reliable, consistent
and usable datasets.

This is the most important transformation layer in this project.

#### Step 1 --- Standardize schemas

Create a common transaction structure for both card and UPI:

  Common column     Card source      UPI source
  ----------------- ---------------- ------------------------
  `txn_id`          `txn_id`         `txn_id`
  `account_id`      `account_id`     `payer.account_id`
  `merchant_id`     `merchant_id`    `payee.merchant_id`
  `txn_ts`          `txn_ts`         `txn_epoch`
  `amount`          `amount`         `amount`
  `currency`        `currency`       Not supplied in sample
  `channel`         Source channel   Set to `UPI`
  `status`          `status`         `status`
  `source_system`   `CARD`           `UPI`

For UPI, flatten the nested payer and payee fields. Do not invent a
currency value: the sample does not provide a UPI currency column.
Document and apply an explicit source/business assumption if UPI amounts
are to be treated as INR.

#### Step 2 --- Clean and standardize values

-   Trim whitespace from string columns.
-   Standardize column names.
-   Convert amounts into numeric values after removing valid thousands
    separators.
-   Normalize `INR`, `inr` and `Rs` to `INR`.
-   Normalize status values to a controlled set, such as `SUCCESS`,
    `DECLINED` and `FAILED`.
-   Normalize channel values, for example `pos` to `POS` and `e-com` to
    `ECOM`.
-   Convert supported card date formats to Pandas datetime.
-   Convert valid UPI epoch seconds to Pandas datetime.
-   Normalize merchant categories, for example `GROCERIES` to
    `Groceries` and `dining` to `Dining`.

For USD transactions, use a documented, configurable exchange-rate input
or FX reference table. Do not hardcode an unexplained rate. Preserve the
original amount and currency, and add a standardized INR amount only
when conversion is supported.

#### Step 3 --- Validate records

Apply validation checks using Pandas.

  -------------------------------------------------------------------------
  Validation rule           Meaning                 Action
  ------------------------- ----------------------- -----------------------
  `unknown_account`         Account ID is absent    Quarantine transaction
                            from accounts           

  `unknown_merchant`        Merchant ID is absent   Quarantine transaction
                            from merchants          

  `bad_amount`              Amount is missing or    Quarantine transaction
                            cannot be parsed        

  `negative_amount`         Amount is negative      Quarantine for
                                                    business-rule review

  `bad_currency`            Currency is unsupported Quarantine transaction
                            or cannot be resolved   

  `bad_status`              Status cannot be mapped Quarantine transaction
                            to the accepted status  
                            set                     

  `bad_timestamp`           Timestamp cannot be     Quarantine transaction
                            parsed                  

  `duplicate_transaction`   Duplicate transaction   Keep according to a
                            ID or duplicate source  documented
                            record                  deduplication rule;
                                                    record the duplicate

  `missing_income`          Account monthly income  Flag account; exclude
                            is missing              from income-dependent
                                                    metrics

  `missing_category`        Merchant category is    Flag or quarantine for
                            missing                 category-dependent
                                                    analytics

  `bad_budget`              Budget is missing,      Exclude from budget
                            non-numeric or invalid  utilization and report
                                                    the issue
  -------------------------------------------------------------------------

Keep transaction validation separate from reference-data quality checks.
For example, missing account income does not automatically make every
transaction for that account invalid.

#### Step 4 --- Join reference data

Use Pandas `merge()` to enrich the standardized transactions with:

-   Account/customer information.
-   Merchant name.
-   Merchant category.
-   Merchant city.

Use appropriate join types and validate unmatched IDs. Keep budgets as a
separate reference dataset for Gold calculations.

#### Step 5 --- Combine card and UPI

After both sources have the same schema and compatible data types,
combine them using:

``` python
all_transactions = pandas.concat(
    [card_transactions, upi_transactions],
    ignore_index=True
)
```

Only validated records should be written to the clean Silver
transactions dataset. Store rejected records separately with a
`rejection_reason` column.

#### Suggested Silver outputs

``` text
data/
└── silver/
    ├── transactions/
    │   └── transactions_clean.parquet
    ├── accounts/
    │   └── accounts_clean.parquet
    ├── merchants/
    │   └── merchants_clean.parquet
    ├── budgets/
    │   └── budgets_clean.parquet
    └── quarantine/
        ├── rejected_transactions.parquet
        └── data_quality_report.csv
```

**Important:** Retain original source values and rejection reasons where
possible. Do not silently discard invalid rows.

------------------------------------------------------------------------

### C. GOLD LAYER --- Business analytics

**Purpose:** Convert clean Silver data into aggregated financial metrics
that can be used by a dashboard or budgeting application.

Use Pandas for grouping, aggregation and joining. Use NumPy for
numerical calculations.

For transaction-spend metrics, use valid successful transactions.
Exclude declined and failed transactions. Make this business rule
consistent across Gold tables.

#### 1. `monthly_category_spend`

Calculate how much each account spends in each category per month.

**Group by:** - Account ID - Year and month - Merchant category

**Calculate:** - Total spending - Transaction count - Average
transaction amount

Pandas: `groupby()`, `agg()` and `sum()`.

#### 2. `budget_utilization`

Compare actual monthly category spending against the customer's budget.

Formula:

``` text
Budget Utilization (%) =
(Actual Category Spend / Monthly Budget) * 100
```

Status rules:

  Utilization   Status
  ------------- --------
  Below 80%     OK
  80% to 100%   WARN
  Above 100%    OVER

Join monthly spending with budgets using account ID and category. Handle
missing or zero budgets separately to avoid division errors.

#### 3. `savings_rate`

Calculate the percentage of monthly income remaining after spending.

``` text
Savings = Monthly Income - Monthly Spend

Savings Rate (%) =
(Savings / Monthly Income) * 100
```

Accounts with missing or zero income should not receive an invented
savings rate. Mark the metric unavailable for those accounts.

#### 4. `spend_forecast`

Forecast future spending using a simple linear trend.

Use NumPy:

``` python
slope, intercept = numpy.polyfit(month_numbers, spending, 1)

forecast = slope * future_month_number + intercept
```

Use monthly aggregated spending as input. Document that this is a basic
trend-based estimate, not a sophisticated forecasting model. If there
are too few historical months, mark the forecast as insufficient data
instead of presenting an unreliable prediction.

#### 5. `category_trend`

Identify how category spending changes month by month.

Calculate: - Monthly spend by category. - Previous month's spend. -
Absolute change. - Percentage change.

Pandas: `groupby()`, `shift()` and `pct_change()`.

#### 6. `channel_mix`

Compare spending through card and UPI.

Calculate: - Total card spending. - Total UPI spending. - Transaction
count by channel. - Percentage share of each channel.

Use Pandas `groupby()` and aggregation.

#### 7. `spend_anomalies`

Identify unusually large or small transactions using the Z-score.

NumPy formula:

``` python
z_score = (amount - numpy.mean(amount)) / numpy.std(amount)
```

Flag a transaction when:

``` text
abs(z_score) > 3
```

Calculate scores within an appropriate comparison group, such as account
and category, where there are enough observations. Handle zero standard
deviation and small sample sizes. A Z-score is a simple statistical
flag, not proof of fraud.

#### Suggested Gold outputs

``` text
data/
└── gold/
    ├── monthly_category_spend.parquet
    ├── budget_utilization.parquet
    ├── savings_rate.parquet
    ├── spend_forecast.parquet
    ├── category_trend.parquet
    ├── channel_mix.parquet
    └── spend_anomalies.parquet
```

------------------------------------------------------------------------

## 5. Where Pandas and NumPy are used

### Pandas

  -----------------------------------------------------------------------
  Function / method                   Project use
  ----------------------------------- -----------------------------------
  `read_csv()`                        Read accounts, budgets and card PSV
                                      files

  `read_json()`                       Read UPI JSONL

  `merge()`                           Join accounts and merchant
                                      reference data

  `concat()`                          Combine card and UPI records

  `to_datetime()`                     Standardize timestamps

  `to_numeric()`                      Convert amounts and budgets

  `drop_duplicates()`                 Identify and remove duplicate
                                      records according to the chosen
                                      rule

  `groupby()`                         Calculate category and monthly
                                      spending

  `agg()`                             Calculate sum, count and average

  `shift()`                           Compare current and previous month

  `pct_change()`                      Calculate percentage trends

  `to_parquet()`                      Store processed datasets
  -----------------------------------------------------------------------

### NumPy

  Function            Project use
  ------------------- -------------------------------------------------
  `numpy.array()`     Work with numerical spending data
  `numpy.mean()`      Calculate average spending
  `numpy.std()`       Calculate spending standard deviation
  `numpy.polyfit()`   Fit a linear spending trend
  `numpy.isnan()`     Check numerical missing values where applicable
  `numpy.where()`     Apply numerical conditions
  `numpy.abs()`       Calculate absolute Z-scores

------------------------------------------------------------------------

## 6. Recommended project folder structure

``` text
p02_expense_tracker/
│
├── data/
│   ├── raw/                    # Original input files
│   ├── bronze/                 # Raw ingested datasets
│   ├── silver/
│   │   ├── transactions/
│   │   ├── accounts/
│   │   ├── merchants/
│   │   ├── budgets/
│   │   └── quarantine/
│   └── gold/                   # Business analytics
│
├── src/
│   ├── bronze.py               # Raw ingestion
│   ├── silver.py               # Cleaning and validation
│   ├── gold.py                 # Financial analytics
│   └── utils.py                # Shared helper functions
│
├── tests/
│   ├── test_bronze.py
│   ├── test_silver.py
│   └── test_gold.py
│
├── run_pipeline.py             # Runs Bronze -> Silver -> Gold
├── requirements.txt
└── README.md
```

You can adjust the folder names to match your existing project. The
important requirement is to keep the three layers logically separate.

------------------------------------------------------------------------

## 7. Pipeline execution order

Your `run_pipeline.py` should orchestrate the layers in this order:

``` text
1. Load configuration and batch ID
          |
          v
2. Run Bronze ingestion
          |
          v
3. Run Silver transformations
          |
          v
4. Run data-quality validation
          |
          v
5. Save clean data and quarantine
          |
          v
6. Run Gold analytics
          |
          v
7. Save Gold tables
          |
          v
8. Print pipeline summary
```

Example pipeline interface:

``` bash
python p02_expense_tracker/run_pipeline.py --sample
```

The pipeline summary should report: - Number of source records read. -
Number of records written to Bronze. - Number of valid transactions
written to Silver. - Number of quarantined records and rejection
reasons. - Number of Gold tables generated. - Batch ID and pipeline
execution status.

------------------------------------------------------------------------

## 8. Testing

Run tests after implementing each layer.

``` bash
pytest p02_expense_tracker -v
```

### Important test cases

**Bronze** - All five input datasets are read. - Source records are
preserved. - Ingestion metadata is added.

**Silver** - Duplicate transaction is detected. - Amount `2,100.00` is
parsed correctly. - `N/A` amount is rejected. - Unknown account and
merchant are rejected. - Invalid UPI timestamp is rejected. - Nested UPI
account and merchant IDs are flattened. - Currency, status and channel
values are standardized. - Missing income and missing merchant category
are flagged.

**Gold** - Monthly category totals are correct. - Budget utilization
uses the correct account and category. - Missing income does not produce
a false savings rate. - Forecast is not produced when historical data is
insufficient. - Channel percentages are calculated correctly. - Z-score
calculation handles zero standard deviation.

------------------------------------------------------------------------

## 9. Definition of project completion

The project is complete when:

-   [ ] All five sample source files are ingested into Bronze.
-   [ ] Original source data is preserved.
-   [ ] Card and UPI transactions have a common schema.
-   [ ] Silver cleaning and validation rules are implemented.
-   [ ] Invalid records are stored in quarantine with reasons.
-   [ ] Clean transactions and reference datasets are saved in Parquet.
-   [ ] All seven Gold analytics tables are generated.
-   [ ] Pandas is used for data processing and aggregation.
-   [ ] NumPy is used for forecasting and statistical analysis.
-   [ ] Tests pass for all three layers.
-   [ ] The pipeline can be executed with one command.

------------------------------------------------------------------------

## 10. Future enhancements

After the core pipeline works, consider:

1.  Recurring-payment and subscription detection.
2.  Merchant fuzzy matching to identify similar merchant names.
3.  Incremental daily ingestion using `_batch_id`.
4.  Historical exchange-rate data for accurate currency conversion.
5.  Data-quality metrics and pipeline monitoring.
6.  A dashboard showing spending, budgets, savings and forecasts.

------------------------------------------------------------------------

## Final project flow

**Raw Banking Data → Bronze Ingestion → Silver Cleaning & Validation →
Gold Financial Analytics → Budgeting Insights**

The key principle of this project is:

-   **Bronze:** What data did we receive?
-   **Silver:** What data is clean, standardized and valid?
-   **Gold:** What useful financial insights can we generate from it?
