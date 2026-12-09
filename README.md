
# Live Retail Analytics: Multi-State Australian Retail Visibility and Market Benchmarking

A near-real-time reporting project built with **Python, SQL (PostgreSQL) and Power BI (DirectQuery)**, benchmarked against real **ABS 8501.0 Retail Trade** data.

![Dashboard v1](docs/dashboard_v1.png)

*Dashboard v1: snapshot of the live Power BI page (PDF export in [`docs/Dashboard_v1.pdf`](docs/Dashboard_v1.pdf)).*

## Problem statement

Australian retailers operating across multiple time zones lack real-time visibility into hourly store traffic, category margin performance and unauthorised deep discounts. They also struggle to tell whether a regional sales drop reflects internal underperformance or a broader market shift.

This pipeline tracks intraday trading, flags deep-discount pricing errors in SQL, and benchmarks store and category mix against real ABS 8501.0 retail turnover.

## Real data vs synthetic data

| | |
|---|---|
| **Real** | ABS 8501.0 Retail Trade, Australia: Table 1 (turnover by industry) and Table 3 (turnover by state), monthly, Apr 1982 to Jun 2025. |
| **Synthetic** | Every store, product, order and price. The retailer is fictional. No real company data is used. |
| **How they connect** | The order simulator is calibrated to the ABS data (monthly seasonality, state share, category share). The benchmark compares *structure* (mix, seasonality, growth), not dollars, because the ABS files end Jun 2025 and the live data is 2026. |

## Project status

| Piece | Status |
|---|---|
| Python simulator and live feed into PostgreSQL | Done |
| Star schema, 13 reporting views, 14 analyst queries, 11 data-quality checks | Done |
| Power BI dashboard v1 (one page: sales, orders, sales by hour, by store, by category, problem statement) | Done |
| Discount-alert page and ABS benchmark page in Power BI | Not built yet. The SQL views (`vw_discount_alerts`, `vw_benchmark_state_mix`, `vw_benchmark_category_mix`) exist; the report pages are planned. |
| Automatic page refresh | Supported by DirectQuery. See `powerbi/POWERBI_GUIDE.md`. |

**Tested on:** SQLite and PostgreSQL 16. SQL Server and MySQL were not tested.

## Architecture

```
 ABS Table 1 + Table 3 (.xlsx) --> parse / validate --+
                                                      +--> PostgreSQL --> SQL views --+--> Power BI (DirectQuery)
 Order simulator (calibrated to ABS) --> live_stream -+    (dims + facts)  (reporting) +--> Excel daily trading pack
```

## Data model (star schema)

`fact_sales` (one row per order line) joins to `dim_date`, `dim_store`, `dim_product` and `dim_state`. The benchmark side is `abs_turnover_state` and `abs_turnover_industry`, joined through `dim_state`, `dim_industry` and `dim_month`.

Australian specifics are modelled on purpose: GST (1/11th of the GST-inclusive price, with an illustrative GST-free flag for basic foods; check ATO rules), a fiscal year ending 30 June, Thursday late-night trading, store-local time zones (Perth, Adelaide, Darwin and others) and events such as Black Friday, Boxing Day and EOFY.

## Quick start

Python 3.10+.

```bash
pip install -r requirements.txt
```

**A. Try it in 2 minutes (SQLite, no database install)**

```bash
python src/build_database.py         # schema, ABS load, 90 days of history, views, quality checks
python src/live_stream.py            # new orders every 5 s (Ctrl+C to stop)
python src/export_daily_report.py    # writes reports/Daily_Trading_Report_<date>.xlsx
```

**B. For Power BI (PostgreSQL)**

1. Create an empty database called `retail_live`.
2. `pip install psycopg2-binary`
3. Point the project at it, then run the same three commands as above:

```powershell
# Windows PowerShell
$env:RETAIL_DB_URL = "postgresql+psycopg2://postgres:<your-password>@localhost:5432/retail_live"
```

4. In Power BI Desktop choose **Get data > PostgreSQL database**, server `localhost`, database `retail_live`, mode **DirectQuery**. Follow `powerbi/POWERBI_GUIDE.md` for relationships and measures.

Useful switches: `--history-days 120`, `--daily-orders 2000`, `--seed 7` (build); `--interval 2 --speed 300`, `--flash-sale`, `--max-batches 20` (stream). `--speed` only multiplies order *volume* so movement is visible; timestamps are real wall-clock time (Sydney). `--speed 1` is true to life.

## Repository layout

```
data/abs/        ABS 8501.0 Table 1 and Table 3 workbooks
src/             build_database.py  live_stream.py  export_daily_report.py  export_ddl.py
                 simulator.py  abs_parser.py  reference_data.py  db.py  config.py
sql/             00_schema_*.sql            generated DDL (PostgreSQL, SQL Server)
                 01_views.sql               13 reporting views
                 02_analyst_queries.sql     14 reporting queries (LAG, DENSE_RANK, ROW_NUMBER, CTEs, pivots)
                 03_data_quality_checks.sql 11 checks that run on every build
powerbi/         POWERBI_GUIDE.md  measures.dax  wattle_theme.json
docs/            dashboard screenshot and PDF export
reports/         sample Excel trading pack
```

## How the ABS data drives the simulation

| ABS signal | Used for |
|---|---|
| Original / seasonally adjusted ratio by calendar month (last 36 months) | Monthly demand multiplier (December about +25%) |
| State share of turnover (last 12 months) | State attribution of online orders |
| Industry share of turnover (last 12 months) multiplied by a deliberate "tilt" | Category mix, so the retailer visibly over-indexes in clothing and under-indexes in food |

The loader handles two quirks in the ABS files: Northern Territory only starts in Apr 1988, and the Trend series have no values for Mar 2020 to Jun 2022.

## Known limits

- Power BI's seconds-level automatic page refresh is a Desktop feature. The Service enforces a longer minimum (see the guide).
- The data is synthetic, so it says nothing about any real business.
- The DAX measures in `powerbi/measures.dax` were written for this model; test each one in your own report before relying on it.

## Data source and attribution

Market data: Australian Bureau of Statistics, *Retail Trade, Australia* (cat. no. 8501.0), licensed under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Retailer data is simulated by this project.