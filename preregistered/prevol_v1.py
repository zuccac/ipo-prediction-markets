# Volume traded before 4 p.m. NY on the day before listing (M1), from Polymarket v2 trades, for each scored IPO's main event.
import json, time, urllib.parse, urllib.request, gzip, os, sys
import pandas as pd
BASE="https://data-api.polymarket.com"
def fetch(u):
    for i in range(4):
        try:
            req=urllib.request.Request(u,headers={"Accept":"application/json","User-Agent":"academic-research/1.0"})
            with urllib.request.urlopen(req,timeout=60) as r: return json.loads(r.read())
        except Exception as e: err=e; time.sleep(2*(i+1))
    raise RuntimeError(f"{u}: {err}")
def trades(cid):
    rows,cur=[],None
    while True:
        q={"condition":cid,"limit":500}
        if cur: q["cursor"]=cur
        d=fetch(BASE+"/v2/trades?"+urllib.parse.urlencode(q)); data=d.get("data") or []
        rows+=data; cur=(d.get("pagination") or {}).get("next_cursor"); time.sleep(0.2)
        if not cur or not data: return rows
L=pd.read_csv("ipo_polymarket_list_v1.csv").set_index("company")
S=pd.read_csv("scores_all_v6.csv"); M1=S[S.moment=="M1"].set_index("company").t_utc
out=[]
for co in M1.index:
    slug=L.loc[co,"main_event"]; f=f"trades/{slug}.json"
    if not os.path.exists(f):
        ev=fetch("https://gamma-api.polymarket.com/events?"+urllib.parse.urlencode({"slug":slug}))[0]
        allr=[]
        for m in ev["markets"]:
            for t in trades(m["conditionId"]): t["_label"]=m.get("groupItemTitle") or m.get("question"); allr.append(t)
        json.dump(allr,open(f,"w"))
    T=pd.DataFrame(json.load(open(f)))
    if T.empty: out.append(dict(company=co,n=0)); continue
    T["t"]=pd.to_datetime(T.timestamp,unit="s",utc=True); T["usd"]=T["size"]*T["price"]
    m1=pd.Timestamp(M1[co]).tz_localize("UTC") if pd.Timestamp(M1[co]).tzinfo is None else pd.Timestamp(M1[co])
    pre=T[T.t<=m1]
    out.append(dict(company=co,n_trades=len(T),n_pre=len(pre),face_all=T["size"].sum(),face_pre=pre["size"].sum(),
                    usd_all=T.usd.sum(),usd_pre=pre.usd.sum(),first=T.t.min(),last=T.t.max(),gamma_vol=L.loc[co,"volume_usd"]))
    print(co,len(T),len(pre),round(pre["size"].sum()),flush=True)
pd.DataFrame(out).to_csv("prevol_v1.csv",index=False)
