import re, json, urllib.request, urllib.robotparser
UA = "clubs-and-events-bot/0.1 (+https://github.com/BrianB-2/clubs-and-events)"
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, r.headers.get("content-type",""), r.read(3_000_000).decode("utf-8","replace")
URLS = [
 "https://werklundcentre.ca/robots.txt","https://werklundcentre.ca/events/rss",
 "https://calendar.google.com/calendar/ical/sentryboxevents%40gmail.com/public/basic.ics",
 "https://scotiabanksaddledome.com/wp-json/tribe/events/v1/events?per_page=5",
 "https://calgaryphil.com/robots.txt","https://calgaryphil.com/wp-json/tribe/events/v1/events?per_page=5","https://calgaryphil.com/events/",
 "https://www.ywcalgary.ca/wp-json/tribe/events/v1/events?per_page=5",
 "https://heritagepark.ca/wp-json/tribe/events/v1/events?per_page=5",
 "https://data.calgary.ca/resource/n625-9k5x.json?$select=count(*)",
 "https://data.calgary.ca/resource/n625-9k5x.json?$limit=2",
 "https://www.tennisalberta.com/robots.txt","https://www.tennisalberta.com/wp-json/tribe/events/v1/events?per_page=5",
 "https://pickleballalberta.org/robots.txt","https://pickleballalberta.org/wp-json/tribe/events/v1/events?per_page=5",
 "https://albertabicycle.ab.ca/robots.txt","https://albertabicycle.ab.ca/wp-json/tribe/events/v1/events?per_page=5","https://albertabicycle.ab.ca/events/",
 "https://chinookblast.ca/robots.txt","https://chinookblast.ca/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.calgarystampede.com/robots.txt",
 "https://www.contemporarycalgary.com/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.thepalacetheatre.ca/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.calgaryfolkfest.com/wp-json/wp/v2/types",
 "https://www.lunchboxtheatre.com/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.vertigotheatre.com/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.alexandracentre.ca/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.calgaryhorticulturalsociety.ca/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.calgarygardenclub.ca/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.calgaryscienceFictionfantasy.com/",
 "https://www.whenwords.com/wp-json/tribe/events/v1/events?per_page=5",
 "https://calgarycomicexpo.com/robots.txt",
 "https://www.cspace.ca/wp-json/tribe/events/v1/events?per_page=5",
 "https://bowvalleyclimbing.com/",
 "https://www.calgaryadventureclub.com/",
 "https://www.calgaryhikingclub.com/",
 "https://www.ywcalgary.ca/robots.txt",
 "https://scotiabanksaddledome.com/robots.txt",
 "https://heritagepark.ca/robots.txt",
 "https://www.calgaryzoo.com/wp-json/tribe/events/v1/events?per_page=5",
 "https://www.calgaryzoo.com/wp-json/wp/v2/types",
 "https://calgarylibrary.ca/robots.txt",
 "https://www.visitcalgary.com/robots.txt",
 "https://www.downtowncalgary.com/robots.txt",
 "https://www.visitcalgary.com/event/rss",
 "https://www.visitcalgary.com/includes/rest_v2/plugins_events_events_by_date/find/",
 "https://www.ucalgary.ca/live-uc-ucalgary-site/robots.txt",
 "https://www.calgary.ca/robots.txt",
]
for u in URLS:
    try:
        st, ct, b = get(u)
    except Exception as e:
        print(f"{u}\n  ERR {str(e)[:100]}"); continue
    info = ""
    if u.endswith("robots.txt"):
        rel = [l for l in b.splitlines() if l.strip() and not l.startswith("#")][:14]
        info = " | ".join(rel)[:700]
    elif "json" in ct:
        try:
            j = json.loads(b)
            if isinstance(j, dict) and "events" in j:
                info = f"total={j.get('total')} " + " ; ".join(f"{e['title'][:40]}@{e['start_date'][:10]} cats={[c['name'] for c in e.get('categories',[])][:3]}" for e in j["events"][:4])
            else: info = json.dumps(j)[:500]
        except Exception as e: info = "badjson " + b[:200]
    elif "BEGIN:VCALENDAR" in b:
        info = f"VEVENTS={b.count('BEGIN:VEVENT')} DTSTART sample={re.findall(r'DTSTART[^:]*:(\\d{8})', b)[-5:]}"
    elif "<rss" in b or "<feed" in b:
        items = re.findall(r"<item>(.*?)</item>", b, re.S)
        info = f"RSS items={len(items)} sample={items[0][:600] if items else ''}"
    else:
        info = b[:150].replace("\n"," ")
    print(f"{u}\n  {st} {ct[:30]} {info}")
