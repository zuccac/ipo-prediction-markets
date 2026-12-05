"""Collect Hyperliquid pre-IPO perpetual prices for SpaceX, Anthropic and Cerebras (and OpenAI if listed).

Run:  python hl_preipo_perps_collector.py
Output folder: .\\perps\\  (next to this script)
  perps_markets.csv           all HIP-3 / main-dex markets whose name matches the target keywords
  perps_candles_<coin>.csv    candles: time_utc, open, high, low, close, volume, n_trades, interval
  perps_funding_<coin>.csv    hourly funding rates (if available)
  perps_log.txt               what was found and fetched

Notes
- Hyperliquid's public info endpoint (POST https://api.hyperliquid.xyz/info) keeps only the most recent
  5000 candles per interval, so 1h candles reach back only ~208 days. The script
  also pulls 4h and 1d candles, which reach further back (Cerebras perp launched 1 May 2026).
- HIP-3 coins are named "<dex>:<COIN>", e.g. "xyz:SPCX". The script discovers dexes and names itself and
  also tries a list of likely names, in case a market was renamed or delisted after the IPO.
- Standard library only (no pip install needed).
"""
import json, time, os, csv, urllib.request, urllib.error, datetime as dt

URL = "https://api.hyperliquid.xyz/info"
import paths
OUT = paths.PERPS
START = dt.datetime(2026, 4, 15, tzinfo=dt.timezone.utc)
END = dt.datetime(2026, 11, 27, tzinfo=dt.timezone.utc)
KEYWORDS = ["SPCX", "SPACEX", "SPACE", "ANTH", "ANTHROPIC", "CBRS", "CEREBRAS", "OPENAI", "OAI"]
GUESSES = ["xyz:ANT", "xyz:SPCX", "xyz:ANTH", "xyz:CBRS", "xyz:OPENAI", "xyz:SPACEX", "xyz:ANTHROPIC", "xyz:CEREBRAS"]
INTERVALS = [("1h", 3600), ("4h", 4 * 3600), ("1d", 86400)]

os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "perps_log.txt"), "a", encoding="utf-8")


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.write(s + "\n")
    LOG.flush()


def post(body, tries=5):
    data = json.dumps(body).encode()
    for k in range(tries):
        try:
            req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 * (k + 1))
                continue
            msg = e.read().decode(errors="ignore")[:200]
            log("  HTTP", e.code, json.dumps(body)[:120], msg)
            return None
        except Exception as e:
            log("  error", type(e).__name__, e)
            time.sleep(3 * (k + 1))
    return None


def ms(t):
    return int(t.timestamp() * 1000)


def discover():
    found = {}
    dexes = post({"type": "perpDexs"}) or []
    names = [""] + [d["name"] for d in dexes if isinstance(d, dict) and d.get("name")]
    log("dexes:", ", ".join(n or "(main)" for n in names))
    for dex in names:
        meta = post({"type": "meta", "dex": dex} if dex else {"type": "meta"})
        if not meta or "universe" not in meta:
            continue
        for u in meta["universe"]:
            nm = u.get("name", "")
            base = nm.split(":")[-1].upper()
            if any(k in base for k in KEYWORDS):
                coin = nm if ":" in nm or not dex else f"{dex}:{nm}"
                found[coin] = dict(coin=coin, dex=dex or "(main)", szDecimals=u.get("szDecimals"),
                                   maxLeverage=u.get("maxLeverage"), isDelisted=u.get("isDelisted", False))
    for g in GUESSES:
        found.setdefault(g, dict(coin=g, dex=g.split(":")[0], szDecimals="", maxLeverage="", isDelisted="guess"))
    with open(os.path.join(OUT, "perps_markets.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["coin", "dex", "szDecimals", "maxLeverage", "isDelisted"])
        w.writeheader()
        w.writerows(found.values())
    log("candidate markets:", ", ".join(found))
    return list(found)


def candles(coin, interval, step):
    rows, t0 = {}, ms(START)
    end = ms(END)
    while t0 < end:
        t1 = min(end, t0 + 480 * step * 1000)  # stay under the 500-per-request page
        r = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": interval, "startTime": t0, "endTime": t1}})
        if r:
            for c in r:
                rows[c["t"]] = c
        t0 = t1 + 1
        time.sleep(0.3)
    return [rows[k] for k in sorted(rows)]


def funding(coin):
    out, t0, end = {}, ms(START), ms(END)
    while t0 < end:
        r = post({"type": "fundingHistory", "coin": coin, "startTime": t0, "endTime": end})
        if not r:
            break
        for x in r:
            out[x["time"]] = x
        last = max(x["time"] for x in r)
        if last <= t0 or len(r) < 2:
            break
        t0 = last + 1
        time.sleep(0.3)
    return [out[k] for k in sorted(out)]


def main():
    import sys
    only = sys.argv[1:]
    log("\n=== run", dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "===")
    for coin in (only or discover()):
        safe = coin.replace(":", "_")
        allrows = []
        for iv, step in INTERVALS:
            c = candles(coin, iv, step)
            for x in c:
                allrows.append(dict(coin=coin, interval=iv,
                                    time_utc=dt.datetime.fromtimestamp(x["t"] / 1000, dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
                                    open=x["o"], high=x["h"], low=x["l"], close=x["c"], volume=x["v"], n_trades=x.get("n", "")))
            log(f"{coin} {iv}: {len(c)} candles" + (f" ({allrows[-len(c)]['time_utc']} .. {allrows[-1]['time_utc']})" if c else ""))
        if allrows:
            with open(os.path.join(OUT, f"perps_candles_{safe}.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(allrows[0]))
                w.writeheader()
                w.writerows(allrows)
            fr = funding(coin)
            if fr:
                with open(os.path.join(OUT, f"perps_funding_{safe}.csv"), "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["coin", "time_utc", "funding_rate", "premium"])
                    for x in fr:
                        w.writerow([coin, dt.datetime.fromtimestamp(x["time"] / 1000, dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
                                    x.get("fundingRate", ""), x.get("premium", "")])
            log(f"{coin} funding: {len(fr)} rows")
    log("done; files in", OUT)


if __name__ == "__main__":
    main()
