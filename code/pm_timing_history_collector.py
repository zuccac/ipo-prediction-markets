"""Hourly price histories (YES token) for the IPO-timing markets in data/polymarket_raw/timing_markets_list.csv.
Tokens are looked up in the Gamma event records (snapshot ipo_events_raw.json(.gz) if present, else the live API).
Output: data/polymarket_raw/timing_prices_hourly.csv
  columns: company, event, question, t_unix, time_utc, price_yes
Collection stops shortly after each first trade (Anthropic 19 Nov 2026 18:00 UTC, SpaceX 12 Jun 2026 17:00 UTC).
"""
import os, csv, json, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import paths
from pm_market_lists_builder import event
from pm_valuation_history_collector import ts, history

CAP = {"anthropic": "2026-11-19T18:00:01", "spacex": "2026-06-12T17:00:01"}


def token(r):
    for m in event(r["event"])["markets"]:
        if m.get("conditionId") == r["condition_id"]:
            return json.loads(m["clobTokenIds"])[0]
    return ""


def job(r):
    tok = token(r)
    if not tok:
        return r, []
    return r, history(tok, ts(r["start"]), min(ts(r["end"]), ts(CAP[r["company"]])))


if __name__ == "__main__":
    with open(paths.raw("timing_markets_list.csv"), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    t = time.time()
    n = 0
    with ThreadPoolExecutor(8) as ex, open(os.path.join(paths.RAW, "timing_prices_hourly.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["company", "event", "question", "t_unix", "time_utc", "price_yes"])
        for r, h in ex.map(job, rows):
            n += len(h)
            for tt, p in h:
                w.writerow([r["company"], r["event"], r["question"], tt,
                            dt.datetime.fromtimestamp(tt, dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), p])
    print("rows", n, "secs", round(time.time() - t))
