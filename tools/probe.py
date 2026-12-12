import urllib.request
UA = "clubs-and-events-bot/1.0 (+https://github.com/BrianB-2/clubs-and-events)"
for u in ["https://events.ucalgary.ca/robots.txt","https://events.ucalgary.ca/api/2/events?pp=3&days=60","https://events.ucalgary.ca/?ical=1",
          "https://calgarycommunities.com/events/list/?ical=1","https://calgarycommunities.com/?post_type=tribe_events&ical=1&eventDisplay=list",
          "https://calgarycommunities.com/events/page/2/?ical=1","https://calgarycommunities.com/robots.txt"]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30)
        b = r.read(400000).decode("utf-8","replace")
        print(u, r.status, r.geturl(), r.headers.get("content-type"), "VEVENT" , b.count("BEGIN:VEVENT"), b[:400].replace("\n"," | "))
    except Exception as e:
        print(u, "ERR", e)
