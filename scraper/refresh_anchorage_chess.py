#!/usr/bin/env python3
"""Build anchorage-chess.ics from the ACF Anchorage clubs page (standard library only)."""
import re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://www.alaskachessfederation.org/clubs/anchorage"
TZ = ZoneInfo("America/Anchorage")
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
MONTHS = "January February March April May June July August September October November December".split()
BLOCKS = {"p", "li", "ul", "div", "h1", "h2", "h3", "br", "section"}
TIME = r"(\d{1,2})(?::(\d\d))?\s*([ap]m)?\s*[-–—]\s*(\d{1,2})(?::(\d\d))?\s*([ap]m)"
ENTRY = re.compile(rf"^(.+?):\s*{TIME}\s*(?:\(([^)]*)\))?\s*at\s+(.+?\))(.*)$", re.I)

class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"): self.skip += 1
        if tag in BLOCKS: self.out.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style"): self.skip -= 1
        if tag in BLOCKS: self.out.append("\n")
    def handle_data(self, data):
        if not self.skip: self.out.append(data.replace("\n", " "))

def months(season):
    if not season: return set(range(1, 13))
    if "summers off" in season.lower(): return set(range(1, 13)) - {6, 7, 8}
    found = re.findall("|".join(MONTHS), season, re.I)
    if len(found) != 2: raise ValueError(f"unknown season: {season}")
    a, b = (MONTHS.index(m.title()) + 1 for m in found)
    return {(a - 1 + i) % 12 + 1 for i in range((b - a) % 12 + 1)}

def clock(h, m, ap):
    return int(h) % 12 + (12 if ap.lower() == "pm" else 0), int(m or 0)

def parse(page):
    parser = Text()
    parser.feed(page)
    day, clubs = None, []
    for line in "".join(parser.out).splitlines():
        line = " ".join(line.split())
        if line in DAYS:
            day = DAYS.index(line)
        elif line == "Tournaments":
            day = None
        elif day is not None and re.search(TIME, line, re.I):
            m = ENTRY.match(line)
            if not m: raise ValueError(f"could not read listing: {line}")
            name, h1, m1, ap1, h2, m2, ap2, season, place, notes = m.groups()
            if not ap1:
                ap1 = ap2 if int(h1) % 12 <= int(h2) % 12 else "am"
            clubs.append((day, name, clock(h1, m1, ap1), clock(h2, m2, ap2),
                          months(season), place, notes.strip(" -.")))
    if not clubs: raise ValueError("no club listings found")
    return clubs

def esc(s):
    return s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")

def build(clubs, now):
    utc = lambda d: d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//anchorage-chess//EN",
             "X-WR-CALNAME:Anchorage Chess Clubs"]
    count = 0
    for offset in range(180):
        date = now.date() + timedelta(days=offset)
        for day, name, start, end, active, place, notes in clubs:
            if date.weekday() != day or date.month not in active: continue
            at = lambda t: datetime(date.year, date.month, date.day, *t, tzinfo=TZ)
            slug = re.sub(r"\W+", "-", name.lower())
            lines += ["BEGIN:VEVENT", f"UID:{slug}-{date:%Y%m%d}@anchorage-chess",
                      f"DTSTAMP:{utc(now)}", f"DTSTART:{utc(at(start))}", f"DTEND:{utc(at(end))}",
                      f"SUMMARY:{esc(name)}", f"LOCATION:{esc(place)}",
                      f"DESCRIPTION:{esc(notes)}", f"URL:{URL}", "END:VEVENT"]
            count += 1
    return "\r\n".join(lines + ["END:VCALENDAR", ""]), count

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "anchorage-chess.ics")
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (calendar refresh)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        page = response.read().decode("utf-8", "replace")
    ics, count = build(parse(page), datetime.now(TZ))
    out.write_bytes(ics.encode())
    print(f"Wrote {count} events to {out}")
