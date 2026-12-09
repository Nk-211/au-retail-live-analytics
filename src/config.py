"""Project settings. Override any of them with environment variables - no code edits needed."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
REPORT_DIR = ROOT / "reports"

# --- Your two ABS 8501.0 workbooks (replace with newer releases any time) -------------
ABS_INDUSTRY_FILE = ROOT / "data" / "abs" / "ABS_8501_Table1_Turnover_By_Industry.xlsx"
ABS_STATE_FILE = ROOT / "data" / "abs" / "ABS_8501_Table3_Turnover_By_State.xlsx"

# --- Database ---------------------------------------------------------------------------
# Default = SQLite file (zero setup, good for testing).
# For Power BI DirectQuery + auto page refresh use SQL Server or PostgreSQL, e.g.:
#   SQL Server : mssql+pyodbc://@localhost\SQLEXPRESS/retail_live?driver=ODBC+Driver+18+for+SQL+Server&trusted_connection=yes&TrustServerCertificate=yes
#   PostgreSQL : postgresql+psycopg2://postgres:YOURPASSWORD@localhost:5432/retail_live
DB_URL = os.getenv("RETAIL_DB_URL", f"sqlite:///{(ROOT / 'retail_live.db').as_posix()}")

# --- Simulation -------------------------------------------------------------------------
HEAD_OFFICE_TZ = "Australia/Sydney"      # all sale_ts values are stored in head-office time
HISTORY_DAYS = int(os.getenv("HISTORY_DAYS", "90"))
DAILY_NETWORK_ORDERS = int(os.getenv("DAILY_NETWORK_ORDERS", "1100"))  # average trading day, all stores
SEED = int(os.getenv("SEED", "42"))