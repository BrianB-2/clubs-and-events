"""Nightly fetch: read every enabled source in config/sources.yml and save its upcoming events.

Failure-safe by design:
- each source is fetched on its own; one failing source never stops the others;
- a source that errors, or returns nothing when it returned events last time, keeps its last good file;
- every attempt is recorded in data/status.json, which the page reads for its quiet status note.

Usage: python build/fetch.py            (all enabled sources)
       python build/fetch.py sentry-box (one source, for testing)
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from zoneinfo import ZoneInfo

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEEDS = os.path.join(ROOT, "data", "feeds")
STATUS = os.path.join(ROOT, "data", "status.json")
UA = f"clubs-and-events-bot/1.0 (+https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'BrianB-2/clubs-and-events')}; nightly, one request per page)"

SETTINGS = yaml.safe_load(open(os.path.join(ROOT, "config", "settings.yml")))
TZ = ZoneInfo(SETTINGS.get("timezone", "America/Edmonton"))
CITY = str(SETTINGS.get("city") or SETTINGS.get("default_city") or "")
NOW = dt.datetime.now(TZ)
TODAY = NOW.date()
HORIZON = TODAY + dt.timedelta(days=int(SETTINGS.get("days_ahead", 180)))


class Skip(Exception):
    """Source deliberately not fetched (for example a key that has not been added)."""


def get(url, accept="*/*"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # retry transient errors
            last = e
            time.sleep(4 * (attempt + 1))
    raise last


_robots = {}


def allowed(url):
    p = urllib.parse.urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(get(base + "/robots.txt").splitlines())
        except Exception:
            rp = None  # no robots file: allowed
        _robots[base] = rp
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(UA, url)


def clean(text, limit=600):
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def occ(**kw):
    """One dated occurrence, normalized. start/end are 'YYYY-MM-DD' or 'YYYY-MM-DDTHH:MM' (local time)."""
    base = dict(uid="", title="", start="", end="", location="", url="", desc="", cost="", cats=[])
    base.update(kw)
    base["title"] = clean(base["title"], 160)
    base["desc"] = clean(base["desc"])
    base["location"] = clean(base["location"], 200)
    return base


def in_window(start, end=""):
    d0 = dt.date.fromisoformat(start[:10])
    d1 = dt.date.fromisoformat((end or start)[:10])
    return d1 >= TODAY and d0 <= HORIZON


# ---------------------------------------------------------------- City of Calgary open data
MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})


def _clock(t, mer):
    h, _, m = t.partition(":")
    h, m = int(h), int(m or 0)
    if mer.startswith("p") and h != 12:
        h += 12
    if mer.startswith("a") and h == 12:
        h = 0
    return f"{h:02d}:{m:02d}"


def parse_city_date(s):
    """'Dec 15 2026 10:45 a.m. - 1:15 p.m.' -> ('2026-12-15T10:45', '2026-12-15T13:15')."""
    s = clean(s).lower().replace(".", "")
    m = re.match(r"([a-z]+)\s+(\d{1,2}),?\s+(\d{4})\s*(.*)", s)
    if not m or m.group(1) not in MONTHS:
        return None
    day = dt.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2))).isoformat()
    rest = m.group(4)
    t = re.match(r"(\d{1,2}(?::\d{2})?)\s*(am|pm|noon)?\s*(?:-|to|–)\s*(\d{1,2}(?::\d{2})?)\s*(am|pm|noon)", rest)
    if t:
        mer2 = t.group(4)
        mer1 = t.group(2) or mer2
        if t.group(2) is None and mer2 == "pm" and int(t.group(1).split(":")[0]) > int(t.group(3).split(":")[0]):
            mer1 = "am"
        return f"{day}T{_clock(t.group(1), mer1)}", f"{day}T{_clock(t.group(3), mer2)}"
    t = re.match(r"(\d{1,2}(?::\d{2})?)\s*(am|pm)", rest)
    if t:
        return f"{day}T{_clock(t.group(1), t.group(2))}", ""
    return day, ""


def fetch_calgary_open_data(src):
    rows = json.loads(get(src["url"] + "?$limit=5000"))
    out = []
    for r in rows:
        dates = [x for x in re.split(r"<br\s*/?>|\n", r.get("all_dates") or "") if x.strip()] or [r.get("next_date_times", "")]
        for i, ds in enumerate(dates):
            p = parse_city_date(ds)
            if not p or not in_window(*p):
                continue
            out.append(occ(uid=f"{r.get('title')}|{p[0]}", title=r.get("title"), start=p[0], end=p[1],
                           location=r.get("address", ""), url=r.get("more_info_url") or src.get("home", ""),
                           desc=r.get("notes", ""), cats=[c for c in [r.get("event_type")] if c]))
    return out


# ---------------------------------------------------------------- The Events Calendar (WordPress)
def fetch_events_calendar(src):
    out, page = [], 1
    while page <= 20:
        q = urllib.parse.urlencode({"per_page": 50, "page": page, "start_date": TODAY.isoformat(),
                                    "end_date": HORIZON.isoformat()})
        url = f"{src['url']}?{q}"
        if not allowed(url):
            raise RuntimeError("robots.txt does not allow this address")
        try:
            j = json.loads(get(url, "application/json"))
        except urllib.error.HTTPError as e:  # past the last page some sites answer 400/404
            if page > 1 and e.code in (400, 404):
                break
            raise
        for e in j.get("events", []):
            ad = e.get("all_day")
            s = e["start_date"][:10] if ad else e["start_date"][:16].replace(" ", "T")
            en = e["end_date"][:10] if ad else e["end_date"][:16].replace(" ", "T")
            v = e.get("venue") or {}
            loc = ", ".join(x for x in [v.get("venue"), v.get("address"), v.get("city")] if x) if isinstance(v, dict) else ""
            out.append(occ(uid=str(e.get("id")), title=e.get("title"), start=s, end=en if en != s else "",
                           location=loc or src.get("location", ""), url=e.get("url") or src.get("home", ""),
                           desc=e.get("excerpt") or e.get("description", ""), cost=clean(e.get("cost", ""), 80),
                           cats=[clean(c.get("name")) for c in e.get("categories", [])]))
        if page >= int(j.get("total_pages") or 1):
            break
        page += 1
        time.sleep(1)
    return out


# ---------------------------------------------------------------- iCal (.ics)
def fetch_ical(src):
    import icalendar
    import recurring_ical_events
    if not allowed(src["url"]):
        raise RuntimeError("robots.txt does not allow this address")
    cal = icalendar.Calendar.from_ical(get(src["url"], "text/calendar"))
    out = []
    for ev in recurring_ical_events.of(cal).between(TODAY, HORIZON + dt.timedelta(days=1)):
        s, e = ev.get("DTSTART").dt, ev.get("DTEND").dt if ev.get("DTEND") else None
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        if isinstance(s, dt.datetime):
            s = s.astimezone(TZ) if s.tzinfo else s
            start = s.strftime("%Y-%m-%dT%H:%M")
            end = e.astimezone(TZ).strftime("%Y-%m-%dT%H:%M") if isinstance(e, dt.datetime) and e.tzinfo else ""
        else:
            start = s.isoformat()
            end = (e - dt.timedelta(days=1)).isoformat() if isinstance(e, dt.date) and e - s > dt.timedelta(days=1) else ""
        if not in_window(start, end):
            continue
        loc = str(ev.get("LOCATION", "") or "")
        if src.get("location"):
            loc = f"{src['location']} ({loc})" if loc and loc not in src["location"] else src["location"]
        url = str(ev.get("URL", "") or "") or src.get("home", "")
        out.append(occ(uid=str(ev.get("UID", "")), title=str(ev.get("SUMMARY", "")), start=start, end=end,
                       location=loc, url=url, desc=str(ev.get("DESCRIPTION", "") or "")))
    return out


# ---------------------------------------------------------------- schema.org Event markup on a page
def _walk(node):
    if isinstance(node, list):
        for x in node:
            yield from _walk(x)
    elif isinstance(node, dict):
        t = node.get("@type")
        t = t if isinstance(t, list) else [t]
        if any(isinstance(x, str) and x.endswith("Event") for x in t):
            yield node
        for k in ("@graph", "itemListElement", "item", "subEvent"):
            if k in node:
                yield from _walk(node[k])


def fetch_web_page(src):
    if not allowed(src["url"]):
        raise RuntimeError("robots.txt does not allow this address")
    page = get(src["url"], "text/html")
    out = []
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(block.strip())
        except Exception:
            continue
        for e in _walk(data):
            s = str(e.get("startDate", ""))[:16]
            if not re.match(r"\d{4}-\d{2}-\d{2}", s):
                continue
            en = str(e.get("endDate", ""))[:16]
            loc = e.get("location") or {}
            if isinstance(loc, list):
                loc = loc[0] if loc else {}
            addr = loc.get("address", "") if isinstance(loc, dict) else ""
            if isinstance(addr, dict):
                addr = ", ".join(x for x in [addr.get("streetAddress"), addr.get("addressLocality")] if x)
            where = ", ".join(x for x in [loc.get("name") if isinstance(loc, dict) else str(loc), addr] if x)
            offers = e.get("offers") or {}
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            price = offers.get("price") if isinstance(offers, dict) else None
            start = s if "T" in s else s[:10]
            end = (en if "T" in en else en[:10]) if en else ""
            if not in_window(start, end):
                continue
            out.append(occ(uid=str(e.get("@id") or e.get("url") or e.get("name")) + start, title=e.get("name"),
                           start=start, end=end if end != start else "", location=where or src.get("location", ""),
                           url=e.get("url") or src["url"], desc=e.get("description", ""),
                           cost=f"${price}" if price not in (None, "", "0", 0) else ("Free" if price in ("0", 0) else "")))
    return out


# ---------------------------------------------------------------- Ticketmaster Discovery API (optional key)
def fetch_ticketmaster(src):
    key = os.environ.get("TICKETMASTER_KEY", "").strip()
    if not key:
        raise Skip("No key added yet")
    out, page = [], 0
    while page < 5:
        q = {k: str(v).replace("{city}", CITY) for k, v in (src.get("params") or {}).items()}
        q.update(apikey=key, size=200, page=page, sort="date,asc",
                 startDateTime=f"{TODAY.isoformat()}T00:00:00Z", endDateTime=f"{HORIZON.isoformat()}T23:59:59Z")
        j = json.loads(get(f"{src['url']}?{urllib.parse.urlencode(q)}", "application/json"))
        for e in (j.get("_embedded") or {}).get("events", []):
            d = (e.get("dates") or {}).get("start") or {}
            if not d.get("localDate"):
                continue
            start = d["localDate"] + (f"T{d['localTime'][:5]}" if d.get("localTime") else "")
            v = ((e.get("_embedded") or {}).get("venues") or [{}])[0]
            loc = ", ".join(x for x in [v.get("name"), (v.get("address") or {}).get("line1")] if x)
            pr = (e.get("priceRanges") or [{}])[0]
            cost = f"${pr['min']:.0f} to ${pr['max']:.0f}" if pr.get("min") is not None and pr.get("max") else ""
            cats = [c.get(k, {}).get("name") for c in e.get("classifications", []) for k in ("segment", "genre")]
            out.append(occ(uid=e.get("id"), title=e.get("name"), start=start, location=loc, url=e.get("url", ""),
                           desc=e.get("info") or e.get("pleaseNote") or "", cost=cost,
                           cats=[c for c in cats if c and c != "Undefined"]))
        pg = j.get("page") or {}
        if page + 1 >= int(pg.get("totalPages") or 1):
            break
        page += 1
        time.sleep(0.5)
    return out


# ---------------------------------------------------------------- Gemini reads an official page (optional key)
def _texts(node):
    """Collect every 'text' string in a Gemini response, whatever the response layout."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "text" and isinstance(v, str):
                yield v
            else:
                yield from _texts(v)
    elif isinstance(node, list):
        for x in node:
            yield from _texts(x)


