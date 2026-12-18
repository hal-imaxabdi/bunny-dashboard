"""Fake Moodle API for testing the dashboard without Moodle.  Run: python tools/mock_moodle.py
Then set MOODLE_URL=http://localhost:8099 and API_TOKEN=test in .env (the mock path is /local/bunnyanalytics/api.php)."""
import json
import random
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

random.seed(1)
NOW = int(time.time())
COURSES = [{"id": 2, "shortname": "FAC102", "fullname": "Fundamentals", "students": 14},
           {"id": 3, "shortname": "MATH101", "fullname": "Discrete Math", "students": 20}]
VIDEOS = [{"videoid": f"{i:08x}-0000-4000-8000-{i:012x}", "title": f"Session {i:02d}", "length": 1200 + i * 60,
           "course": 2 if i <= 4 else 3} for i in range(1, 9)]
SESSIONS = []
for n in range(1, 301):
    v = random.choice(VIDEOS)
    start = NOW - random.randint(0, 20 * 86400)
    cov = min(100, random.betavariate(2, 1.5) * 100 * (1 - v["course"] * 0.05))
    SESSIONS.append({"id": n, "courseid": v["course"], "studentid": f"S{random.randint(1, 14 if v['course'] == 2 else 20):03d}",
                     "studentname": "Student", "videoid": v["videoid"], "title": v["title"], "start": start,
                     "end": start + 600, "timewatched": int(cov / 100 * v["length"]), "coverage": round(cov, 1),
                     "pauses": random.randint(0, 5), "rewinds": random.randint(0, 3), "replays": 0,
                     "endedbecause": "closed"})
for s in SESSIONS:
    s["studentname"] = "Student " + s["studentid"][1:]


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        if self.headers.get("X-Api-Token") != "test":
            return self.send(401, {"error": "Invalid or missing token.", "code": 401})
        a = q.get("action")
        if a == "courses":
            out = {"courses": [dict(c, sessions=sum(s["courseid"] == c["id"] for s in SESSIONS), lastviewed=NOW) for c in COURSES]}
        elif a == "videos":
            out = {"videos": VIDEOS}
        elif a == "sessions":
            since, per = int(q.get("sinceid", 0)), int(q.get("perpage", 100))
            rows = [s for s in SESSIONS if s["id"] > since][:per]
            out = {"count": len(rows), "sessions": rows, "nextsinceid": rows[-1]["id"] if rows else since,
                   "more": len(rows) == per}
        elif a == "summary":
            cid = int(q["courseid"])
            c = next(c for c in COURSES if c["id"] == cid)
            vids, studs = [], {}
            for v in [v for v in VIDEOS if v["course"] == cid]:
                rows = [s for s in SESSIONS if s["videoid"] == v["videoid"]]
                by = {}
                for s in rows:
                    by[s["studentid"]] = min(100, by.get(s["studentid"], 0) + s["coverage"])
                vids.append({"videoid": v["videoid"], "title": v["title"], "studentsstarted": len(by),
                             "studentscompleted": sum(x >= 90 for x in by.values()),
                             "averagecoverage": round(sum(by.values()) / max(len(by), 1), 1),
                             "averagetimewatched": 900, "lastviewed": NOW})
            for s in [s for s in SESSIONS if s["courseid"] == cid]:
                st = studs.setdefault(s["studentid"], {"studentid": s["studentid"], "studentname": s["studentname"],
                                                       "videosstarted": 2, "videoscompleted": 1, "totaltimewatched": 0,
                                                       "sessions": 0, "lastviewed": NOW})
                st["totaltimewatched"] += s["timewatched"]
                st["sessions"] += 1
            out = {"enrolled": c["students"], "videos": vids, "students": list(studs.values())}
        else:
            return self.send(400, {"error": "Unknown action.", "code": 400})
        self.send(200, out)

    def send(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Mock Moodle API on http://localhost:8099")
    HTTPServer(("localhost", 8099), H).serve_forever()
