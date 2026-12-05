"""Hourly prices for the two Cerebras first-day market-cap events, collected through the end of the listing day.
(The general collector stops at each market's listed end date, which for Cerebras falls before the first trade.)
Output: data/polymarket_raw/cerebras_cap_long.csv with columns ts (UTC), label, p (YES price). Used by cerebras_analysis.py.
"""
import os, csv, datetime as dt
import paths
from pm_valuation_history_collector import ts, history

END = "2026-05-15T00:00:00"
EVENTS = ("cerebras-ipo-closing-market-cap", "cerebras-ipo-closing-market-cap-539")

if __name__ == "__main__":
    with open(paths.raw("valuation_markets.csv"), newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["event"] in EVENTS]
    n = 0
    with open(os.path.join(paths.RAW, "cerebras_cap_long.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts", "label", "p", "event"])
        for r in rows:
            for tt, p in history(r["yes_token"], ts(r["start"]), ts(END)):
                w.writerow([dt.datetime.fromtimestamp(tt, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S+00:00"), r["label"], p, r["event"]])
                n += 1
    print("rows", n)
