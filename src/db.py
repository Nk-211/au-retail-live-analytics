"""Database layer.

Schema is defined with SQLAlchemy Core so the same code builds the tables on SQLite,
PostgreSQL and SQL Server. Views / analyst queries live in ../sql as plain SQL.
"""
from __future__ import annotations

import re
import warnings
from datetime import datetime
from pathlib import Path

import config
from sqlalchemy import (BigInteger, Column, Date, DateTime, ForeignKey, Index, Integer,
                        MetaData, Numeric, SmallInteger, String, Table, create_engine, text)
from sqlalchemy.exc import SAWarning

warnings.filterwarnings("ignore", category=SAWarning)

metadata = MetaData()

# ---------------------------------------------------------------- dimensions
dim_state = Table(
    "dim_state", metadata,
    Column("state_code", String(3), primary_key=True),
    Column("state_name", String(60), nullable=False),
    Column("abs_state_name", String(60), nullable=False),
    Column("tz_name", String(40), nullable=False),
    Column("is_total", SmallInteger, nullable=False, default=0),
)

dim_industry = Table(
    "dim_industry", metadata,
    Column("industry_key", String(10), primary_key=True),
    Column("abs_industry_name", String(80), nullable=False),
    Column("in_scope", SmallInteger, nullable=False),   # 1 = our retailer sells in this ABS group
    Column("is_total", SmallInteger, nullable=False, default=0),
)

dim_month = Table(
    "dim_month", metadata,
    Column("month_start", Date, primary_key=True),
    Column("cal_year", Integer, nullable=False),
    Column("cal_month", Integer, nullable=False),
    Column("month_name", String(12), nullable=False),
    Column("fiscal_year", Integer, nullable=False),      # Australian FY ends 30 June
)

dim_date = Table(
    "dim_date", metadata,
    Column("date_key", Integer, primary_key=True),       # yyyymmdd
    Column("full_date", Date, nullable=False),
    Column("month_start", Date, ForeignKey("dim_month.month_start"), nullable=False),
    Column("cal_year", Integer, nullable=False),
    Column("cal_month", Integer, nullable=False),
    Column("month_name", String(12), nullable=False),
    Column("quarter", Integer, nullable=False),
    Column("day_of_week_num", Integer, nullable=False),  # 1 = Monday
    Column("day_name", String(12), nullable=False),
    Column("is_weekend", SmallInteger, nullable=False),
    Column("fiscal_year", Integer, nullable=False),
    Column("fiscal_quarter", Integer, nullable=False),
    Column("event_name", String(40)),
)

dim_store = Table(
    "dim_store", metadata,
    Column("store_id", String(10), primary_key=True),
    Column("store_name", String(60), nullable=False),
    Column("state_code", String(3), ForeignKey("dim_state.state_code"), nullable=False),
    Column("city", String(40), nullable=False),
    Column("store_format", String(20), nullable=False),
    Column("store_weight", Numeric(6, 2), nullable=False),
)

dim_product = Table(
    "dim_product", metadata,
    Column("product_id", String(10), primary_key=True),
    Column("sku", String(20), nullable=False),
    Column("product_name", String(80), nullable=False),
    Column("category", String(40), nullable=False),
    Column("industry_key", String(10), ForeignKey("dim_industry.industry_key"), nullable=False),
    Column("brand", String(40), nullable=False),
    Column("unit_price_inc_gst", Numeric(10, 2), nullable=False),
    Column("unit_cost_ex_gst", Numeric(10, 2), nullable=False),
    Column("gst_applicable", SmallInteger, nullable=False),
)

