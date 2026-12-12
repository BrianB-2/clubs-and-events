"""One-off source probe: robots, feeds and schema.org Event markup per candidate site."""
import re, json, urllib.request, urllib.robotparser, sys
UA = "clubs-and-events-bot/0.1 (+https://github.com/BrianB-2/clubs-and-events)"
SITES = {
 "data.calgary.ca": ["/resource/n625-9k5x.json?$limit=3", "/api/catalog/v1?q=events&only=datasets&domains=data.calgary.ca&limit=20"],
 "www.calgary.ca": ["/events.html", "/parks/events.html"],
 "www.visitcalgary.com": ["/events", "/things-to-do/events"],
 "calgarylibrary.ca": ["/events-and-programs/", "/events/"],
 "contemporarycalgary.com": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "www.downtowncalgary.com": ["/events", "/wp-json/tribe/events/v1/events?per_page=3"],
 "visitkensington.com": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "inglewoodcalgary.com": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "www.nmc.ca": ["/events", "/whats-on"],
 "www.heritagepark.ca": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "www.calgaryzoo.com": ["/events"],
 "www.calgaryfarmersmarket.ca": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "www.artscommons.ca": ["/whats-on", "/events"],
 "www.theatrecalgary.com": ["/"],
 "www.sledisland.com": ["/"],
 "www.calgaryfolkfest.com": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "www.sentrybox.com": ["/events", "/pages/events"],
 "calgaryoutdoorclub.com": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "elbowvalleycc.wildapricot.org": ["/events", "/Events"],
 "calgarytennisclub.wildapricot.org": ["/events"],
 "www.ucalgary.ca": ["/events"],
 "www.mtroyal.ca": ["/AboutMountRoyal/Events/index.htm"],
 "www.calgarystampede.com": ["/events/"],
 "cspace.ca": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "www.glenbow.org": ["/events"],
 "www.esker.ca": ["/events/"],
 "www.cpo-live.com": ["/"],
 "www.scotiabanksaddledome.com": ["/events"],
 "www.bmocentre.com": ["/events"],
 "www.calgaryfoodbank.com": ["/events/"],
 "www.calgaryhumane.ca": ["/events/"],
 "www.parkrun.ca": ["/nosehill/"],
 "www.calgaryhikingclub.ca": ["/"],
 "www.ccgcalgary.ca": ["/"],
 "www.decidedlyjazz.com": ["/events/"],
 "www.loosemoose.com": ["/"],
 "www.calgarycomedyfestival.com": ["/"],
 "www.cspca.ca": ["/"],
 "www.studiobell.ca": ["/whats-on"],
 "www.calgaryplaza.com": ["/"],
 "www.globefilm.ca": ["/"],
 "www.calgarycinema.org": ["/"],
 "fortcalgary.com": ["/events/", "/wp-json/tribe/events/v1/events?per_page=3"],
 "www.tellus.ca": ["/"],
 "www.sparkscience.ca": ["/events", "/whats-on"],
 "www.bowvalleycollege.ca": ["/"],
 "www.ywcalgary.ca": ["/"],
 "www.calgaryrecreation.ca": ["/"],
 "www.pickleballcalgary.com": ["/"],
 "www.calgarybikes.ca": ["/"],
}
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, r.headers.get("content-type",""), r.read(1_500_000).decode("utf-8","replace")
for host, paths in SITES.items():
    base = "https://" + host
    try:
        st, ct, robots = get(base + "/robots.txt")
        rp = urllib.robotparser.RobotFileParser(); rp.parse(robots.splitlines())
        rl = f"robots {st}"
    except Exception as e:
        rp = None; rl = f"robots ERR {type(e).__name__}"
    print(f"\n## {host}  [{rl}]")
    for p in paths:
        u = base + p
        allowed = rp.can_fetch(UA, u) if rp else "?"
        try:
            st, ct, body = get(u)
        except Exception as e:
            print(f"  {p}: ERR {str(e)[:90]} allowed={allowed}"); continue
        ld = re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', body, re.S|re.I)
        nev = sum(len(re.findall(r'"@type"\s*:\s*"(?:\w*Event)"', x)) for x in ld)
        feeds = set(re.findall(r'(?:href|src)="([^"]*(?:\.ics|ical=1|webcal:|/feed/?"|rss|/wp-json/tribe[^"]*|calendar\.google\.com/calendar/[^"]*))', body, re.I))
        tribe = "tribe" in body.lower(); wp = "wp-content" in body
        js = ""
        if "json" in ct:
            try:
                j = json.loads(body); js = f" json keys={list(j)[:6] if isinstance(j,dict) else ('list len %d' % len(j))}"
                if isinstance(j, dict) and "results" in j:
                    js += " " + "; ".join(f"{r['resource']['id']}:{r['resource']['name']}" for r in j["results"][:20])
                if isinstance(j, dict) and "events" in j: js += f" events={len(j['events'])} total={j.get('total')}"
                if isinstance(j, list) and j: js += " fields=" + ",".join(list(j[0])[:20])
            except Exception: pass
        print(f"  {p}: {st} {ct[:30]} allowed={allowed} ldEvent={nev} wp={wp} tribe={tribe} feeds={list(feeds)[:4]}{js}")
