"""
Polymarket trade-level collector.

Run:
    python pm_trades_collector.py                # all three companies
    python pm_trades_collector.py cerebras       # one company (cerebras | spacex | anthropic)

Needs, in the same folder:
    valuation_markets_list.csv   (from pm_market_lists_builder.py)
    timing_markets_list.csv      (optional; adds the 28 IPO-timing markets)
    pm_markets.csv               (optional; older timing-market list)

Writes:
    trades_<company>.csv  one row per trade: condition_id, event, label, time_utc,
                          wallet, side, outcome, price, size, tx hash, and any other
                          field the API returns
    trades_log.txt        rows per market and any errors

Standard library only. Tries the v2 endpoint (cursor paging) first and falls back to v1
(offset paging, capped at 10,000 rows per market; markets that hit the cap are flagged
in the log).
"""
import csv, gzip, io, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://data-api.polymarket.com"
PAGE = 500
PAUSE = 0.25          # seconds between requests, to stay polite
import paths
HERE = paths.ROOT        # trades_<company>.csv and trades_log.txt are written here
LISTS = paths.RAW        # market lists are read from data/polymarket_raw


def fetch(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                       "Accept-Encoding": "gzip",
                                                       "User-Agent": "academic-research/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return json.loads(raw)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                raise
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    raise RuntimeError("failed after retries: " + url)


def trades_v2(cid):
    rows, cursor = [], None
    while True:
        q = {"condition": cid, "limit": PAGE}
        if cursor:
            q["cursor"] = cursor
        d = fetch(BASE + "/v2/trades?" + urllib.parse.urlencode(q))
        data = d.get("data") or []
        rows += data
        cursor = (d.get("pagination") or {}).get("next_cursor")
        time.sleep(PAUSE)
        if not cursor or not data:
            return rows, False


def trades_v1(cid):
    rows, off = [], 0
    while True:
        q = {"market": cid, "limit": PAGE, "offset": off, "takerOnly": "false"}
        try:
            data = fetch(BASE + "/trades?" + urllib.parse.urlencode(q))
        except urllib.error.HTTPError as e:
            if e.code == 400 and off >= 10000:
                return rows, True          # offset cap reached
            raise
        if isinstance(data, dict):
            data = data.get("data") or []
        rows += data
        time.sleep(PAUSE)
        if len(data) < PAGE:
            return rows, False
        off += PAGE
        if off >= 10000:
            return rows, True


def load_markets(company):
    mk = []
    with open(os.path.join(LISTS, "valuation_markets_list.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            mk.append((r["company"], r["condition_id"], r["event"], r["label"] or r["question"]))
    p2 = os.path.join(LISTS, "timing_markets_list.csv")
    if os.path.exists(p2):
        with open(p2, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                mk.append((r["company"], r["condition_id"], "timing:" + r["event"], r["label"] or r["question"]))
    p = os.path.join(paths.DATAPACK, "pm_markets.csv")
    if os.path.exists(p):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["company"] in ("anthropic", "spacex", "cerebras"):
                    mk.append((r["company"], r["condition_id"], "timing:" + r["code"], r["question"]))
    seen, out = set(), []
    for m in mk:
        if m[1] and m[1] not in seen and (company in (None, m[0])):
            seen.add(m[1]); out.append(m)
    return out


def main():
    company = sys.argv[1].lower() if len(sys.argv) > 1 else None
    markets = load_markets(company)
    print(f"{len(markets)} markets to collect")
    use_v2 = True
    by_co, log = {}, []
    for i, (co, cid, ev, label) in enumerate(markets, 1):
        try:
            if use_v2:
                try:
                    rows, capped = trades_v2(cid)
                except urllib.error.HTTPError as e:
                    print("v2 not available (HTTP %s); switching to v1" % e.code)
                    use_v2 = False
                    rows, capped = trades_v1(cid)
            else:
                rows, capped = trades_v1(cid)
        except Exception as e:
            log.append(f"ERROR {co} {ev} {label} {cid}: {e}")
            print(log[-1]); continue
        for r in rows:
            ts = r.get("timestamp") or r.get("match_time") or r.get("time")
            try:
                ts = float(ts); ts = ts / 1000 if ts > 1e11 else ts
                r["time_utc"] = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                r["time_utc"] = ""
            r.update({"q_company": co, "q_condition_id": cid, "q_event": ev, "q_label": label})
        by_co.setdefault(co, []).extend(rows)
        log.append(f"{co}\t{ev}\t{label}\t{len(rows)} trades" + ("\tHIT 10,000 CAP: incomplete" if capped else ""))
        print(f"[{i}/{len(markets)}] {log[-1]}")
    for co, rows in by_co.items():
        keys = ["q_company", "q_event", "q_label", "q_condition_id", "time_utc"]
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        fn = os.path.join(HERE, f"trades_{co}.csv")
        with open(fn, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()})
        print(f"wrote {fn}: {len(rows)} trades")
    with open(os.path.join(HERE, "trades_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log))


if __name__ == "__main__":
    main()
