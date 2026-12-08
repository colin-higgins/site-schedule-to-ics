#!/usr/bin/env python3
"""Rebuild chess-club.ics from the Goblin Bros event page (standard library only)."""
import html, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://goblinbros.com/events/chess-club/"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "chess-club.ics")
TZ = ZoneInfo("America/Los_Angeles")
DURATION = timedelta(hours=4)  # the page lists only start times for future dates
MONTHS = "January February March April May June July August September October November December".split()

def parse(page, now):
    page = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    parts = re.split(r"(?i)Future Event Times in this Repeating Event Series", text)
    if len(parts) < 2:
        raise ValueError("series heading not found")
    section = parts[1].split("Get Directions")[0]
    pattern = rf"(\d{{1,2}})\s*({'|'.join(MONTHS)})\s*(20\d\d)?\s*(\d{{1,2}}):(\d\d)\s*([ap]m)"
    starts = set()
    for day, month, year, hour, minute, ap in re.findall(pattern, section, re.I):
        start = datetime(int(year or now.year), MONTHS.index(month.title()) + 1, int(day),
                         int(hour) % 12 + (12 if ap.lower() == "pm" else 0), int(minute), tzinfo=TZ)
        if not year and start < now - timedelta(days=60):
            start = start.replace(year=start.year + 1)
        starts.add(start)
    if not starts:
        raise ValueError("no dates found")
    return sorted(starts)

def build(starts, now):
    utc = lambda d: d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//chess-club-refresh//EN",
             "X-WR-CALNAME:Goblin Bros Chess Club"]
    for s in starts:
        lines += ["BEGIN:VEVENT", f"UID:chess-{s:%Y%m%d}@goblinbros.com", f"DTSTAMP:{utc(now)}",
                  f"DTSTART:{utc(s)}", f"DTEND:{utc(s + DURATION)}", "SUMMARY:Chess Club",
                  "LOCATION:Goblin Bros Santa Rosa\\, 129 4th St\\, Santa Rosa\\, CA",
                  f"URL:{URL}", "END:VEVENT"]
    return "\r\n".join(lines + ["END:VCALENDAR", ""])

if __name__ == "__main__":
    now = datetime.now(TZ)
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (calendar refresh)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        page = response.read().decode("utf-8", "replace")
    starts = parse(page, now)  # raises before the old file is touched
    OUT.write_bytes(build(starts, now).encode())
    print(f"Wrote {len(starts)} events to {OUT}")
