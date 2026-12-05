"""
Kalshi collector: finds all Kalshi markets on a company (series and events whose ticker or title match keywords),
saves a market index (titles, rules, open/close times, status, result) and hourly candlesticks for every market.
Public market data: no Kalshi account or API key needed.

Run:   python kalshi_collector.py              (anthropic and spacex)
                                    python kalshi_collector.py anthropic    (one company)
Output (data/):
  kalshi_markets_index.csv          one row per market (all companies)
  kalshi_<company>_long.csv         hourly candles: ts (UTC, end of hour), ticker, event_ticker, title,
                                    price_close (last trade), yes_bid_close, yes_ask_close, mid, volume, open_interest
  kalshi_collector_log.txt          what was found and every API problem
Prices are probabilities in 0-1 (Kalshi cents / 100).
Notes: Kalshi timing contracts settle on the company ANNOUNCING an IPO, Polymarket's on the LISTING: compare with care.
"""
import sys, time, json, datetime as dt
import requests, pandas as pd
import os, paths; os.chdir(paths.ROOT)   # all relative paths below (data/...) are under the project root


BASE = "https://api.elections.kalshi.com/trade-api/v2"
H = {"Accept": "application/json", "User-Agent": "Academic-Research/1.0"}
KEYWORDS = {"anthropic": ["ANTHROPIC", "CLAUDE"], "spacex": ["SPACEX", "SPACE X", "SPACE EXPLORATION"]}
START = dt.datetime(2025, 6, 1, tzinfo=dt.timezone.utc)      # earliest candle to ask for
CHUNK_DAYS = 100                                             # hourly candles per request: 2400 < API limit
SLEEP = 0.15
companies = [a.lower() for a in sys.argv[1:] if not a.startswith("--")] or list(KEYWORDS)
LOG = open("data/kalshi_collector_log.txt", "w", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a); print(s); LOG.write(s + "\n"); LOG.flush()

def get(path, params=None):
    for i in range(5):
        try:
            r = requests.get(BASE + path, params=params, headers=H, timeout=30)
        except Exception as e:
            log(f"  network error {path} {params}: {e}"); time.sleep(2 * (i + 1)); continue
        if r.status_code == 429:
            time.sleep(2 * (i + 1)); continue
        if r.status_code != 200:
            log(f"  HTTP {r.status_code} {path} {params}: {r.text[:300]}"); return None
        time.sleep(SLEEP); return r.json()
    log(f"  gave up {path} {params}"); return None

def paged(path, key, params=None, max_pages=500):
    out, cursor, n = [], None, 0
    while n < max_pages:
        p = dict(params or {}); p["limit"] = p.get("limit", 200)
        if cursor: p["cursor"] = cursor
        j = get(path, p)
        if not j: break
        out += j.get(key, []) or []
        cursor = j.get("cursor"); n += 1
        if n % 25 == 0: print(f"    ... {path}: {n} pages, {len(out)} items so far", flush=True)
        if not cursor: break
    return out

def matches(company, *texts):
    t = " ".join(str(x or "") for x in texts).upper()
    return any(k in t for k in KEYWORDS[company])

def num(x):
    if x is None or x == "": return None
    try: return float(x)
    except (TypeError, ValueError): return None

def vf(d, name):
    """volume / open interest: newer API versions call these '<name>_fp' (fixed-point string)"""
    if not isinstance(d, dict): return None
    v = d.get(name)
    return num(v) if v is not None else num(d.get(name + "_fp"))

def field(d, name):
    """candle sub-field as a probability 0-1: '<name>_dollars' is already in dollars, '<name>' is in cents"""
    if not isinstance(d, dict): return None
    if d.get(name + "_dollars") is not None: return num(d[name + "_dollars"])
    v = num(d.get(name)); return None if v is None else v / 100

# ---------- 1. find series and events per company
log(f"Kalshi collector, {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC, companies: {companies}")
all_series = (get("/series") or {}).get("series", []) or []
log(f"series listed: {len(all_series)}")
found = {c: {"series": set(), "events": set()} for c in companies}
for s in all_series:
    for c in companies:
        if matches(c, s.get("ticker"), s.get("title")):
            found[c]["series"].add(s.get("ticker"))
# events scan as a second route (catches series whose title does not name the company). Slow (hundreds of pages):
# run only if the series route found nothing, or if asked with --scan-events
SCAN = "--scan-events" in sys.argv or not any(found[c]["series"] for c in companies)
log("events scan: " + ("yes (slow, a few minutes)" if SCAN else "skipped (series found; use --scan-events to force)"))
events = paged("/events", "events", {"limit": 200}, max_pages=400) if SCAN else []
log(f"events listed: {len(events)}")
for e in events:
    for c in companies:
        if matches(c, e.get("event_ticker"), e.get("title"), e.get("sub_title"), e.get("series_ticker")):
            found[c]["events"].add(e.get("event_ticker"))
            if e.get("series_ticker"): found[c]["series"].add(e.get("series_ticker"))
for c in companies:
    log(f"{c}: {len(found[c]['series'])} series {sorted(found[c]['series'])}")
    log(f"{c}: {len(found[c]['events'])} events from the events scan")

