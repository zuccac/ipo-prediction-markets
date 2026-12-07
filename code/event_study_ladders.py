"""
Event study on the full ladders, hourly, with exact event times.
Used by kalshi_vs_polymarket.py and cerebras_spillover_pm.py (which import its series and test statistic); the paper's
event study is event_study.py.
Hourly statistic: change from the last price at or before the event time to the price H hours later,
  H = 3 (short) and 24 (long). Probability markets: change in logit; expected cap: change in log (x100 = %).
  Hourly prices = hourly points of the Polymarket price-history endpoint, carried forward.
Significance: empirical p-value against all placebo windows of the same length in the same series that start
  more than 48 hours from any event of that company. Holm and Benjamini-Hochberg within each window family.
Inputs: data/anthropic_ladder_long.csv, data/spacex_ladder_long.csv (ladder_collector.py).
"""
import numpy as np, pandas as pd
import paths
EPS=.005
lg=lambda x: np.log(np.clip(x,EPS,1-EPS)/(1-np.clip(x,EPS,1-EPS)))
def load(f):
    d=pd.read_csv(f,parse_dates=["ts"]); d["q"]=d.question.str.replace("’","'"); return d
def hourly(d,pat):
    m=d[d.q.str.contains(pat,regex=True)]; assert m.condition_id.nunique()==1,(pat,m.q.unique())
    s=m.set_index("ts").p.sort_index(); s=s[~s.index.duplicated()]
    return s.resample("1h",label="right",closed="left").last().ffill()
A=load(paths.data("anthropic_ladder_long.csv")); S=load(paths.data("spacex_ladder_long.csv"))
ABR={r"less than 0\.6T":.5,r"between 0\.6T and 0\.9T":.75,r"between 0\.9T and 1\.2T":1.05,r"between 1\.2T and 1\.5T":1.35,r"between 1\.5T and 1\.8T":1.65,r"1\.8T or greater":2.0}
SBR={r"less than \$1\.0T at market close on IPO day":.8,r"between \$1\.0T and \$1\.5T at market close on IPO day":1.25,r"between \$1\.5T and \$2\.0T at market close on IPO day":1.75,
     r"between \$2\.0T and \$2\.5T at market close on IPO day":2.25,r"between \$2\.5T and \$3\.0T at market close on IPO day":2.75,
     r"between \$3\.0T and \$3\.5T at market close on IPO day":3.25,r"at least \$3\.5T at market close on IPO day":3.75}
def cap(d,br):
    B=pd.DataFrame({k:hourly(d,k) for k in br}).dropna(); Bn=B.div(B.sum(axis=1),axis=0)
    return (Bn*pd.Series(br)).sum(axis=1)
SER={  # name: (series, kind, company)
 "Anthropic: expected cap":(cap(A,ABR),"cap","A"),
 "Anthropic: IPO before 2027":(hourly(A,r"^Anthropic IPO before 2027\?"),"prob","A"),
 "Anthropic: IPO by 30 Nov 2026":(hourly(A,r"IPO by November 30, 2026"),"prob","A"),
 "Anthropic: lists before OpenAI":(hourly(A,r"Anthropic or OpenAI IPO first"),"prob","A"),
 "SpaceX: expected cap":(cap(S,SBR),"cap","S"),
 "SpaceX: IPO by 15 Jun 2026":(hourly(S,r"IPO by June 15, 2026"),"prob","S"),
 "SpaceX: IPO by 30 Jun 2026":(hourly(S,r"IPO by June 30, 2026"),"prob","S")}
