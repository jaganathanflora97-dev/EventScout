import json
import ast
import sqlite3
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from bs4 import BeautifulSoup

URL = "https://fossunited.org/events/timeline/rss"
ATOM = "{http://www.w3.org/2005/Atom}"

def download():
    req = urllib.request.Request(URL, headers={"User-Agent": "EventScout student project"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except OSError as e:
            print("Failed:", e)
            time.sleep(5 * (attempt + 1))
    raise SystemExit("Site not reachable. Old data kept.")

def field(lines, name):
    for i, line in enumerate(lines):
        if line.startswith(name + ":"):
            value = line[len(name) + 1:].strip()
            if value:
                return value
            if i + 1 < len(lines):
                return lines[i + 1]
    return "Unknown"

root = ET.fromstring(download().strip())
items = root.findall(ATOM + "entry")
if not items:
    raise SystemExit("No events found. Old data kept.")

db = sqlite3.connect("events.db")
db.execute("""CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY, title TEXT, date TEXT, mode TEXT)""")
db.execute("""CREATE TABLE IF NOT EXISTS history (
    event_id TEXT, old_value TEXT, new_value TEXT,
    changed_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

# add the new columns once
have = [row[1] for row in db.execute("PRAGMA table_info(events)")]
for col in ("end_at", "organizer", "category", "source_id",
            "city", "timezone", "registration_url", "delivery"):
    if col not in have:
        db.execute(f"ALTER TABLE events ADD COLUMN {col} TEXT")

for item in items:
    tag = item.find(ATOM + "link")
    link = tag.get("href") if tag is not None else item.findtext(ATOM + "id")
    if not link:
        print("Skipped one event without link")
        continue
    html = item.findtext(ATOM + "content") or ""
    lines = BeautifulSoup(html, "html.parser").get_text("\n", strip=True).split("\n")
    new = (link.strip(), (item.findtext(ATOM + "title") or "Unknown").strip(),
           field(lines, "Start"), field(lines, "Location"),
           field(lines, "End"), field(lines, "Chapter"), field(lines, "Type"))
    old = db.execute("SELECT * FROM events WHERE event_id=?", (new[0],)).fetchone()
    if old is None:
        print("NEW:", new[1], "|", new[2], "|", new[3])
    elif old[:7] != new:
        print("CHANGED:", new[1])
        db.execute("INSERT INTO history (event_id, old_value, new_value) VALUES (?, ?, ?)",
                   (new[0], str(old[:7]), str(new)))
    db.execute("""INSERT INTO events
        (event_id, title, date, mode, end_at, organizer, category)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(event_id) DO UPDATE SET
        title=excluded.title, date=excluded.date, mode=excluded.mode,
        end_at=excluded.end_at, organizer=excluded.organizer,
        category=excluded.category""", new)

    place = new[3]
    cities = ["Mangalore", "Tumkur", "Noida", "Delhi", "Chennai", "Madurai", "Bengaluru"]
    delivery = "Online" if "online" in place.lower() else "Unknown" if place in ("TBA", "Unknown") else "Offline"
    city = next((c for c in cities if c.lower() in place.lower()), "Unknown")
    db.execute("""UPDATE events SET source_id=?, city=?, timezone=?,
        registration_url=?, delivery=? WHERE event_id=?""",
        ("fossunited", city, "Asia/Kolkata", new[0], delivery, new[0]))
db.commit()

rows = db.execute("SELECT * FROM events WHERE event_id LIKE 'http%'").fetchall()

# hide duplicate events: same name and same date
seen = set()
unique = []
for row in rows:
    name = "".join(ch for ch in row[1].split("|")[0].lower() if ch.isalnum())
    day = row[2].split(",")[0].lstrip("0")
    if (name, day) in seen:
        print("DUPLICATE hidden:", row[1])
        continue
    seen.add((name, day))
    unique.append(row)
rows = unique

checked = datetime.now().strftime("%d %b %Y, %H:%M")
with open("data.js", "w", encoding="utf-8") as f:
    f.write("const events = " + json.dumps(rows) + ";\n")
    f.write("const checked = " + json.dumps(checked) + ";\n")
    changes = []
    for new_value, changed_at in db.execute("SELECT new_value, changed_at FROM history ORDER BY changed_at DESC LIMIT 5"):
        changes.append([ast.literal_eval(new_value)[1], changed_at])
    f.write("const changes = " + json.dumps(changes) + ";\n")
db.close()
print("Done:", len(items), "events")