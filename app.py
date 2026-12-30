import sqlite3
from bs4 import BeautifulSoup

def text_of(card, selector):
    tag = card.select_one(selector)
    return tag.get_text(strip=True) if tag else "Unknown"

with open("sample.html", encoding="utf-8") as f:
    soup = BeautifulSoup(f, "html.parser")

db = sqlite3.connect("events.db")
db.execute("""CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY, title TEXT, date TEXT, mode TEXT)""")
db.execute("""CREATE TABLE IF NOT EXISTS history (
    event_id TEXT, old_value TEXT, new_value TEXT,
    changed_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

for card in soup.select(".event"):
    new = (card["data-id"], text_of(card, "h3"),
           text_of(card, ".date"), text_of(card, ".mode"))
    old = db.execute("SELECT * FROM events WHERE event_id=?",
                     (new[0],)).fetchone()
    if old is None:
        print("NEW:", new)
    elif old != new:
        print("CHANGED:", old, "->", new)
        db.execute("""INSERT INTO history (event_id, old_value, new_value)
            VALUES (?, ?, ?)""", (new[0], str(old), str(new)))
    db.execute("INSERT OR REPLACE INTO events VALUES (?, ?, ?, ?)", new)

db.commit()
import json
from datetime import datetime
rows = db.execute("SELECT * FROM events").fetchall()
checked = datetime.now().strftime("%d %b %Y, %H:%M")
with open("data.js", "w", encoding="utf-8") as f:
    f.write("const events = " + json.dumps(rows) + ";\n")
    f.write("const checked = " + json.dumps(checked) + ";\n")
db.close()
print("Done")