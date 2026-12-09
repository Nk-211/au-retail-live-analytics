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