def _post_json(url, body, key):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key, "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def fetch_gemini_page(src):
    """Ask Gemini (URL context tool, no Google Search) to list the events printed on an official page.
    Only the page address and these instructions are sent. Output is checked and labelled as AI-read."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise Skip("No Gemini key added yet")
    page = src["url"]
    if not allowed(page):
        raise RuntimeError("robots.txt does not allow this address")
    model = src.get("model") or "gemini-2.5-flash-lite"
    city = src.get("city") or CITY
    prompt = (
        f"Read only this web page: {page}\n"
        f"List the public events in {city} that the page itself shows, happening between {TODAY.isoformat()} and {HORIZON.isoformat()}.\n"
        "Rules: use only what is written on that page; do not search or guess; skip any event whose date is not printed; "
        "skip cancelled events. Answer with a JSON array only, no other text. Each item: "
        '{"title": str, "start": "YYYY-MM-DD" or "YYYY-MM-DDTHH:MM", "end": same format or "", '
        '"location": str or "", "url": the event\'s own link as printed on the page, or "", "cost": str or "", '
        '"description": one sentence or ""}'
    )
    try:
        resp = _post_json(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                          {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"url_context": {}}],
                           "generationConfig": {"temperature": 0}}, key)
    except urllib.error.HTTPError as e:
        if e.code not in (400, 404):
            raise RuntimeError(f"Gemini answered HTTP {e.code}")
        # newer Interactions API format
        resp = _post_json("https://generativelanguage.googleapis.com/v1beta/interactions",
                          {"model": model, "input": prompt, "tools": [{"type": "url_context"}]}, key)
    text = "\n".join(_texts(resp))
    if '"unsafe"' in json.dumps(resp).lower() or "URL_RETRIEVAL_STATUS_ERROR" in json.dumps(resp):
        raise RuntimeError("Gemini could not read the page")
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise RuntimeError("Gemini returned no event list")
    items = json.loads(m.group(0))
    host = urllib.parse.urlparse(page).netloc.lower().removeprefix("www.")
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict) or not it.get("title"):
            continue
        start, end = str(it.get("start") or "")[:16], str(it.get("end") or "")[:16]
        try:
            dt.date.fromisoformat(start[:10])
            if end:
                dt.date.fromisoformat(end[:10])
        except ValueError:
            continue  # no printed date: leave it out
        if end and end[:10] < start[:10]:
            end = ""
        if not in_window(start, end):
            continue
        link = str(it.get("url") or "")
        lh = urllib.parse.urlparse(link).netloc.lower().removeprefix("www.")
        if not (link.startswith("https://") or link.startswith("http://")) or not lh.endswith(host):
            link = page  # only keep links on the same site; otherwise point to the page that was read
        out.append(occ(uid=f"{it['title']}|{start}", title=it["title"], start=start, end=end if end != start else "",
                       location=it.get("location") or "", url=link, desc=it.get("description") or "",
                       cost=str(it.get("cost") or "")[:80], cats=[]))
    time.sleep(5)  # stay well inside the free tier's per-minute limit
    return out


FETCHERS = {"calgary-open-data": fetch_calgary_open_data, "events-calendar": fetch_events_calendar,
            "ical": fetch_ical, "web-page": fetch_web_page, "ticketmaster": fetch_ticketmaster,
            "gemini-page": fetch_gemini_page}


def main(only=None):
    os.makedirs(FEEDS, exist_ok=True)
    cfg = yaml.safe_load(open(os.path.join(ROOT, "config", "sources.yml")))
    status = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
    stamp = NOW.isoformat(timespec="minutes")
    for src in cfg.get("sources", []):
        sid = src["id"]
        if only and sid != only:
            continue
        st = status.get(sid, {})
        st.update(name=src.get("name", sid), city=src.get("city", ""), home=src.get("home", ""), enabled=bool(src.get("enabled")))
        if not src.get("enabled"):
            st.update(state="paused", note="Turned off in sources.yml")
            status[sid] = st
            continue
        path = os.path.join(FEEDS, f"{sid}.json")
        prev = json.load(open(path)) if os.path.exists(path) else None
        st["last_attempt"] = stamp
        try:
            fn = FETCHERS.get(src.get("type"))
            if not fn:
                raise RuntimeError(f"Unknown type '{src.get('type')}'")
            events = fn(src)
            if not events and prev and prev.get("events"):
                raise RuntimeError("Returned no events this time; keeping the last good copy")
            json.dump({"source": sid, "fetched": stamp, "events": events}, open(path, "w"), ensure_ascii=False, indent=0)
            st.update(state="ok", last_success=stamp, count=len(events), note="")
            print(f"OK    {sid}: {len(events)} dated entries")
        except Skip as e:
            st.update(state="not-set-up", note=str(e), count=0)
            print(f"SKIP  {sid}: {e}")
        except Exception as e:
            msg = f"{type(e).__name__}: {str(e)[:200]}"
            st.update(state="failed", note=msg)
            print(f"FAIL  {sid}: {msg} (kept {'last good copy from ' + prev['fetched'] if prev else 'nothing; no earlier copy'})")
        status[sid] = st
    # forget sources removed from the config
    known = {s["id"] for s in cfg.get("sources", [])}
    for sid in list(status):
        if sid not in known:
            status.pop(sid)
            p = os.path.join(FEEDS, f"{sid}.json")
            if os.path.exists(p):
                os.remove(p)
    json.dump(status, open(STATUS, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
