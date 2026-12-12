"""Build the page: merge hand-picked data with the nightly feeds, sort events into interest
categories, drop past events, and write site/index.html.

Usage: python build/build.py [output_dir]   (default: site/_out)
Fails loudly (non-zero exit) on bad data, so a broken edit never replaces the live page.
"""
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "site", "_out")
REPO = os.environ.get("GITHUB_REPOSITORY", "BrianB-2/clubs-and-events")

load = lambda p: yaml.safe_load(open(os.path.join(ROOT, p)))
SETTINGS = load("config/settings.yml")
CITY = str(SETTINGS.get("city") or SETTINGS.get("default_city") or "").strip()
TZ = ZoneInfo(SETTINGS.get("timezone", "America/Edmonton"))
NOW = dt.datetime.now(TZ)
TODAY = NOW.date()
REPEAT = int(SETTINGS.get("repeat_threshold", 3))
MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


check(CITY, "settings.yml: city is missing")


def iso(s):
    return dt.date.fromisoformat(str(s)[:10])


def nice_day(s, year=False):
    d = iso(s)
    return f"{DOW[d.weekday()]} {MN[d.month - 1]} {d.day}" + (f", {d.year}" if year else "")


def clock(s):
    if "T" not in s:
        return ""
    h, m = map(int, s[11:16].split(":"))
    mer = "a.m." if h < 12 else "p.m."
    h = h % 12 or 12
    return f"{h}:{m:02d} {mer}" if m else f"{h} {mer}"


def time_range(a, b):
    ta, tb = clock(a), clock(b) if b and b[:10] == a[:10] else ""
    if ta and tb:
        if ta[-4:] == tb[-4:]:
            ta = ta[:-5]
        return f"{ta} to {tb}"
    return ta


def cost_band(cost):
    c = (cost or "").lower()
    if not c.strip():
        return "Not published"
    nums = [float(x.replace(",", "")) for x in re.findall(r"\$\s*(\d[\d,]*(?:\.\d+)?)", c)]
    if nums:
        lo = min(nums)
        return "Free" if lo == 0 else "Under $50" if lo < 50 else "$50 and up"
    if re.search(r"\bfree\b", c):
        return "Free"
    return "Varies"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50]


def short_hash(*parts):
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:8]


# ------------------------------------------------------------------ interests
INT = load("config/interests.yml")
CATS = INT["categories"]
check(isinstance(CATS, list) and CATS, "interests.yml: categories list is missing")
for c in CATS:
    check(c.get("name") and isinstance(c.get("keywords"), list), f"interests.yml: category needs name and keywords: {c}")
    c["_re"] = [(k, re.compile(r"(?<![\w-])" + re.escape(str(k).lower()) + r"(?![\w-])")) for k in c.get("keywords", [])]
MINE = [c["name"] for c in CATS if c.get("mine")]
GROUPS = INT.get("groups") or []
GNAMES = [g["name"] for g in GROUPS]
check("Other" in GNAMES, "interests.yml: groups must include Other")
for g in GROUPS:
    check(not g.get("fold_into") or g["fold_into"] in GNAMES, f"interests.yml: group {g.get('name')} folds into an unknown group")
for c in CATS:
    check(c.get("group") in GNAMES, f"interests.yml: category {c.get('name')} needs a group from the groups list")
CAT_GROUP = {c["name"]: c.get("group") for c in CATS}
NOT_SUG = [re.compile(r"(?<![\w-])" + re.escape(str(k).lower()) + r"(?![\w-])") for k in INT.get("not_suggested", [])]
LEGACY = {"Festival": "Festivals and one-of-a-kind", "Unique": "Festivals and one-of-a-kind", "Outdoors": "Hiking and outdoors",
          "Hiking & walking": "Hiking and outdoors", "Arts": "Arts and theatre", "Film": "Arts and theatre",
          "Comedy": "Arts and theatre", "Food & drink": "Food and drink", "Social": "Meet and greet", "Music": "Music",
          "Sports": "Sports to watch", "Games": "Board games", "Cycling": "Cycling", "Science": "Learning and talks",
          "Pop culture": "Festivals and one-of-a-kind"}
