import re, json, urllib.request, urllib.robotparser
UA = "clubs-and-events-bot/1.0 (+https://github.com/BrianB-2/clubs-and-events)"
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=15) as r:
        return r.status, r.headers.get("content-type",""), r.read(2_000_000).decode("utf-8","replace")
HOSTS = ["calgaryartsdevelopment.com","www.calgarycommunities.com","bikecalgary.org","www.acccalgary.ca","acccalgary.ca",
 "www.vivo.ca","www.mardaloop.com","www.17thave.ca","www.inglewood.ca","kensingtonyyc.com","www.kensingtonyyc.com","www.bridgelandriverside.com",
 "www.calgarychinatown.com","www.calgaryclimbingcentre.com","www.repsolsportcentre.com","www.calgaryskiclub.com","www.calgaryareaoutdoorcouncil.ca",
 "www.cbgs.ca","www.calgaryfolkclub.com","www.loosemoosetheatre.com","www.theatrejunction.com","www.dancecalgary.com","www.fortcalgary.com",
 "www.wildrose.ca","www.calgaryjazz.com","jazzyyc.com","www.jazzyyc.com","www.calgarycomedy.com","www.yukyuks.com","www.calgarysilentfilm.com",
 "www.cityofcalgary.ca","www.downtowncalgary.com","www.eaucalgary.ca","www.ucalgary.ca","www.mru.ca","www.bowvalleycollege.ca",
 "www.glenbow.org","www.contemporarycalgary.com","www.cantos.ca","www.calgaryhumanesociety.ca","www.calgaryhiking.com","www.trailsideyyc.com",
 "www.alpineclubofcanada.ca","www.albertawilderness.ca","albertawilderness.ca","www.naturecalgary.com","naturecalgary.com","www.birdscalgary.org","www.calgaryfieldnaturalists.ca",
 "www.calgarytenniscentre.com","www.calgarywinterclub.com","www.glencoe.org","www.calgarypickleball.ca","calgarypickleballclub.com","www.calgarypickleballclub.com",
 "www.calgaryboardgamecafe.com","www.hexagonboardgamecafe.com","www.goodgameboardgamecafe.com","www.drawonecafe.com","www.cardsandcoffee.ca",
 "www.westhillhurst.com","www.hillhurstsunnysidecommunity.ca","www.hsca.ca","www.bowness.ca","www.calgaryzoo.com"]
for h in HOSTS:
    base = "https://" + h
    try:
        st, ct, rb = get(base + "/robots.txt"); rp = urllib.robotparser.RobotFileParser(); rp.parse(rb.splitlines())
    except Exception as e:
        if "Name or service" in str(e) or "resolution" in str(e): print(f"{h}: no such site"); continue
        rp = None
    res = []
    for p in ["/wp-json/tribe/events/v1/events?per_page=50", "/events/?ical=1", "/events/"]:
        u = base + p
        ok = rp.can_fetch(UA, u) if rp else True
        try:
            st, ct, b = get(u)
        except Exception as e:
            res.append(f"{p} ERR {str(e)[:40]}"); continue
        if "json" in ct and '"events"' in b:
            j = json.loads(b); res.append(f"TRIBE total={j.get('total')} allowed={ok} e.g. {[e['title'][:30] for e in j['events'][:3]]}"); break
        if "BEGIN:VCALENDAR" in b:
            res.append(f"ICAL n={b.count('BEGIN:VEVENT')} allowed={ok}"); break
        ld = sum(len(re.findall(r'"@type"\s*:\s*"\w*Event"', x)) for x in re.findall(r'application/ld\+json[^>]*>(.*?)</script>', b, re.S))
        ics = re.findall(r'href="([^"]*(?:\.ics|ical=1|webcal:)[^"]*)"', b)
        res.append(f"{p} {st} ld={ld} ics={ics[:2]} allowed={ok}")
    print(f"{h}: " + " | ".join(res))