EV={"A":[("2026-06-01 16:00","Confidential S-1 announced","news"),("2026-10-14 22:26","Investor day (Reuters)","news"),
         ("2026-10-26 13:00","Public S-1","filing"),("2026-11-02 14:24","S-1/A with Q3 financials","filing"),
         ("2026-11-09 20:30","Bloomberg: waiting period ends","news"),("2026-11-10 01:22","Reuters: retracted $70-80 range","news"),
         ("2026-11-10 11:29","S-1/A: range $70-78","filing"),("2026-11-17 11:26","S-1/A no. 3","filing"),
         ("2026-11-18 21:09","Priced at $83 (Bloomberg)","news"),("2026-11-19 16:48","First trade","market")],
    "S":[("2026-04-01 15:21","Confidential S-1 reported","news"),("2026-05-20 20:40","Public S-1","filing"),
         ("2026-06-03 20:31","S-1/A with $135 terms","filing"),("2026-06-04 13:20","Roadshow video","news"),
         ("2026-06-04 22:00","S&P: no fast entry","news"),("2026-06-11 19:03","Priced at $135","filing"),("2026-06-12 15:46","First trade","market")]}
EV={c:[(pd.Timestamp(t,tz="UTC"),l,k) for t,l,k in v] for c,v in EV.items()}
def val(s,t):
    x=s.loc[:t]; return x.iloc[-1] if len(x) else np.nan
def stat(s,t,H,kind):
    v0=val(s,t); v1=val(s,t+pd.Timedelta(hours=H))
    if np.isnan(v0) or np.isnan(v1): return np.nan,v0,v1
    if kind=="prob":
        if (v0<.02 and v1<.02) or (v0>.98 and v1>.98): return np.nan,v0,v1
        return lg(v1)-lg(v0),v0,v1
    return np.log(v1/v0)*100,v0,v1
rows=[]
for H,wname in [(3,"+3h"),(24,"+24h")]:
    for name,(s,kind,co) in SER.items():
        ev=EV[co]; s=s.dropna()
        starts=s.index[(s.index>s.index[0]+pd.Timedelta(days=2))&(s.index<s.index[-1]-pd.Timedelta(hours=H))]
        evt=np.array([e[0].value for e in ev])
        far=np.array([np.min(np.abs(evt-t.value))>48*3600e9 for t in starts])
        sv=s.reindex(starts); sv1=s.reindex(starts+pd.Timedelta(hours=H))
        if kind=="prob":
            ok=~(((sv.values<.02)&(sv1.values<.02))|((sv.values>.98)&(sv1.values>.98)))
            plc=(lg(sv1.values)-lg(sv.values))[far&ok]
        else: plc=(np.log(sv1.values/sv.values)*100)[far]
        plc=plc[~np.isnan(plc)]
        for t,lab,typ in ev:
            if t<s.index[0]+pd.Timedelta(days=2) or t>s.index[-1]: continue
            x,v0,v1=stat(s,t,H,kind)
            if np.isnan(x): continue
            p=(np.sum(np.abs(plc)>=abs(x))+1)/(len(plc)+1)
            rows.append(dict(window=wname,market=name,event=lab,type=typ,event_utc=str(t)[:16],before=round(v0,4),after=round(v1,4),
                stat=round(x,3),unit="logit chg" if kind=="prob" else "% chg",n_placebo=len(plc),placebo_sd=round(plc.std(),3),p_empirical=round(p,4),_p=p))
R=pd.DataFrame(rows)
def holm(p):
    p=np.asarray(p); m=len(p); o=np.argsort(p); a=np.empty(m); a[o]=np.minimum(1,np.maximum.accumulate((m-np.arange(m))*p[o])); return a
def bh(p):
    p=np.asarray(p); m=len(p); o=np.argsort(p); a=np.empty(m); a[o]=np.minimum(1,np.minimum.accumulate((p[o]*m/(np.arange(m)+1))[::-1])[::-1]); return a
for w,g in R.groupby("window"):
    R.loc[g.index,"p_holm"]=holm(g._p).round(3); R.loc[g.index,"p_bh"]=bh(g._p).round(3)
R=R.drop(columns="_p"); R.to_csv(paths.out("event_study_ladders_hourly.csv"),index=False)
pd.set_option("display.width",260,"display.max_rows",200)
for w,g in R.groupby("window",sort=False):
    print(f"\n=== {w}"); print(g.drop(columns=["window","unit","n_placebo"]).to_string(index=False))
    print(f"{len(g)} tests; p<=.05 raw {int((g.p_empirical<=.05).sum())}, BH {int((g.p_bh<=.05).sum())}, Holm {int((g.p_holm<=.05).sum())}")