CAT_NAMES = {c["name"] for c in CATS}


VENUE = re.compile(
    r"(?:\b(?:[A-Z][\w'&.]*|of|the|and|&)(?:\s+|$)){1,6}?"
    r"(?:Aquatic|Fitness|Leisure|Recreation|Rec|Sport|Sports|Community|Wellness|Athletic)?\s*"
    r"(?:Centre|Center|Complex|Arena|Library|Hall|Park|Pavilion|Stadium|Rink|Field|Fieldhouse)\b")
TAIL = re.compile(r"\s+[-\u2013\u2014|@]\s+[^-\u2013\u2014|@]*$")


def content_only(title):
    """Drop venue names so an event is sorted by what it is, not where it is held.
    'Coffee, conversations & community - Acadia Aquatic & Fitness Centre' -> 'Coffee, conversations & community'."""
    t = title
    m = TAIL.search(t)
    if m and re.search(r"\b(?:Centre|Center|Complex|Arena|Library|Hall|Park|Pavilion|Stadium|Rink|Field|Campus|Room|Building)\b", m.group(0)):
        t = t[: m.start()]
    return VENUE.sub(" ", t)


def classify(text, extra=(), desc=""):
    """Return (categories, first matching keyword per category).
    Single words match the title and the source's own categories; phrases (two or more words)
    also match the description. This keeps stray words in long descriptions from mis-sorting events."""
    t, d = text.lower(), desc.lower()
    cats, hits = [], {}
    for c in CATS:
        for k, rx in c["_re"]:
            phrase = bool(re.search(r"[\s&]", str(k)))
            if rx.search(t) or (phrase and rx.search(d)):
                cats.append(c["name"])
                hits[c["name"]] = str(k)
                break
    for x in extra:
        x = LEGACY.get(x, x)
        if x in CAT_NAMES and x not in cats:
            cats.append(x)
    return cats, hits


def why_text(cats, hits, base):
    mine = [c for c in cats if c in MINE]
    if mine:
        parts = [f"{c} (“{hits[c]}”)" if c in hits else c for c in mine]
        return f"Matches your interests: {', '.join(parts)}."
    if cats:
        return f"Not one of your suggested interests. Listed under {', '.join(cats)}; {base}"
    return f"Doesn't match any interest category yet; {base}"


# ------------------------------------------------------------------ clubs
CLUBS = load("data/clubs.yml")
ids = [c.get("id") for c in CLUBS]
check(len(ids) == len(set(ids)), "clubs.yml: two clubs share an id")
for c in CLUBS:
    for k in ("id", "city", "activity", "group", "name", "url", "checked"):
        check(c.get(k), f"clubs.yml: {c.get('id', '?')} is missing {k}")
    check(str(c.get("url", "")).startswith("http"), f"clubs.yml: {c.get('id')} url must start with http")
    check(c.get("tier") in {"T1", "T2", "T3"}, f"clubs.yml: {c.get('id')} tier must be T1, T2 or T3")
    if c.get("tier") == "T3":
        check(c.get("risk"), f"clubs.yml: {c.get('id')} is a community listing and needs a risk note")
    c["checked"] = str(c.get("checked"))
    for k in ("cost", "act_by", "signup_date", "flags", "risk", "season_note", "rules", "schedule", "level", "fit", "kind"):
        c[k] = "" if c.get(k) is None else str(c[k])
CHECKED = max(c["checked"] for c in CLUBS)

