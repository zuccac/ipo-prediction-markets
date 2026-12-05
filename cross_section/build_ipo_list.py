"""IPOs with a Polymarket contract on the first-day closing market cap, from the Gamma event snapshot
(ipo_events.json, pulled 30 Nov 2026). One row per company; volumes are Polymarket's reported volume
(face value of contracts traded, summed over the company's first-day market-cap events)."""
import json, re, csv, collections
ev = json.load(open("ipo_events.json"))
def first_day(t):
    t = t.lower()
    if any(x in t for x in ("end of", "share price", "up/down", "largest ipo", " or ")): return False
    return bool(re.search(r"ipo closing market cap|day 1 closing market cap|first day of trading|ipo valuation|closing market cap above", t))
def company(t):
    t = re.sub(r"^(what will |will )", "", t, flags=re.I)
    t = re.split(r"(?i)\s*(’s|'s)?\s+ipo\b", t)[0]
    return {"Maplight Therapeutics Inc": "MapLight Therapeutics", "MapLight Therapeutics Inc": "MapLight Therapeutics", "Stubhub": "StubHub", "SUJA LIFE": "Suja Life"}.get(t.strip(), t.strip())
rows = []
for e in ev:
    if not first_day(e["title"]): continue
    ms = e.get("markets") or []
    win = []
    for m in ms:
        try: op = json.loads(m.get("outcomePrices") or "[]")
        except Exception: op = []
        if op and str(op[0]) in ("1", "1.0"): win.append(str(m.get("groupItemTitle") or ""))
    ladder = "above" in e["title"].lower() or any(w.startswith(("↑", ">")) for w in win)
    status = "pending" if not e.get("closed") else ("no listing by deadline" if any("no ipo" in w.lower() for w in win) else "listed")
    rows.append(dict(company=company(e["title"]), event=e["slug"], title=e["title"], opened=str(e.get("startDate"))[:10],
                     resolved=str(e.get("closedTime") or "")[:10], volume=float(e.get("volume") or 0), n_contracts=len(ms),
                     kind="above-$X ladder" if ladder else "brackets", status=status,
                     winning=("; ".join(win) if not ladder else (max(win, key=len) if win else ""))))
by = collections.defaultdict(list)
for r in rows: by[r["company"]].append(r)
out = []
for c, rs in by.items():
    listed = [r for r in rs if r["status"] == "listed"]
    use = listed or rs
    main = max(use, key=lambda r: r["volume"])
    cur = "CNY" if "yuan" in " ".join(r["winning"] for r in rs) else ("HKD" if "HKD" in " ".join(r["winning"] for r in rs) else "USD")
    out.append(dict(company=c,
                    status="listed" if listed else ("pending" if any(r["status"] == "pending" for r in rs) else "no listing by deadline"),
                    contract_closed=max((r["resolved"] for r in listed), default=""),
                    events=len(use), contracts=sum(r["n_contracts"] for r in use),
                    volume_usd=round(sum(r["volume"] for r in use)), main_event=main["event"],
                    main_event_winning=("" if not listed else (main["winning"] if main["kind"] == "brackets" else "above-$X ladder")),
                    open_tail=bool(listed) and main["kind"] == "brackets" and bool(re.match(r"^\s*<|.*\+\s*$", main["winning"])),
                    currency=cur))
out.sort(key=lambda r: (r["status"] != "listed", -r["volume_usd"]))
with open("ipo_list.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for r in out: print(f'{r["status"]:24} {r["contract_closed"]:10} {r["volume_usd"]:>12,} {r["events"]} {r["contracts"]:>3} {r["currency"]} {r["company"]:35} {r["main_event_winning"]}')
