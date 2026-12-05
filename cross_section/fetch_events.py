"""List Polymarket events tagged as IPO-related (open and closed), via the public Gamma API."""
import json, urllib.request, time
out = {}
for tag in ("ipos", "ipo"):
    for closed in ("true", "false"):
        off = 0
        while True:
            u = f"https://gamma-api.polymarket.com/events?tag_slug={tag}&closed={closed}&limit=100&offset={off}"
            try:
                d = json.load(urllib.request.urlopen(u, timeout=30))
            except Exception as e:
                print("fail", u, e); break
            if not d: break
            for e in d: out[e["id"]] = e
            off += 100
            if len(d) < 100: break
            time.sleep(0.3)
json.dump(list(out.values()), open("ipo_events.json", "w"))
print(len(out), "events")
