"""Offer-price benchmarks and the forecasts from the main bracket sets (robustness rows of Tables B1 and B2).
Inputs: data_pack/pm_hourly_<company>.csv (build_data_pack.py).
Outputs (results folder): a1_<company>_hourly.csv, a1_moments.csv, a1_offer_benchmarks.csv."""
import pandas as pd, numpy as np
import paths
from deal import SHARES as SH, REAL
EDGES={"anthropic":[0,.6,.9,1.2,1.5,1.8,2.4],"spacex":[0,1.0,1.5,2.0,2.5,3.0,3.5,4.5]}  # last edge = assumed cap of open bracket
WIN={"anthropic":"br_1.2-1.5T","spacex":"br_2.0-2.5T"}
def median_cap(row,cols,edges):
    p=row[cols].values.astype(float)
    if np.isnan(p).any() or p.sum()==0: return np.nan
    p=p/p.sum(); c=np.cumsum(p); k=np.searchsorted(c,.5)
    lo,hi=edges[k],edges[k+1]; prev=c[k-1] if k>0 else 0
    return lo+(hi-lo)*(.5-prev)/p[k]
out={}
for co in ["anthropic","spacex"]:
    h=pd.read_csv(paths.pack(f"pm_hourly_{co}.csv"),parse_dates=["ts_utc"]).set_index("ts_utc")
    cols=[c for c in h.columns if c.startswith("br_")]
    h["median_cap_T"]=h.apply(median_cap,axis=1,cols=cols,edges=EDGES[co])
    h["p_win"]=h[WIN[co]]
    out[co]=h
    h[["expected_cap_T","median_cap_T","p_win"]+cols].to_csv(paths.out(f"a1_{co}_hourly.csv"))
def at(co,ts):
    h=out[co]; s=h.loc[:pd.Timestamp(ts,tz="UTC")].iloc[-1]
    return s.name, s.expected_cap_T, s.median_cap_T, s.p_win
moments={"anthropic":[
  ("Public S-1 filed (26 Oct 13:00), before","2026-10-26 12:59"),
  ("Before Bloomberg 'waiting period ends' (9 Nov 20:30)","2026-11-09 20:29"),
  ("Before range filing (10 Nov 11:29)","2026-11-10 11:28"),
  ("After range $70-78 (10 Nov 18:00)","2026-11-10 18:00"),
  ("Eve of pricing, before Bloomberg report (18 Nov 21:09)","2026-11-18 21:08"),
  ("After pricing at $83, before first trade (19 Nov 16:48)","2026-11-19 16:47")],
 "spacex":[
  ("Public S-1 filed (20 May 20:40), before","2026-05-20 20:39"),
  ("Before S-1/A with $135 price (3 Jun 20:31)","2026-06-03 20:30"),
  ("After roadshow launch + S&P decision (5 Jun 21:00)","2026-06-05 21:00"),
  ("Before pricing (11 Jun 19:03)","2026-06-11 19:02"),
  ("After pricing, before first trade (12 Jun 15:46)","2026-06-12 15:45")]}
OFFER={"anthropic":[("range low $70",70),("range high $78",78),("offer $83",83)],"spacex":[("offer $135",135)]}
rows=[]
for co in moments:
    for lab,ts in moments[co]:
        t,e,m,pw=at(co,ts)
        rows.append(dict(company=co,moment=lab,hour_used=str(t),expected_cap_T=round(e,3),median_cap_T=round(m,3),p_winning_bracket=round(pw,3),
            realized_T=REAL[co],err_expected_pct=round((e/REAL[co]-1)*100,1),err_median_pct=round((m/REAL[co]-1)*100,1)))
R=pd.DataFrame(rows); R.to_csv(paths.out("a1_moments.csv"),index=False); print(R.to_string())
o=[]
for co in OFFER:
    for lab,px in OFFER[co]:
        cap=px*SH[co]/1000
        o.append(dict(company=co,benchmark=lab,cap_T=round(cap,3),realized_T=REAL[co],err_pct=round((cap/REAL[co]-1)*100,1)))
O=pd.DataFrame(o); O.to_csv(paths.out("a1_offer_benchmarks.csv"),index=False); print(O.to_string())
for co,px in [("anthropic",83),("spacex",135)]:
    t,e,m,pw=at(co,moments[co][-1][1]); cap=px*SH[co]/1000
    print(co,"implied pop (expected)",round((e/cap-1)*100,1),"% (median)",round((m/cap-1)*100,1),"% realized",round((REAL[co]/cap-1)*100,1),"%")
