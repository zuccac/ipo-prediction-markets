# Real-time check of contract selection (Section 3.2): for IPOs with several first-day market-cap events, which event had
# traded most by 4 p.m. New York time on the day before listing (the cut-off)? Uses only trades before the cut-off.
import json, time, urllib.parse, urllib.request, os
import pandas as pd
BASE = "https://data-api.polymarket.com"
def fetch(u):
    for i in range(4):
        try:
            req = urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "academic-research/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read())
        except Exception as e: err = e; time.sleep(2 * (i + 1))
    raise RuntimeError(f"{u}: {err}")
def trades(cid):
    rows, cur = [], None
    while True:
        q = {"condition": cid, "limit": 500}
        if cur: q["cursor"] = cur
        d = fetch(BASE + "/v2/trades?" + urllib.parse.urlencode(q)); data = d.get("data") or []
        rows += data; cur = (d.get("pagination") or {}).get("next_cursor"); time.sleep(0.2)
        if not cur or not data: return rows
EVENTS = {
 "SpaceX": ["spacex-ipo-closing-market-cap", "spacex-ipo-closing-market-cap-above", "spacex-ipo-closing-market-cap-lowest-strikes", "spacex-ipo-closing-market-cap-higher-strikes"],
 "Anthropic": ["anthropic-ipo-closing-market-cap", "anthropic-ipo-closing-market-cap-119", "anthropic-ipo-closing-market-cap-979", "anthropic-ipo-closing-market-cap-higher-strikes", "anthropic-ipo-closing-market-cap-above"],
 "Cerebras": ["cerebras-ipo-closing-market-cap", "cerebras-ipo-closing-market-cap-539"],
}
S = pd.read_csv("scores.csv"); M1 = S[S.moment == "M1"].set_index("company").t_utc
L = pd.read_csv("ipo_list.csv").set_index("company")
os.makedirs("trades", exist_ok=True); out = []
for co, slugs in EVENTS.items():
    cut = pd.Timestamp(M1[co]); cut = cut.tz_localize("UTC") if cut.tzinfo is None else cut
    for slug in slugs:
        f = f"trades/{slug}.json"
        ev = fetch("https://gamma-api.polymarket.com/events?" + urllib.parse.urlencode({"slug": slug}))
        if not ev: out.append(dict(company=co, event=slug, note="not found")); continue
        ev = ev[0]
        if not os.path.exists(f):
            allr = []
            for m in ev["markets"]:
                for t in trades(m["conditionId"]): allr.append(t)
            json.dump(allr, open(f, "w"))
        T = pd.DataFrame(json.load(open(f)))
        t = pd.to_datetime(T.timestamp, unit="s", utc=True) if len(T) else pd.Series([], dtype="datetime64[ns, UTC]")
        end = pd.to_datetime(ev.get("endDate"), utc=True) if ev.get("endDate") else None
        out.append(dict(company=co, event=slug, main=(slug == L.loc[co, "main_event"]), cutoff_utc=str(cut),
                        face_before_cutoff=round(T.loc[t <= cut, "size"].sum()) if len(T) else 0,
                        face_total=round(T["size"].sum()) if len(T) else 0, end_date=str(end)[:10],
                        open_at_cutoff=(end is None or end > cut)))
        print(out[-1], flush=True)
R = pd.DataFrame(out); R.to_csv("event_choice.csv", index=False)
for co, g in R.groupby("company", sort=False):
    g = g[g.open_at_cutoff]
    best = g.loc[g.face_before_cutoff.idxmax(), "event"]
    print(f"{co}: main event {L.loc[co,'main_event']}; most traded by the cut-off among open events: {best}; same: {best == L.loc[co,'main_event']}")