# ---------------------------------------------------------------- facts
fact_sales = Table(
    "fact_sales", metadata,
    Column("sale_id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True),
    Column("order_id", BigInteger, nullable=False),
    Column("sale_ts", DateTime, nullable=False),          # head-office time (Australia/Sydney)
    Column("sale_minute", DateTime, nullable=False),      # sale_ts truncated to the minute
    Column("sale_date", Date, nullable=False),
    Column("date_key", Integer, ForeignKey("dim_date.date_key"), nullable=False),
    Column("sale_hour", SmallInteger, nullable=False),    # hour in head-office time
    Column("local_hour", SmallInteger, nullable=False),   # hour in the store's own time zone
    Column("store_id", String(10), ForeignKey("dim_store.store_id"), nullable=False),
    Column("sales_state_code", String(3), ForeignKey("dim_state.state_code"), nullable=False),
    Column("product_id", String(10), ForeignKey("dim_product.product_id"), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("unit_price", Numeric(10, 2), nullable=False),         # GST inclusive
    Column("discount_pct", Numeric(5, 2), nullable=False),
    Column("discount_amount", Numeric(12, 2), nullable=False),
    Column("line_total_inc_gst", Numeric(12, 2), nullable=False),
    Column("gst_amount", Numeric(12, 2), nullable=False),
    Column("revenue_ex_gst", Numeric(12, 2), nullable=False),
    Column("cost_amount", Numeric(12, 2), nullable=False),
    Column("payment_method", String(30), nullable=False),
    Column("channel", String(20), nullable=False),
    Column("loyalty_member", SmallInteger, nullable=False),
)
Index("ix_fact_sales_date", fact_sales.c.date_key)
Index("ix_fact_sales_ts", fact_sales.c.sale_ts)
Index("ix_fact_sales_store", fact_sales.c.store_id)
Index("ix_fact_sales_product", fact_sales.c.product_id)
Index("ix_fact_sales_order", fact_sales.c.order_id)

abs_turnover_state = Table(
    "abs_turnover_state", metadata,
    Column("series_id", String(20), primary_key=True),
    Column("month_start", Date, ForeignKey("dim_month.month_start"), primary_key=True),
    Column("series_type", String(25), nullable=False),    # Original / Seasonally Adjusted / Trend
    Column("state_code", String(3), ForeignKey("dim_state.state_code"), nullable=False),
    Column("turnover_m", Numeric(14, 1), nullable=False),  # $ millions
)

abs_turnover_industry = Table(
    "abs_turnover_industry", metadata,
    Column("series_id", String(20), primary_key=True),
    Column("month_start", Date, ForeignKey("dim_month.month_start"), primary_key=True),
    Column("series_type", String(25), nullable=False),
    Column("industry_key", String(10), ForeignKey("dim_industry.industry_key"), nullable=False),
    Column("turnover_m", Numeric(14, 1), nullable=False),
)

etl_run_log = Table(
    "etl_run_log", metadata,
    Column("run_id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True),
    Column("run_type", String(20), nullable=False),
    Column("started_at", DateTime, nullable=False),
    Column("finished_at", DateTime),
    Column("status", String(12), nullable=False),
    Column("rows_loaded", Integer),
    Column("rows_rejected", Integer),
    Column("notes", String(500)),
)


# ---------------------------------------------------------------- helpers
def get_engine(url: str | None = None):
    url = url or config.DB_URL
    kwargs = {}
    if url.startswith("mssql"):
        kwargs["fast_executemany"] = True
    return create_engine(url, **kwargs)


def split_sql(text_: str) -> list[str]:
    """Split a .sql file into single statements (drops -- comments)."""
    lines = [ln for ln in text_.splitlines() if not ln.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def run_sql_file(engine, path: Path) -> int:
    stmts = split_sql(Path(path).read_text(encoding="utf-8"))
    with engine.begin() as conn:
        for s in stmts:
            conn.execute(text(s))
    return len(stmts)


def drop_views(engine) -> None:
    views_file = config.SQL_DIR / "01_views.sql"
    if not views_file.exists():
        return
    names = re.findall(r"CREATE VIEW\s+(\w+)", views_file.read_text(encoding="utf-8"), flags=re.I)
    with engine.begin() as conn:
        for n in reversed(names):
            conn.execute(text(f"DROP VIEW IF EXISTS {n}"))


def create_schema(engine) -> None:
    drop_views(engine)
    metadata.drop_all(engine)
    metadata.create_all(engine)


def run_checks(engine, path: Path) -> list[tuple[str, int]]:
    """Run sql/03_data_quality_checks.sql. Each block starts with '-- CHECK: name' and
    returns rows ONLY when something is wrong. Returns (name, problem_row_count)."""
    blocks, name, buf = [], None, []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if ln.startswith("-- CHECK:"):
            if name:
                blocks.append((name, "\n".join(buf)))
            name, buf = ln.replace("-- CHECK:", "").strip(), []
        elif name and not ln.strip().startswith("--"):
            buf.append(ln)
    if name:
        blocks.append((name, "\n".join(buf)))
    results = []
    with engine.connect() as conn:
        for nm, sql in blocks:
            sql = sql.strip().rstrip(";")
            n = conn.execute(text(f"SELECT COUNT(*) FROM ({sql}) q")).scalar()
            results.append((nm, int(n)))
    return results


def log_run(engine, run_type, started, status, loaded=None, rejected=None, notes=None) -> None:
    with engine.begin() as conn:
        conn.execute(etl_run_log.insert(), [{
            "run_type": run_type, "started_at": started, "finished_at": datetime.now(),
            "status": status, "rows_loaded": loaded, "rows_rejected": rejected,
            "notes": (notes or "")[:500],
        }])