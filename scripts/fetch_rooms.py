"""Count study rooms free right now and save them to rooms.json for the page.

The booking systems (LibCal) don't let other websites read their availability from the
browser, so a GitHub Actions job runs this every ~15 minutes and publishes the result
next to index.html.

In LibCal's availability grid, a 15-minute slot with no className is free;
"s-lc-eq-checkout" means booked and "s-lc-eq-r-unavailable" means not bookable.
"""
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")

# library id on the page -> (booking host, lid, gid, booking page slug)
SPACES = {
    "butler": ("seats.library.columbia.edu", 14585, 30395, "butler-group-study"),
    "lehman": ("seats.library.columbia.edu", 14594, 30397, "lehman-group-study"),
    "sel": ("seats.library.columbia.edu", 14595, 30398, "science-engineering-group-study"),
    "business": ("seats.library.columbia.edu", 14596, 30480, "business-group-study"),
    "socialwork": ("seats.library.columbia.edu", 14878, 31043, "social-work-group-study"),
    "barnard": ("barnard.libcal.com", 8482, 15601, "study-rooms"),
}


def grid(host, lid, gid, slug, day):
    data = urllib.parse.urlencode({
        "lid": lid, "gid": gid, "eid": -1, "seat": 0, "seatId": 0, "zone": 0,
        "start": day.isoformat(), "end": (day + timedelta(days=1)).isoformat(),
        "pageIndex": 0, "pageSize": 18,
    }).encode()
    req = urllib.request.Request(
        f"https://{host}/spaces/availability/grid", data=data,
        headers={"Referer": f"https://{host}/reserve/{'spaces/' if 'columbia' in host else ''}{slug}",
                 "User-Agent": "lib-ing room counter (static site)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["slots"]


def count(slots, now):
    stamp = now.strftime("%Y-%m-%d %H:%M:%S")
    rooms = {s["itemId"] for s in slots}
    free = {s["itemId"] for s in slots
            if s["start"] <= stamp < s["end"] and not s.get("className")}
    later = sorted(s["start"] for s in slots if s["start"] > stamp and not s.get("className"))
    # "next": the earliest time today or tonight a room frees up, as "HH:MM" (24h, NY time)
    return {"free": len(free), "total": len(rooms), "next": later[0][11:16] if later else None}


def main(out):
    now = datetime.now(NY)
    libs = {}
    for lib, (host, lid, gid, slug) in SPACES.items():
        try:
            libs[lib] = count(grid(host, lid, gid, slug, now.date()), now)
        except Exception as e:  # one library failing shouldn't blank the rest
            print(f"{lib}: {e}", file=sys.stderr)
    with open(out, "w") as f:
        json.dump({"updated": now.isoformat(timespec="minutes"), "libs": libs}, f, indent=1)
    print(json.dumps(libs))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "rooms.json")
