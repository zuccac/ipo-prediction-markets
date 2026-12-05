"""Hourly CLOB price history for every contract of every first-day market-cap event that resolved on a listing
(listed_events.json, from the Gamma snapshot of 30 Nov 2026). Public endpoints via curl.
Writes prices.csv (event, label, t_utc, price) and brackets.csv (one row per contract)."""
import json, subprocess, csv, time
import pandas as pd
ev = {e["slug"]: e for e in json.load(open("ipo_events.json"))}
slugs = json.load(open("listed_events.json"))
def get(url):
    for _ in range(3):
        r = subprocess.run(["curl", "-s", "--compressed", "-m", "60", url], capture_output=True, text=True).stdout
        try: return json.loads(r or "{}")
        except Exception: time.sleep(2)
    return {}
meta = []
with open("prices.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["event", "label", "t_utc", "price"])
    for i, slug in enumerate(slugs):
        e = ev[slug]
        t0 = int(pd.Timestamp(e["startDate"]).timestamp()) - 86400
        t1 = int(pd.Timestamp(e.get("closedTime") or e["endDate"]).timestamp()) + 86400
        for m in e["markets"]:
            tok = json.loads(m["clobTokenIds"])[0]
            meta.append(dict(event=slug, title=e["title"], label=m.get("groupItemTitle"), threshold=m.get("groupItemThreshold"),
                             won=json.loads(m.get("outcomePrices") or "[0]")[0] in ("1", 1), volume=float(m.get("volumeNum") or 0)))
            a = t0
            while a < t1:
                b = min(a + 14 * 86400, t1)
                for p in get(f"https://clob.polymarket.com/prices-history?market={tok}&startTs={a}&endTs={b}&fidelity=60").get("history", []):
                    w.writerow([slug, m.get("groupItemTitle"), pd.Timestamp(p["t"], unit="s").strftime("%Y-%m-%d %H:%M:%S"), p["p"]])
                a = b; time.sleep(0.15)
        print(i + 1, slug, flush=True)
with open("brackets.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(meta[0])); w.writeheader(); w.writerows(meta)
print("done", len(meta), "contracts")
