"""Cerebras (Appendix B.4): Polymarket valuation forecast vs the offer price at key moments.
Input: data/polymarket_raw/cerebras_cap_long.csv (pm_cerebras_collector.py). Outputs: cerebras_hourly_distribution.csv,
cerebras_moments.csv, cerebras_offer_benchmarks.csv."""
import numpy as np, pandas as pd
import paths
from deal import SHARES, REAL as _R
SH=SHARES['cerebras']
REAL=_R['cerebras']*1000
d=pd.read_csv(paths.raw("cerebras_cap_long.csv"),parse_dates=["ts"])
d=d[~d.label.str.startswith("No IPO")]
w=d.pivot_table(index="ts",columns="label",values="p").resample("1h",label="right",closed="left").last().ffill()
LO=["<$20B","$20B–$30B","$30B–$40B","$40B–$50B","$50B+"]; HI=["<$50B","$50B–$60B","$60B–$70B","$70B–$80B","$80B–$90B","$90B–$100B","$100B+"]
lo=w[LO].div(w[LO].sum(axis=1),axis=0)
FINE_FROM=pd.Timestamp("2026-05-12 06:00",tz="UTC")   # finer event trades from 12 May (first hours at 0.50 = no trades yet)
hi=w[HI[1:]]; hi=hi.div(hi.sum(axis=1),axis=0)
# combined distribution over $10bn buckets up to 100, plus 100+ (capped at 120 for the median)
edges=[0,20,30,40,50,60,70,80,90,100,120]
cols=["<20","20-30","30-40","40-50","50-60","60-70","70-80","80-90","90-100","100+"]
C=pd.DataFrame(index=w.index,columns=cols,dtype=float)
C[cols[:4]]=lo[LO[:4]].values
for c,h in zip(cols[4:],HI[1:]): C[c]=(lo["$50B+"]*hi[h]).where(w.index>=FINE_FROM)
C=C[w.index>=pd.Timestamp("2026-05-07 20:00",tz="UTC")]
def med(r):
    p=r.values.astype(float)
    if np.isnan(p[4:]).any():   # before the fine event: median only if below 50
        c=np.cumsum(p[:4])
        if c[-1]<.5: return np.nan
    p=np.nan_to_num(p); p=p/p.sum(); c=np.cumsum(p); k=np.searchsorted(c,.5); prev=c[k-1] if k else 0
    return edges[k]+(edges[k+1]-edges[k])*(.5-prev)/p[k]
C["median_cap_bn"]=C.apply(med,axis=1); C["p_ge50"]=lo["$50B+"]; C["p_win_60_70"]=C["60-70"]
C.to_csv(paths.out("cerebras_hourly_distribution.csv"))
def at(ts): return C.loc[:pd.Timestamp(ts,tz="UTC")].iloc[-1]
M=[("Before Bloomberg: range to be raised to $125-135 (8 May 18:59)","2026-05-08 18:58"),
   ("Before Reuters: range $150-160 (10 May 21:39)","2026-05-10 21:38"),
   ("After S-1/A: range $150-160 filed (11 May 18:00)","2026-05-11 18:00"),
   ("Before Bloomberg: guiding above range (12 May 22:08)","2026-05-12 22:07"),
   ("Eve of pricing, before Bloomberg $185 report (13 May 20:11)","2026-05-13 20:10"),
   ("Listing morning, before pre-open indications (14 May 12:00)","2026-05-14 12:00"),
   ("Hour before first trade, pre-open indications (14 May 16:00)","2026-05-14 16:58")]
rows=[]
for lab,ts in M:
    s=at(ts); m=s.median_cap_bn
    rows.append(dict(moment=lab,hour_used=str(s.name),p_cap_ge_50bn=round(s.p_ge50,3),p_win_60_70=round(s.p_win_60_70,3) if not np.isnan(s.p_win_60_70) else np.nan,
                     median_cap_bn=round(m,1) if not np.isnan(m) else np.nan,err_pct=round((m/REAL-1)*100,1) if not np.isnan(m) else np.nan))
R=pd.DataFrame(rows); R.to_csv(paths.out("cerebras_moments.csv"),index=False); pd.set_option("display.width",250); print(R.to_string())
B=pd.DataFrame([dict(benchmark=l,price=p,cap_bn=round(p*SH,1),err_pct=round((p*SH/REAL-1)*100,1)) for l,p in
   [("first range top $125",125),("raised range top $160",160),("offer $185",185)]]); print(B.to_string())
s=at("2026-05-13 20:10"); print("implied pop over offer at eve of pricing (median):",round((s.median_cap_bn/(185*SH)-1)*100,1),"% realized",round((REAL/(185*SH)-1)*100,1),"%")
B.to_csv(paths.out("cerebras_offer_benchmarks.csv"),index=False)
