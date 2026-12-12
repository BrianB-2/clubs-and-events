import re, json, urllib.request
UA = "clubs-and-events-bot/0.1 (+https://github.com/BrianB-2/clubs-and-events)"
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r: return r.read().decode("utf-8","replace")
c = json.loads(get("https://data.calgary.ca/resource/n625-9k5x.json"))
for r in c: r.pop("point",None); [r.pop(k) for k in list(r) if k.startswith(":@")]
print("CITY", json.dumps(c, indent=0)[:6000])
t = json.loads(get("https://heritagepark.ca/wp-json/tribe/events/v1/events?per_page=1"))
e = t["events"][0]; e.pop("description",None); e.pop("image",None)
print("TRIBE", json.dumps(e)[:3500])
s = get("https://calendar.google.com/calendar/ical/sentryboxevents%40gmail.com/public/basic.ics")
ev = re.findall(r"BEGIN:VEVENT.*?END:VEVENT", s, re.S)
print("ICS head", s[:400])
rr = [x for x in ev if "RRULE" in x]
print("ICS n", len(ev), "with RRULE", len(rr))
for x in rr[-3:] + ev[-3:]: print(x[:900]); print("---")
yrs = {}
for x in ev:
    m = re.search(r"DTSTART[^:\n]*:(\d{4})", x)
    if m: yrs[m.group(1)] = yrs.get(m.group(1),0)+1
print("years", sorted(yrs.items()))
