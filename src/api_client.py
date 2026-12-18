"""Talks to the Moodle plugin's read-only API (local/bunnyanalytics/api.php)."""
import os

import requests
from dotenv import load_dotenv

load_dotenv()

MOODLE_URL = os.getenv("MOODLE_URL", "http://moodle.test").rstrip("/")
API_TOKEN = os.getenv("API_TOKEN", "")
API_URL = f"{MOODLE_URL}/local/bunnyanalytics/api.php"


class ApiError(Exception):
    """Raised with a message that is safe and clear to show on screen."""


def call(action: str, **params) -> dict:
    """Call one API action (courses, videos, sessions, summary) and return the JSON."""
    if not API_TOKEN:
        raise ApiError("API_TOKEN is missing. Copy .env.example to .env and paste your token.")
    params = {k: v for k, v in params.items() if v is not None}
    params["action"] = action
    try:
        # X-Api-Token is used because Apache on Laragon can drop the Authorization header.
        r = requests.get(API_URL, params=params, headers={"X-Api-Token": API_TOKEN}, timeout=30)
    except requests.exceptions.ConnectionError:
        raise ApiError(f"Cannot reach {MOODLE_URL}. Is Laragon running?")
    except requests.exceptions.Timeout:
        raise ApiError("Moodle took too long to answer.")
    try:
        data = r.json()
    except ValueError:
        raise ApiError(f"Moodle did not return JSON (HTTP {r.status_code}). Check the URL in .env.")
    if r.status_code != 200:
        hints = {
            401: "The token is wrong. Copy it again from the plugin settings.",
            403: "The API is disabled, has no token, or your IP is not allowed.",
        }
        msg = data.get("error", "Unknown error")
        raise ApiError(f"Moodle API error {r.status_code}: {msg} {hints.get(r.status_code, '')}".strip())
    return data