# ------------------------------------------------------------------ languages (config/i18n/<code>.yml)
# English is built into the page. Each extra file adds a language button: `ui` translates page text
# (keyed by the English text), `clubs` and `events` translate hand-written data by id and field.
# A missing translation falls back to English, so a half-done file never breaks the page.
CLUB_FIELDS = {"name", "cost", "season_note", "level", "schedule", "location", "rules", "act_by", "fit", "flags", "risk"}
EVENT_FIELDS = {"name", "when", "cost", "cost_note", "location", "why", "risk"}
I18N, TR_CLUBS, TR_EVENTS, warnings = {}, {}, {}, []
for path in sorted(glob.glob(os.path.join(ROOT, "config", "i18n", "*.yml"))):
    code = os.path.splitext(os.path.basename(path))[0]
    try:
        L = yaml.safe_load(open(path)) or {}
    except yaml.YAMLError as ex:
        errors.append(f"i18n/{code}.yml is not valid YAML: {ex}")
        continue
    check(re.fullmatch(r"[a-z]{2,3}", code) and code != "en", f"i18n/{code}.yml: file name must be a 2 or 3 letter language code other than en")
    ui = {str(k): str(v) for k, v in (L.get("ui") or {}).items() if v is not None}
    I18N[code] = dict(name=str(L.get("name") or code), locale=str(L.get("locale") or code), ui=ui)
    for kind, fields, store, known in (("clubs", CLUB_FIELDS, TR_CLUBS, {c["id"] for c in CLUBS}),
                                       ("events", EVENT_FIELDS, TR_EVENTS, None)):
        for item_id, tr in (L.get(kind) or {}).items():
            if known is not None and item_id not in known:
                warnings.append(f"i18n/{code}.yml: no club with id {item_id}")
            bad = set(tr or {}) - fields
            if bad:
                warnings.append(f"i18n/{code}.yml: {item_id} has fields that are not translated: {', '.join(sorted(bad))}")
            store.setdefault(item_id, {})[code] = {k: str(v).strip() for k, v in (tr or {}).items() if k in fields and v not in (None, "")}
for c in CLUBS:
    if c["id"] in TR_CLUBS:
        c["tr"] = TR_CLUBS[c["id"]]

# ------------------------------------------------------------------ events: hand-picked
EVENTS = []
for e in load("data/curated-events.yml"):
    for k in ("id", "city", "name", "url", "checked", "when"):
        check(e.get(k), f"curated-events.yml: {e.get('id', '?')} is missing {k}")
    s, en = str(e.get("start") or ""), str(e.get("end") or "")
    if s:
        try:
            iso(s)
            en and iso(en)
        except ValueError:
            errors.append(f"curated-events.yml: {e['id']} has a date that is not YYYY-MM-DD")
            continue
    if (en or s) and iso(en or s) < TODAY:
        continue  # past
    text = " ".join([content_only(e["name"]), e.get("why", "")])
    cats, hits = classify(text, e.get("tags", []))
    extra = {"tr": TR_EVENTS[e["id"]]} if e["id"] in TR_EVENTS else {}
    kind = {"Recurring": "Regular", "One-off": "One-time"}.get(e.get("kind"), e.get("kind", "One-time"))
    EVENTS.append(dict(
        id=e["id"], city=e["city"], name=e["name"], kind=kind, start=s, end=en, time="", when=e["when"],
        date_status=e.get("date_status", "Confirmed"), cost=e.get("cost") or "", cost_band=cost_band(e.get("cost")) if e.get("cost") else (e.get("cost_band") or "Not published"),
        cost_note=e.get("cost_note") or "", location=e.get("location") or "", url=e["url"], src=e.get("src", ""),
        source="hand-picked", auto=False, ai=False, checked=str(e["checked"]), risk=e.get("risk") or "", tier=e.get("tier", "T1"),
        cats=cats, why=(e.get("why") or "").strip() + " " + why_text(cats, hits, "hand-picked as a notable city event."),
        note=(e.get("why") or "").strip(), wb="hand", wm=[[c, hits.get(c, "")] for c in cats if c in MINE],
        desc="", dates=[], **extra))

