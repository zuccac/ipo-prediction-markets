import sys, re, numpy as np, pandas as pd
import paths; from series import load, hourly_wide
S=load(); T=S["timing"]; d=S["raw"]
LIST={"anthropic":pd.Timestamp("2026-11-19 16:48",tz="UTC"),"spacex":pd.Timestamp("2026-06-12 15:46",tz="UTC")}
# ---- timing ladders: Brier and log score by days before min(deadline, listing)
mm=pd.read_csv(paths.raw("timing_markets_list.csv"))
mm=mm[mm.event.isin(["anthropic-ipo-by","spacex-ipo-by"])]
mon={m:i for i,m in enumerate(["January","February","March","April","May","June","July","August","September","October","November","December"],1)}
rows=[]
for _,r in mm.iterrows():
    q=r.question; m=re.search(r"by (\w+) (\d+), (\d{4})",q); dl=pd.Timestamp(int(m.group(3)),mon[m.group(1)],int(m.group(2)),23,59,tz="US/Eastern").tz_convert("UTC")
    s=T[q].dropna(); y=int(r.resolved_yes=="1" or r.resolved_yes==1)
    ref=min(dl,LIST[r.company])
    for h in (60,30,14,7,3,1):
        t=ref-pd.Timedelta(days=h)
        if s.index.min()>t: continue
        p=s.loc[:t].iloc[-1]; rows.append(dict(company=r.company,deadline=dl.date(),outcome=y,horizon=h,price=p))
C=pd.DataFrame(rows); C["brier"]=(C.price-C.outcome)**2; C["log"]=-np.log(np.clip(np.where(C.outcome==1,C.price,1-C.price),1e-3,1))
tim=C.groupby(["company","horizon"]).agg(n=("price","size"),brier=("brier","mean"),log_score=("log","mean")).round(3).reset_index()
print(tim.to_string(index=False))
# reliability: pool all market-days (daily obs at 20:00 UTC), bins
rel=[]
for _,r in mm.iterrows():
    q=r.question; m=re.search(r"by (\w+) (\d+), (\d{4})",q); dl=pd.Timestamp(int(m.group(3)),mon[m.group(1)],int(m.group(2)),23,59,tz="US/Eastern").tz_convert("UTC")
    s=T[q].dropna(); ref=min(dl,LIST[r.company]); y=int(r.resolved_yes in ("1",1))
    s=s[s.index<ref-pd.Timedelta(hours=12)].resample("1D").last().dropna()
    for p in s.values: rel.append((r.company,p,y))
R=pd.DataFrame(rel,columns=["company","p","y"]); R["bin"]=pd.cut(R.p,[0,.1,.3,.5,.7,.9,1.0],include_lowest=True)
relt=R.groupby("bin",observed=True).agg(n=("y","size"),mean_price=("p","mean"),freq_yes=("y","mean")).round(3).reset_index()
print(relt.to_string(index=False))
# ---- valuation: ranked probability score and P(winning bracket) by days before first trade
def dist_at(ev,cols,t):
    w=hourly_wide(d[d.event==ev]); w=w.loc[:t]
    if not len(w): return None
    p=w[cols].iloc[-1]; return (p/p.sum()).values
VAL={"anthropic":("anthropic-ipo-closing-market-cap-higher-strikes",["<$1.25T","$1.25–$1.5T","$1.5–$1.75T","$1.75–$2.0T","$2.0–$2.25T","$2.25–$2.5T","$2.5–$2.75T","$2.75–$3.0T","$3.0T+"],1),
     "spacex":("spacex-ipo-closing-market-cap",["<1.0T","1.0T-1.5T","1.5T-2.0T","2.0T-2.5T","2.5T-3.0T","3.0T-3.5T","3.5T+"],3)}
vr=[]
for co,(ev,cols,win) in VAL.items():
    K=len(cols); o=np.zeros(K); o[win]=1; O=np.cumsum(o)
    for h in (60,30,14,7,3,1,0.25):
        t=LIST[co]-pd.Timedelta(days=h); p=dist_at(ev,cols,t)
        if p is None or np.isnan(p).any(): continue
        rps=np.sum((np.cumsum(p)-O)**2)/(K-1); u=np.ones(K)/K; rpsu=np.sum((np.cumsum(u)-O)**2)/(K-1)
        vr.append(dict(company=co,days_before=h,p_winning=round(p[win],3),rps=round(rps,3),rps_uniform=round(rpsu,3),log_score=round(-np.log(max(p[win],1e-3)),3)))
V=pd.DataFrame(vr); print(V.to_string(index=False))
tim.to_csv(paths.out("calibration_timing.csv"),index=False); relt.to_csv(paths.out("calibration_reliability.csv"),index=False); V.to_csv(paths.out("calibration_valuation.csv"),index=False)
