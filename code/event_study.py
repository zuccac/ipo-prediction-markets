"""Hourly event study (Table C1 and Appendix C.3).
Event times (Appendix A.4): filings at their EDGAR acceptance time; news at the time on the publisher's website
(Reuters range report 01:22 UTC on 10 November; Anthropic's pricing as first reported by Bloomberg at 21:09 UTC on 18 November;
Bloomberg, 9 November, 20:30 UTC, the updated version), except the Reuters SpaceX report of 15 May, which is dated by
the first trade of the price move (18:38 UTC; Reuters gives 18:45).
Valuation: log median of the most liquid ladders (Anthropic higher-strike brackets, SpaceX 'above $X' ladder);
timing: logit of hourly prices. Statistic: change from the last hourly value at or before the event to H hours later
(H = 3, 24). Placebo windows: (a) all windows starting more than 48 hours from any event; (b) as (a), matched on time
to listing (window start within [0.5x, 2x] of the event's days to the first trade, at least the last 14 days);
(c) as (b) but non-overlapping (one start every H hours). Holm and Benjamini-Hochberg within the main family per
horizon, using (b). Exploratory events (found after a price move) are tested but kept out of the correction."""
import sys, numpy as np, pandas as pd
import paths; from series import load
S=load(); T=S["timing"]
EPS=.005; lg=lambda x: np.log(np.clip(x,EPS,1-EPS)/(1-np.clip(x,EPS,1-EPS)))
LIST={"A":pd.Timestamp("2026-11-19 16:48",tz="UTC"),"S":pd.Timestamp("2026-06-12 15:46",tz="UTC")}
SER={"Anthropic: median first-day cap":(S["ant"],"cap","A"),
     "Anthropic: IPO before 2027":(T["Anthropic IPO before 2027?"],"prob","A"),
     "Anthropic: IPO by 30 Nov":(T["Will Anthropic IPO by November 30, 2026?"],"prob","A"),
     "Anthropic: lists before OpenAI":(T["Will Anthropic or OpenAI IPO first?"],"prob","A"),
     "SpaceX: median first-day cap":(S["spx"],"cap","S"),
     "SpaceX: IPO by 15 Jun":(T["Will SpaceX IPO by June 15, 2026?"],"prob","S"),
     "SpaceX: IPO by 30 Jun":(T["Will SpaceX IPO by June 30, 2026?"],"prob","S")}
EV={"A":[("2026-06-01 16:00","Confidential S-1 announced","news",0),("2026-10-14 22:26","Investor day (Reuters)","news",0),
         ("2026-10-26 13:00","Public S-1","filing",0),("2026-11-02 14:24","S-1/A with Q3 financials","filing",0),
         ("2026-11-09 20:30","Bloomberg: waiting period ends","news",1),("2026-11-10 01:22","Reuters: range leak","news",0),
         ("2026-11-10 11:29","S-1/A: range $70-78","filing",0),("2026-11-17 11:26","S-1/A no. 3","filing",0),
         ("2026-11-18 21:09","Priced at $83","news",0),("2026-11-19 16:48","First trade","market",0)],
    "S":[("2026-04-01 15:21","Confidential S-1 reported","news",0),("2026-05-15 18:38","Reuters: 12 June listing target","news",1),
         ("2026-05-20 20:40","Public S-1","filing",0),("2026-06-03 20:31","S-1/A with $135 terms","filing",0),
         ("2026-06-04 13:20","Roadshow video","news",0),("2026-06-04 22:00","S&P: no fast index entry","news",0),
         ("2026-06-11 19:03","Priced at $135","filing",0),("2026-06-12 15:46","First trade","market",0)]}
EV={c:[(pd.Timestamp(t,tz="UTC"),l,k,x) for t,l,k,x in v] for c,v in EV.items()}
def chg(s,t0,t1,kind):
    a=s.loc[:t0]; b=s.loc[:t1]
    if not len(a) or not len(b): return np.nan,np.nan,np.nan
    v0,v1=a.iloc[-1],b.iloc[-1]
    if kind=="prob":
        if (v0<.02 and v1<.02) or (v0>.98 and v1>.98): return np.nan,v0,v1
        return lg(v1)-lg(v0),v0,v1
    return 100*np.log(v1/v0),v0,v1