# ------------------------------------------------------------------ events: nightly feeds
SOURCES = {s["id"]: s for s in load("config/sources.yml").get("sources", [])}
STATUS = json.load(open(os.path.join(ROOT, "data", "status.json"))) if os.path.exists(os.path.join(ROOT, "data", "status.json")) else {}
seen = {(re.sub(r"\W+", "", e["name"].lower()), e["start"][:10]) for e in EVENTS}
for path in sorted(glob.glob(os.path.join(ROOT, "data", "feeds", "*.json"))):
    feed = json.load(open(path))
    src = SOURCES.get(feed["source"])
    if not src or not src.get("enabled"):
        continue
    skip = [re.compile(r"(?<![\w-])" + re.escape(str(w).lower()) + r"(?![\w-])") for w in src.get("skip_words") or []]
    occs = [o for o in feed["events"] if iso(o["end"] or o["start"]) >= TODAY and o["title"]
            and not o["title"].upper().startswith(("CANCELLED", "CANCELED")) and not any(rx.search(o["title"].lower()) for rx in skip)]
    groups = {}
    for o in sorted(occs, key=lambda o: o["start"]):
        groups.setdefault(re.sub(r"\W+", " ", o["title"].lower()).strip(), []).append(o)
    for key, grp in groups.items():
        series = len(grp) >= REPEAT
        items = [grp] if series else [[o] for o in grp]
        for g in items:
            o = g[0]
            k = (re.sub(r"\W+", "", o["title"].lower()), o["start"][:10])
            if k in seen:
                continue
            seen.add(k)
            text = " ".join([content_only(o["title"]), " ".join(o.get("cats", []))])
            cats, hits = classify(text, src.get("tags") or [], o["desc"])
            if series:
                days = [x["start"] for x in g]
                more = len(days) - 4
                when = f"Next: {nice_day(days[0])}" + (f", {time_range(days[0], g[0]['end'])}" if clock(days[0]) else "")
                when += "; then " + ", ".join(nice_day(d) for d in days[1:4]) + (f" and {more} more dates to {nice_day(days[-1])}" if more > 0 else "")
                start, end, kind = days[0][:10], days[-1][:10], "Regular"
                eid = f"{feed['source']}-{slug(o['title'])}-{short_hash(key)}"
            else:
                start, end, kind = o["start"][:10], (o["end"][:10] if o["end"] and o["end"][:10] != o["start"][:10] else ""), "One-time"
                when = nice_day(o["start"], True) + (f", {time_range(o['start'], o['end'])}" if clock(o["start"]) else "")
                if end:
                    when = f"{nice_day(o['start'], True)} to {nice_day(o['end'], True)}"
                eid = f"{feed['source']}-{short_hash(o['uid'], o['start'])}"
            cost = o.get("cost") or ""
            EVENTS.append(dict(
                id=eid, city=src.get("city") or CITY, name=o["title"], kind=kind, start=start, end=end if kind == "One-time" else end,
                time=time_range(o["start"], o["end"]), when=when, date_status="Confirmed", cost=cost, cost_band=cost_band(cost),
                cost_note="", location=o["location"] or src.get("location", ""), url=o["url"] or src.get("home", ""),
                src=src.get("name", feed["source"]), source=feed["source"], auto=True, checked=feed["fetched"][:10],
                ai=src.get("type") == "gemini-page",
                risk=("Found by AI (Google Gemini) reading the organizer's page. Dates, times or prices may be wrong; "
                      "check the event page before you go.") if src.get("type") == "gemini-page" else "",
                tier="T3" if src.get("type") == "gemini-page" else "T1", cats=cats, why=why_text(cats, hits, f"it is on {src.get('name')}'s own calendar." if src.get("type") != "gemini-page" else f"Gemini found it on {src.get('name')}'s page."),
                desc=o["desc"], dates=[x["start"] for x in g[:12]] if series else [],
                # raw times and matches, so the page can write dates and reasons in another language
                t0=o["start"], t1=o["end"] or "", nd=len(g) if series else 0, last=g[-1]["start"] if series else "",
                wb="ai" if src.get("type") == "gemini-page" else "cal", wm=[[c, hits.get(c, "")] for c in cats if c in MINE]))

eids = [e["id"] for e in EVENTS]
dupes = {x for x in eids if eids.count(x) > 1}
for e in EVENTS:  # make ids unique if two feed items collide
    if e["id"] in dupes:
        e["id"] += "-" + short_hash(e["start"], e["name"])

