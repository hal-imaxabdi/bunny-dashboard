"""Copies data from the Moodle API into a local SQLite file (data/bunny.db).

Sessions are fetched with `sinceid`, so each refresh only downloads NEW sessions.
(Totals per period come from src/summary.py, which asks Moodle directly.)
"""
import sqlite3
import time
from pathlib import Path

from . import api_client

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "bunny.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS courses (id INTEGER PRIMARY KEY, shortname TEXT, fullname TEXT,
    students INTEGER, sessions INTEGER, lastviewed INTEGER);
CREATE TABLE IF NOT EXISTS videos (videoid TEXT PRIMARY KEY, title TEXT, length INTEGER);
CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY, courseid INTEGER, studentid TEXT,
    studentname TEXT, videoid TEXT, title TEXT, start INTEGER, "end" INTEGER, timewatched INTEGER,
    coverage REAL, pauses INTEGER, rewinds INTEGER, replays INTEGER, endedbecause TEXT);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    return con


def last_sync_time(con) -> int:
    row = con.execute("SELECT value FROM meta WHERE key='last_sync'").fetchone()
    return int(row[0]) if row else 0


def source_changed(con) -> bool:
    """True when the local copy was made from a different Moodle address."""
    row = con.execute("SELECT value FROM meta WHERE key='source_url'").fetchone()
    return not row or row[0] != api_client.MOODLE_URL


def _upsert(con, table: str, rows: list[dict], columns: list[str]):
    if not rows:
        return
    cols = ", ".join(f'"{c}"' for c in columns)
    marks = ", ".join("?" for _ in columns)
    con.executemany(f"INSERT OR REPLACE INTO {table} ({cols}) VALUES ({marks})",
                    [[r.get(c) for c in columns] for r in rows])


def sync_all(con) -> dict:
    """Run a full refresh. Returns counts for display."""
    result = {"new_sessions": 0, "courses": 0}

    # If the Moodle address changed (or the copy is from an older version), the local copy may
    # belong to another site: start fresh so two sites are never mixed.
    if source_changed(con):
        for table in ("courses", "videos", "sessions"):
            con.execute(f"DELETE FROM {table}")

    courses = api_client.call("courses")["courses"]
    con.execute("DELETE FROM courses")
    _upsert(con, "courses", courses, ["id", "shortname", "fullname", "students", "sessions", "lastviewed"])
    result["courses"] = len(courses)

    videos = api_client.call("videos")["videos"]
    _upsert(con, "videos", videos, ["videoid", "title", "length"])

    # New sessions only: start after the highest id we already have.
    sinceid = con.execute("SELECT COALESCE(MAX(id), 0) FROM sessions").fetchone()[0]
    cols = ["id", "courseid", "studentid", "studentname", "videoid", "title", "start", "end",
            "timewatched", "coverage", "pauses", "rewinds", "replays", "endedbecause"]
    while True:
        page = api_client.call("sessions", sinceid=sinceid, perpage=500)
        _upsert(con, "sessions", page["sessions"], cols)
        result["new_sessions"] += page["count"]
        sinceid = page["nextsinceid"]
        if not page["more"]:
            break

    con.execute("INSERT OR REPLACE INTO meta VALUES ('last_sync', ?)", (str(int(time.time())),))
    con.execute("INSERT OR REPLACE INTO meta VALUES ('source_url', ?)", (api_client.MOODLE_URL,))
    con.commit()
    return result
