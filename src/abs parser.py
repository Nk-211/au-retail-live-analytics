"""Parse ABS 8501.0 'Time Series Workbook' files (Data1 sheet) into tidy long format.

Layout of Data1: row 0 = series description, then Unit / Series Type / Data Type / Frequency /
Collection Month / Series Start / Series End / No. Obs / Series ID, then one row per month.
Descriptions look like  'Turnover ;  New South Wales ;  Total (Industry) ;'
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def parse_abs_workbook(path: Path) -> tuple[pd.DataFrame, dict]:
    raw = pd.read_excel(path, sheet_name="Data1", header=None)
    labels = raw.iloc[:, 0].astype(str)
    try:
        r_type = labels[labels == "Series Type"].index[0]
        r_id = labels[labels == "Series ID"].index[0]
    except IndexError as e:
        raise ValueError(f"{Path(path).name}: not an ABS time-series workbook "
                         f"(no 'Series Type' / 'Series ID' rows in Data1)") from e

    desc = raw.iloc[0, 1:].astype(str)
    stype = raw.iloc[r_type, 1:].astype(str)
    sid = raw.iloc[r_id, 1:].astype(str)

    body = raw.iloc[r_id + 1:].copy()
    body.iloc[:, 0] = pd.to_datetime(body.iloc[:, 0], errors="coerce")
    bad_dates = int(body.iloc[:, 0].isna().sum())
    body = body.dropna(subset=[0])

    parts = desc.map(lambda s: [p.strip() for p in s.split(";") if p.strip()])
    meta = pd.DataFrame({
        "col": desc.index,
        "series_id": sid.values,
        "series_type": stype.values,
        "state_name": parts.map(lambda p: p[1] if len(p) > 1 else None).values,
        "industry_name": parts.map(lambda p: p[2] if len(p) > 2 else None).values,
    })

    values = body.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
    values.columns = desc.index
    values.insert(0, "month_start", body.iloc[:, 0].values)
    long = values.melt(id_vars="month_start", var_name="col", value_name="turnover_m")
    n_total = len(long)
    long = long.dropna(subset=["turnover_m"])
    long = long.merge(meta, on="col").drop(columns="col")
    long["month_start"] = pd.to_datetime(long["month_start"]).dt.date

    stats = {"file": Path(path).name, "series": len(meta), "months": len(body),
             "first_month": min(long["month_start"]), "last_month": max(long["month_start"]),
             "rows": len(long), "rejected_blank_values": n_total - len(long),
             "rejected_bad_dates": bad_dates}
    return long, stats