for e in EVENTS:
    e["groups"] = list(dict.fromkeys(CAT_GROUP[c] for c in e["cats"] if c in CAT_GROUP)) or ["Other"]
    t = e["name"].lower()
    e["sug"] = any(c in MINE for c in e["cats"]) and not any(rx.search(t) for rx in NOT_SUG)

if errors:
    print("BUILD STOPPED. Fix these and commit again:\n- " + "\n- ".join(errors))
    sys.exit(1)

# ------------------------------------------------------------------ status for the page
src_rows = []
for sid, s in SOURCES.items():
    st = STATUS.get(sid, {})
    live = sum(1 for e in EVENTS if e["source"] == sid)
    src_rows.append(dict(id=sid, name=s.get("name", sid), city=s.get("city") or CITY, home=s.get("home", ""), ai=s.get("type") == "gemini-page",
                         enabled=bool(s.get("enabled")), state=st.get("state", "new"), last_success=st.get("last_success", ""),
                         note=st.get("note", ""), shown=live))
src_rows.append(dict(id="hand-picked", name="Hand-picked festivals and seasons", city="", home="", ai=False, enabled=True, state="manual",
                     last_success="", note="", shown=sum(1 for e in EVENTS if e["source"] == "hand-picked")))
META = dict(built=NOW.isoformat(timespec="minutes"), repo=REPO, mine=MINE,
            cats=[dict(name=c["name"], mine=bool(c.get("mine")), keywords=[str(k) for k in c["keywords"]]) for c in CATS],
            not_suggested=[str(x) for x in INT.get("not_suggested", [])],
            groups=[dict(name=g["name"], fold="" if g.get("always_show") else (g.get("fold_into") or ""), pin=bool(g.get("always_show"))) for g in GROUPS], sources=src_rows,
            days_ahead=int(SETTINGS.get("days_ahead", 180)), default_city=CITY, city=CITY, i18n=I18N)
known_events = {e["id"] for e in EVENTS} | {e["id"] for e in load("data/curated-events.yml")}
warnings += [f"i18n: no hand-picked event with id {x}" for x in TR_EVENTS if x not in known_events]

os.makedirs(OUT, exist_ok=True)
js = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
tpl = open(os.path.join(ROOT, "site", "template.html")).read()
for k, v in {"__CITY__": CITY.replace("&", "&amp;").replace("<", "&lt;"), "__DATA__": js(CLUBS), "__EVENTS__": js(EVENTS), "__META__": js(META), "__CHECKED__": CHECKED}.items():
    check(k in tpl, f"template.html is missing {k}")
    tpl = tpl.replace(k, v)
open(os.path.join(OUT, "index.html"), "w").write(tpl)
open(os.path.join(OUT, ".nojekyll"), "w").write("")
# app files (install to home screen): copy static files, filling in the city and a build stamp
STATIC = os.path.join(ROOT, "site", "static")
for dirpath, _, files in os.walk(STATIC):
    for f in files:
        src = os.path.join(dirpath, f)
        dst = os.path.join(OUT, os.path.relpath(src, STATIC))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if f.endswith((".webmanifest", ".js")):
            txt = open(src).read().replace("__CITY__", CITY).replace("__BUILD__", NOW.strftime("%Y%m%d%H%M"))
            if f.endswith(".webmanifest"):
                json.loads(txt)  # stop the build if the app file is broken
            open(dst, "w").write(txt)
        else:
            open(dst, "wb").write(open(src, "rb").read())
n_auto = sum(e["auto"] for e in EVENTS)
print(f"Built {OUT}/index.html: {len(CLUBS)} clubs, {len(EVENTS)} events ({n_auto} from feeds, "
      f"{len(EVENTS) - n_auto} hand-picked), {sum(e['sug'] for e in EVENTS)} suggested.")
for r in src_rows:
    print(f"  {r['state']:<11} {r['shown']:>4} shown  {r['name']}  {r['note']}")
for code, L in I18N.items():
    print(f"  language {code} ({L['name']}): {len(L['ui'])} page texts, "
          f"{sum(code in v for v in TR_CLUBS.values())} clubs, {sum(code in v for v in TR_EVENTS.values())} hand-picked events translated")
for w in warnings:
    print("  WARNING " + w)
