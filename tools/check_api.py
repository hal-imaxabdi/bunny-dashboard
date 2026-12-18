"""Quick connection test. Run from the project folder:  python tools/check_api.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import api_client

print("Calling:", api_client.API_URL)
try:
    data = api_client.call("courses")
    print("OK:", len(data["courses"]), "courses")
    for c in data["courses"]:
        print(" ", c["id"], c["shortname"], "- sessions:", c.get("sessions"))
except api_client.ApiError as e:
    print("PROBLEM:", e)
    