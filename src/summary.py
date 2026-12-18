"""Totals per course for a chosen period, straight from the Moodle API (action=summary).

Moodle combines each student's sessions and counts every part of a video once, so these
numbers are exact. They cannot be rebuilt from single sessions, which is why we ask Moodle.
"""
import pandas as pd

from . import api_client

VIDEO_COLS = ["courseid", "videoid", "title", "studentsstarted", "studentscompleted",
              "averagecoverage", "averagetimewatched", "lastviewed", "enrolled"]
STUDENT_COLS = ["courseid", "studentid", "studentname", "videosstarted", "videoscompleted",
                "totaltimewatched", "sessions", "lastviewed"]


def fetch(courseids, start_ts=None, end_ts=None) -> dict:
    """Return {'videos', 'students', 'enrolled'} as DataFrames. No dates = all time."""
    videos, students, enrolled = [], [], []
    for cid in courseids:
        # "from" is a Python keyword, so it is passed through a dict.
        r = api_client.call("summary", courseid=cid, **{"from": start_ts, "to": end_ts})
        n = r.get("enrolled", 0)
        enrolled.append({"courseid": cid, "enrolled": n})
        for v in r.get("videos", []):
            videos.append({**v, "courseid": cid, "enrolled": n})
        for person in r.get("students", []):
            students.append({**person, "courseid": cid})
    out = {
        "videos": pd.DataFrame(videos, columns=VIDEO_COLS),
        "students": pd.DataFrame(students, columns=STUDENT_COLS),
        "enrolled": pd.DataFrame(enrolled, columns=["courseid", "enrolled"]),
    }
    out["students"]["studentid"] = out["students"]["studentid"].astype(str)
    return out
