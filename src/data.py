"""Loads the local SQLite data into pandas, ready for charts."""
import hashlib
import os

import pandas as pd

TZ = "Asia/Jakarta"


def to_local(series: pd.Series) -> pd.Series:
    """Unix seconds (UTC) -> Jakarta time."""
    return pd.to_datetime(series, unit="s", utc=True).dt.tz_convert(TZ)


def anon_id(student_id: str) -> str:
    salt = os.getenv("ANON_SALT", "")
    return "S-" + hashlib.sha256((salt + str(student_id)).encode()).hexdigest()[:6]


def load(con) -> dict[str, pd.DataFrame]:
    d = {t: pd.read_sql(f"SELECT * FROM {t}", con) for t in ["courses", "videos", "sessions"]}
    s = d["sessions"]
    if not s.empty:
        s["studentid"] = s["studentid"].astype(str)
        s["start_dt"] = to_local(s["start"])
        s["date"] = s["start_dt"].dt.tz_localize(None).dt.normalize()
        s["week"] = s["start_dt"].dt.tz_localize(None).dt.to_period("W").dt.start_time
        s["weekday"] = s["start_dt"].dt.day_name()
        s["hour"] = s["start_dt"].dt.hour
        s["minutes"] = s["timewatched"] / 60
    return d


def label_students(df: pd.DataFrame, anonymise: bool) -> pd.DataFrame:
    """Add a 'student' column. With anonymise on: a code like S-1a2b3c, and no names at all."""
    df = df.copy()
    if df.empty:
        df["student"] = pd.Series(dtype=str)
        return df
    if anonymise:
        df["student"] = df["studentid"].map(anon_id)
        df = df.drop(columns=["studentname"], errors="ignore")
    else:
        df["student"] = df["studentname"].fillna("") + " (" + df["studentid"].astype(str) + ")"
    return df
