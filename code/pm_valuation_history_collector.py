"""Hourly price histories (YES token) for every market in data/polymarket_raw/valuation_markets.csv.
Source: Polymarket CLOB prices-history endpoint, 14-day windows, fidelity 60 minutes (last price at or before each hour).
Output: data/polymarket_raw/valuation_prices_hourly_raw.csv
  columns: company, event, label, condition_id, t_unix, time_utc, price_yes
Collection ends at the cap dates below (a few days after each listing); the "closes below IPO price" event runs to 26 Nov 2026.
Run pm_market_lists_builder.py first.
"""
import os, sys, csv, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import paths
from pmget import get

CAP = {"anthropic": "2026-11-22", "spacex": "2026-06-16", "cerebras": "2026-05-16"}


def ts(s):
    return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")[:19]).replace(tzinfo=dt.timezone.utc).timestamp())


def history(token, a, b):
    out = {}
    t0 = a
    while t0 < b:
        t1 = min(t0 + 14 * 86400, b)
        try:
            d = get(f"https://clob.polymarket.com/prices-history?market={token}&startTs={t0}&endTs={t1}&fidelity=60")
            for x in d.get("history", []):
                out[x["t"]] = x["p"]
        except Exception as e:
            print("ERR", token[:12], e, file=sys.stderr)
        t0 = t1
    return sorted(out.items())


def job(r):
    if not r["yes_token"] or not r["start"]:
        return r, []
    a = ts(r["start"])
    b = min(ts(r["end"]) if r["end"] else 10 ** 10, ts(CAP[r["company"]] + "T00:00:00"))
    if "closes-below" in r["event"]:
        b = ts("2026-11-26T00:00:00")
    return r, history(r["yes_token"], a, b)


if __name__ == "__main__":
    with open(paths.raw("valuation_markets.csv"), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    t = time.time()
    n = 0
    with ThreadPoolExecutor(12) as ex, open(os.path.join(paths.RAW, "valuation_prices_hourly_raw.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["company", "event", "label", "condition_id", "t_unix", "time_utc", "price_yes"])
        for r, h in ex.map(job, rows):
            n += len(h)
            for tt, p in h:
                w.writerow([r["company"], r["event"], r["label"], r["condition_id"], tt,
                            dt.datetime.fromtimestamp(tt, dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), p])
    print("rows", n, "secs", round(time.time() - t))
