"""
Fetch hourly price history for ALL markets of one company listed in data/markets_index.csv
(the full 'IPO by <date>' ladder + valuation brackets).
Run:   python ladder_collector.py anthropic
                                    python ladder_collector.py spacex      (default: anthropic)
Output: data/<company>_ladder_long.csv  (ts, condition_id, question, p)
"""
import sys, time, requests, pandas as pd
import os, paths; os.chdir(paths.ROOT)   # all relative paths below (data/...) are under the project root

CLOB = "https://clob.polymarket.com"
H = {"Accept": "application/json", "User-Agent": "Academic-Research/1.0"}
COMPANY = sys.argv[1] if len(sys.argv) > 1 else "anthropic"
BAR = 60
STEP = 15 * 24 * 3600

def get(params):
    for i in range(3):
        try:
            r = requests.get(f"{CLOB}/prices-history", params=params, headers=H, timeout=30)
            if r.status_code == 422: return None
            r.raise_for_status(); return r.json()
        except Exception as e:
            print("  retry", i + 1, e); time.sleep(2)
    return None

def hist(token, start, end):
    parts = []
    for s in range(start, end, STEP):
        j = get({"market": token, "startTs": s, "endTs": min(s + STEP, end), "fidelity": BAR})
        h = (j or {}).get("history", [])
        if h: parts.append(pd.DataFrame(h))
        time.sleep(0.4)
    if not parts: return pd.DataFrame()
    d = pd.concat(parts).drop_duplicates("t")
    d["ts"] = pd.to_datetime(d["t"], unit="s", utc=True)
    return d[["ts", "p"]].sort_values("ts")

m = pd.read_csv("data/markets_index.csv")
m = m[m.company == COMPANY]
now = int(time.time())
out = []
for i, r in enumerate(m.itertuples(), 1):
    st = int(pd.Timestamp(r.start_date, tz="UTC").timestamp()) if pd.notna(r.start_date) else now - 400 * 86400
    print(f"[{i}/{len(m)}] {r.question[:70]}")
    d = hist(str(r.yes_token_id), st, now)
    print("   rows:", len(d))
    if len(d):
        d["condition_id"] = r.condition_id; d["question"] = r.question
        out.append(d)
fn = f"data/{COMPANY}_ladder_long.csv"
pd.concat(out).to_csv(fn, index=False)
print("saved", fn)
