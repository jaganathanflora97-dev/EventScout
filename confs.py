import json
import sqlite3
import urllib.request
from datetime import date, datetime

BASE = "https://raw.githubusercontent.com/tech-conferences/conference-data/main/conferences/2027/"
TOPICS = ["general", "python", "javascript", "data", "devops", "security"]

def nice(day):
    return datetime.strptime(day, "%Y-%m-%d").strftime("%d %B %Y, 12:00 AM")

db = sqlite3.connect("events.db")
seen = set()
for topic in TOPICS:
    try:
        req = urllib.request.Request(BASE + topic + ".json", headers={"User-Agent": "EventScout student project"})
        with urllib.request.urlopen(req, timeout=20) as r:
            items = json.load(r)
    except (OSError, ValueError) as e:
        print("Failed:", topic, e)
        continue
    for c in items:
        india = c.get("country") == "India"
        online = c.get("online", False)
        url = c.get("url")
        start = c.get("startDate")
        if len(seen) >= 5 or url in seen or not (india or online):
            continue
        if not (c.get("name") and url and start):
            continue
        end = c.get("endDate") or start
        if end < date.today().isoformat():
            continue
        city = c.get("city") or "Unknown"
        mode = city + ", India" if india else "Online"
        db.execute("""INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(event_id) DO UPDATE SET
            title=excluded.title, date=excluded.date, mode=excluded.mode, end_at=excluded.end_at
            WHERE events.source_id='confstech'""",
            (url, c["name"], nice(start), mode, nice(end), "Unknown", topic,
             "confstech", city, "Unknown", url, "Online" if online else "Offline"))
        seen.add(url)
        print(c["name"], "|", start, "|", mode)
db.commit()
db.close()
print("Done:", len(seen), "events")