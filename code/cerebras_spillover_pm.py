"""Appendix E.3: did Cerebras news move the SpaceX and Anthropic prediction markets? Same statistic and placebo as event_study_ladders.py.
Inputs: those of event_study_ladders.py. Output: cerebras_spillover_pm.csv."""
import os, numpy as np, pandas as pd
import paths
src=open(os.path.join(paths.HERE,"event_study_ladders.py"),encoding="utf-8").read().split("rows=[]")[0]; ns={}; exec(src,ns)
SER,EVall,lg,stat=ns["SER"],ns["EV"],ns["lg"],ns["stat"]
CEV=[(pd.Timestamp(t,tz="UTC"),l) for t,l in [("2026-05-08 18:59","Bloomberg: range to be raised"),("2026-05-10 21:39","Reuters: range $150-160"),
     ("2026-05-11 12:04","S-1/A: range $150-160 filed"),("2026-05-12 22:08","Bloomberg: pricing above range"),("2026-05-13 20:11","Bloomberg: priced at $185"),
     ("2026-05-14 16:59","First trade $350 (+89% vs offer)"),("2026-05-14 20:00","First-day close $311 (+68%)")]]
rows=[]
for H in (3,24):
    for name,(s,kind,co) in SER.items():
        s=s.dropna(); own=EVall[co]
        allev=np.array([e[0].value for e in own]+[e[0].value for e in CEV])
        starts=s.index[(s.index>s.index[0]+pd.Timedelta(days=2))&(s.index<s.index[-1]-pd.Timedelta(hours=H))]
        far=np.array([np.min(np.abs(allev-t.value))>48*3600e9 for t in starts])
        v0=s.reindex(starts).values; v1=s.reindex(starts+pd.Timedelta(hours=H)).values
        if kind=="prob":
            ok=~(((v0<.02)&(v1<.02))|((v0>.98)&(v1>.98))); plc=(lg(v1)-lg(v0))[far&ok]
        else: plc=(np.log(v1/v0)*100)[far]
        plc=plc[~np.isnan(plc)]
        for t,lab in CEV:
            if t<s.index[0]+pd.Timedelta(days=2) or t>s.index[-1]: continue
            x,a,b=stat(s,t,H,kind)
            if np.isnan(x): continue
            rows.append(dict(window=f"+{H}h",market=name,cerebras_event=lab,event_utc=str(t)[:16],before=round(a,4),after=round(b,4),stat=round(x,3),
                             unit="logit" if kind=="prob" else "%",p_empirical=round((np.sum(np.abs(plc)>=abs(x))+1)/(len(plc)+1),4)))
R=pd.DataFrame(rows); R.to_csv(paths.out("cerebras_spillover_pm.csv"),index=False)
pd.set_option("display.width",250,"display.max_rows",200); print(R.to_string(index=False))
print("tests",len(R),"p<=.05",(R.p_empirical<=.05).sum())