def holm(p):
    p=np.asarray(p); m=len(p); o=np.argsort(p); a=np.empty(m); a[o]=np.minimum(1,np.maximum.accumulate((m-np.arange(m))*p[o])); return a
def bh(p):
    p=np.asarray(p); m=len(p); o=np.argsort(p); a=np.empty(m); a[o]=np.minimum(1,np.minimum.accumulate((p[o]*m/(np.arange(m)+1))[::-1])[::-1]); return a
rows=[]
for H in (3,24):
    for name,(s,kind,co) in SER.items():
        s=s.dropna(); s=s[s.index<=LIST[co]+pd.Timedelta(hours=30)]
        evt=np.array([e[0].value for e in EV[co]])
        st=s.index[(s.index>s.index[0]+pd.Timedelta(days=2))&(s.index<min(s.index[-1],LIST[co])-pd.Timedelta(hours=H))]
        far=np.array([np.min(np.abs(evt-t.value))>48*3600e9 for t in st])
        v0=s.reindex(st).values; v1=s.reindex(st+pd.Timedelta(hours=H)).values
        if kind=="prob":
            x=lg(v1)-lg(v0); ok=~(((v0<.02)&(v1<.02))|((v0>.98)&(v1>.98)))
        else: x=100*np.log(v1/v0); ok=np.ones(len(x),bool)
        good=far&ok&~np.isnan(x)
        ttl=np.array([(LIST[co]-t).total_seconds()/86400 for t in st])
        for t,lab,typ,expl in EV[co]:
            if t<s.index[0]+pd.Timedelta(days=2) or t>s.index[-1]: continue
            stat,b0,b1=chg(s,t,t+pd.Timedelta(hours=H),kind)
            if np.isnan(stat): continue
            d=max((LIST[co]-t).total_seconds()/86400,0)
            lo,hi=(0.5*d,2*d) if d>=14 else (0,14)
            mt=good&(ttl>=lo)&(ttl<=hi)
            idx=np.where(mt)[0]; nov=idx[np.r_[True,np.diff(idx)>=H]] if len(idx) else idx
            # thin non-overlapping: greedy
            keep=[];last=-10**9
            for i in idx:
                if i-last>=H: keep.append(i); last=i
            keep=np.array(keep,int)
            P=lambda arr:(np.sum(np.abs(arr)>=abs(stat))+1)/(len(arr)+1)
            rows.append(dict(horizon=f"+{H}h",market=name,event=lab,type=typ,exploratory=bool(expl),event_utc=str(t)[:16],
                before=round(b0,4),after=round(b1,4),stat=round(stat,2),unit="logit" if kind=="prob" else "% (log)",
                n_all=int(good.sum()),p_all=round(P(x[good]),4),n_matched=int(mt.sum()),p_matched=round(P(x[mt]),4),
                n_nonoverlap=len(keep),p_nonoverlap=round(P(x[keep]),4) if len(keep) else np.nan))
R=pd.DataFrame(rows)
for h,g in R.groupby("horizon"):
    c=g[~g.exploratory]
    R.loc[c.index,"p_holm"]=holm(c.p_matched).round(3); R.loc[c.index,"p_bh"]=bh(c.p_matched).round(3)
R.to_csv(paths.out("event_study_hourly.csv"),index=False)
pd.set_option("display.width",250,"display.max_rows",300,"display.max_columns",30)
for h,g in R.groupby("horizon",sort=False):
    print(f"\n=== {h}: {len(g)} tests, confirmatory {int((~g.exploratory).sum())}")
    print(g[["market","event","exploratory","before","after","stat","p_all","n_matched","p_matched","p_nonoverlap","p_holm","p_bh"]].to_string(index=False))
    c=g[~g.exploratory]; print("raw p<=.05 (matched):",int((c.p_matched<=.05).sum()),"BH:",int((c.p_bh<=.05).sum()),"Holm:",int((c.p_holm<=.05).sum()))
