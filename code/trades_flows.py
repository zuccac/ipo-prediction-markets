import paths
import pandas as pd, numpy as np
from trades_load import load
C=paths.RAW+__import__("os").sep
res=pd.concat([pd.read_csv(C+"valuation_markets_list.csv")[["condition_id","resolved_yes"]],
               pd.read_csv(C+"timing_markets_list.csv")[["condition_id","resolved_yes"]]]).drop_duplicates("condition_id")
R=dict(zip(res.condition_id,res.resolved_yes))
EV={"anthropic":[("2026-06-01 16:00","Confidential S-1 announced","T"),("2026-10-26 13:00","Public S-1","T"),
     ("2026-11-09 20:30","Bloomberg: waiting period ends","T"),("2026-11-10 01:22","Reuters: range leak","V"),
     ("2026-11-10 11:29","S-1/A: range $70-78","V"),("2026-11-18 21:53","Priced at $83","V"),("2026-11-19 16:48","First trade","V")],
    "spacex":[("2026-05-15 18:38","Reuters: 12 June listing target","T"),("2026-05-20 20:40","Public S-1","T"),
     ("2026-06-03 20:31","S-1/A with $135 terms","V"),("2026-06-04 22:00","S&P: no fast index entry","V"),
     ("2026-06-11 19:03","Priced at $135","V"),("2026-06-12 15:46","First trade","V")]}
out=[]; lead=[]
for co in EV:
    d=load(co); d["res"]=d.condition_id.map(R)
    if co=="anthropic": d.loc[d.event=="timing:will-anthropic-or-openai-ipo-first","res"]=1
    print(co,"unresolved markets:",d[d.res.isna()].event.unique())
    pay=np.where(d.outcome=="Yes",d.res,1-d.res)
    d["pnl"]=np.where(d.side=="BUY",(pay-d.price)*d["size"],(d.price-pay)*d["size"])
    d["grp"]=np.where(d.event.str.startswith("timing:"),"T",np.where(d.event.str.endswith("-above"),"V","other"))
    # out-of-sample skill: P&L earned in the OTHER group (T vs V), so skill isn't measured on the trades it explains
    wg=d.groupby(["wallet","grp"]).pnl.sum().unstack(fill_value=0)
    for t,lab,g in EV[co]:
        t=pd.Timestamp(t,tz="UTC"); other="V" if g=="T" else "T"
        sk=wg[other]; sk=set(sk[sk>=sk.quantile(.97)][sk>0].index)
        x=d[d.grp==g]
        for w,(a,b) in {"pre":(-3,0),"post":(0,3)}.items():
            y=x[(x.t>=t+pd.Timedelta(hours=a))&(x.t<t+pd.Timedelta(hours=b))]
            s=y[y.wallet.isin(sk)]
            out.append(dict(company=co,event=lab,market=("timing" if g=="T" else "above-ladder"),window=w,trades=len(y),
                usd_k=round(y.usd.sum()/1e3,1),wallets=y.wallet.nunique(),net_bull_k=round((y.dir*y.usd).sum()/1e3,1),
                skilled_net_k=round((s.dir*s.usd).sum()/1e3,1),skilled_share=round(s.usd.sum()/max(y.usd.sum(),1),2),
                top1=round(y.groupby("wallet").usd.sum().max()/max(y.usd.sum(),1),2) if len(y) else np.nan))
    # hourly lead-lag on the 'above' ladder & timing: does net flow of OOS-skilled wallets predict next-3h yes-price change?
    for g in ["V","T"]:
        other="V" if g=="T" else "T"; sk=wg[other]; sk=set(sk[(sk>=sk.quantile(.97))&(sk>0)].index)
        x=d[d.grp==g].copy(); x["h"]=x.t.dt.floor("h"); x["sk"]=x.wallet.isin(sk)
        for m,xm in x.groupby("condition_id"):
            if xm.usd.sum()<2e5: continue
            px=xm.groupby("h").yes_px.last().resample("h").last().ffill()
            f=xm.assign(f=xm.dir*xm.usd).groupby(["h","sk"]).f.sum().unstack(fill_value=0).reindex(px.index,fill_value=0)
            fut=px.shift(-3)-px
            df=pd.DataFrame({"fs":f.get(True,0),"fu":f.get(False,0),"fut":fut,"px":px}).dropna()
            df=df[(df.px>.03)&(df.px<.97)]
            df["co"]=co; df["grp"]=g; df["m"]=m; lead.append(df)
T=pd.DataFrame(out); T.to_csv(paths.out("trades_event_flows.csv"),index=False)
pd.set_option("display.width",250); print(T.to_string(index=False))
L=pd.concat(lead); L.to_csv(paths.out("leadlag_panel.csv"))
import statsmodels.formula.api as smf
for (co,g),z in L.groupby(["co","grp"]):
    z=z.copy(); z["fs"]/=1e4; z["fu"]/=1e4
    r=smf.ols("fut ~ fs + fu",z).fit(cov_type="cluster",cov_kwds={"groups":pd.factorize(z.m)[0]})
    print(co,g,len(z),z.m.nunique(),"skilled b=%.4f t=%.2f | other b=%.4f t=%.2f"%(r.params.fs,r.tvalues.fs,r.params.fu,r.tvalues.fu))