# ---------- 2. markets of each series (all statuses), plus markets of matched events
rows = []
for c in companies:
    seen = set()
    for st in sorted(found[c]["series"]):
        ms = paged("/markets", "markets", {"series_ticker": st, "limit": 1000})
        if not ms:   # some settled markets may only show with an explicit status
            for status in ("settled", "closed", "open"):
                ms += paged("/markets", "markets", {"series_ticker": st, "status": status, "limit": 1000})
        for m in ms:
            if m["ticker"] in seen: continue
            seen.add(m["ticker"]); rows.append(dict(company=c, series_ticker=st, **{k: m.get(k) for k in (
                "ticker", "event_ticker", "title", "subtitle", "yes_sub_title", "no_sub_title", "status", "result",
                "open_time", "close_time", "expiration_time", "rules_primary", "rules_secondary")},
                volume=vf(m, "volume"), open_interest=vf(m, "open_interest")))
    for ev in sorted(found[c]["events"]):
        j = get(f"/events/{ev}", {"with_nested_markets": "true"})
        if not j: continue
        st = (j.get("event") or {}).get("series_ticker")
        for m in (j.get("markets") or (j.get("event") or {}).get("markets") or []):
            if m["ticker"] in seen: continue
            seen.add(m["ticker"]); rows.append(dict(company=c, series_ticker=st, **{k: m.get(k) for k in (
                "ticker", "event_ticker", "title", "subtitle", "yes_sub_title", "no_sub_title", "status", "result",
                "open_time", "close_time", "expiration_time", "rules_primary", "rules_secondary")},
                volume=vf(m, "volume"), open_interest=vf(m, "open_interest")))
    log(f"{c}: {len(seen)} markets")
idx = pd.DataFrame(rows)
if idx.empty:
    log("NO MARKETS FOUND - see data/kalshi_collector_log.txt"); sys.exit(1)
idx.to_csv("data/kalshi_markets_index.csv", index=False)
log("saved data/kalshi_markets_index.csv")
for c in companies:
    for _, r in idx[idx.company == c].iterrows():
        log(f"  {c} | {r.ticker} | {r.title} | {r.yes_sub_title} | {r.status} | result={r.result} | vol={r.volume}")

# ---------- 3. hourly candlesticks per market
def candles(series_ticker, ticker, t0, t1):
    out, a = [], t0
    while a < t1:
        b = min(a + dt.timedelta(days=CHUNK_DAYS), t1)
        j = get(f"/series/{series_ticker}/markets/{ticker}/candlesticks",
                {"start_ts": int(a.timestamp()), "end_ts": int(b.timestamp()), "period_interval": 60})
        if j is None and not out and a == t0:   # fallback route used by some API versions
            j = get(f"/markets/{ticker}/candlesticks",
                    {"start_ts": int(a.timestamp()), "end_ts": int(b.timestamp()), "period_interval": 60})
        for k in (j or {}).get("candlesticks", []) or []:
            out.append(dict(ts=pd.Timestamp(k.get("end_period_ts"), unit="s", tz="UTC"),
                            price_close=field(k.get("price"), "close"),
                            yes_bid_close=field(k.get("yes_bid"), "close"),
                            yes_ask_close=field(k.get("yes_ask"), "close"),
                            volume=vf(k, "volume"), open_interest=vf(k, "open_interest")))
        a = b
    return out

now = dt.datetime.now(dt.timezone.utc)
first_raw_logged = False
for c in companies:
    parts = []
    sub = idx[idx.company == c]
    for i, r in enumerate(sub.itertuples(), 1):
        t0 = pd.Timestamp(r.open_time).to_pydatetime() if pd.notna(r.open_time) else START
        t0 = max(t0, START)
        t1 = min(pd.Timestamp(r.close_time).to_pydatetime() + dt.timedelta(days=1), now) if pd.notna(r.close_time) else now
        cs = candles(r.series_ticker, r.ticker, t0, t1)
        log(f"[{c} {i}/{len(sub)}] {r.ticker}: {len(cs)} hourly candles")
        if cs and not first_raw_logged:   # one raw example for checking field names
            j = get(f"/series/{r.series_ticker}/markets/{r.ticker}/candlesticks",
                    {"start_ts": int(t0.timestamp()), "end_ts": int((t0 + dt.timedelta(days=3)).timestamp()), "period_interval": 60})
            log("  raw candle example: " + json.dumps(((j or {}).get("candlesticks") or [{}])[0])[:800]); first_raw_logged = True
        if cs:
            d = pd.DataFrame(cs); d["ticker"] = r.ticker; d["event_ticker"] = r.event_ticker
            d["title"] = r.title; d["yes_sub_title"] = r.yes_sub_title
            parts.append(d)
    if parts:
        D = pd.concat(parts)
        D["mid"] = (D.yes_bid_close + D.yes_ask_close) / 2
        D = D[["ts", "ticker", "event_ticker", "title", "yes_sub_title", "price_close", "yes_bid_close", "yes_ask_close",
               "mid", "volume", "open_interest"]].sort_values(["ticker", "ts"])
        D.to_csv(f"data/kalshi_{c}_long.csv", index=False)
        log(f"saved data/kalshi_{c}_long.csv: {len(D)} rows, {D.ticker.nunique()} markets, {D.ts.min()} to {D.ts.max()}")
    else:
        log(f"{c}: no candles downloaded")
log("done")
