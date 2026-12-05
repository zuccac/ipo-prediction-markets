# Alternative skill definitions for the lead-lag test (Section 5.4):
# A) top 3% by taker P&L in the other market group (baseline)
# B) top 3% by return on capital (P&L / dollars traded) in the other group, min $1,000 traded
# C) top 3% by hit rate (share of dollars on the correct side) in the other group, min 20 trades
import paths
import pandas as pd, numpy as np, statsmodels.formula.api as smf
from trades_load import load
C=paths.RAW+__import__("os").sep
res=pd.concat([pd.read_csv(C+"valuation_markets_list.csv")[["condition_id","resolved_yes"]],pd.read_csv(C+"timing_markets_list.csv")[["condition_id","resolved_yes"]]]).drop_duplicates("condition_id")
R=dict(zip(res.condition_id,res.resolved_yes)); rows=[]
for co in ["anthropic","spacex"]:
    d=load(co); d["res"]=d.condition_id.map(R)
    if co=="anthropic": d.loc[d.event=="timing:will-anthropic-or-openai-ipo-first","res"]=1
    pay=np.where(d.outcome=="Yes",d.res,1-d.res)
    d["pnl"]=np.where(d.side=="BUY",(pay-d.price)*d["size"],(d.price-pay)*d["size"])
    d["right"]=(d.pnl>0)*d.usd
    d["grp"]=np.where(d.event.str.startswith("timing:"),"T",np.where(d.event.str.endswith("-above"),"V","other"))
    g=d.groupby(["wallet","grp"]).agg(pnl=("pnl","sum"),usd=("usd","sum"),n=("pnl","size"),right=("right","sum"))
    for G in ["V","T"]:
        O="V" if G=="T" else "T"; w=g.xs(O,level="grp")
        allw=pd.Series(0.0,index=d.wallet.unique()); A=allw.add(w.pnl,fill_value=0)
        defs={"A: profit (top 3%)":A,"B: return on capital, top 10%, min $1k":(w.pnl/w.usd)[w.usd>=1000],"C: hit rate, top 10%, min 20 trades":(w.right/w.usd)[w.n>=20]}
        x=d[d.grp==G].copy(); x["h"]=x.t.dt.floor("h")
        for name,s in defs.items():
            q=.97 if name.startswith("A") else .90; sk=set(s[(s>=s.quantile(q))&(s>0)].index); x["sk"]=x.wallet.isin(sk); L=[]
            for m,xm in x.groupby("condition_id"):
                if xm.usd.sum()<2e5: continue
                px=xm.groupby("h").yes_px.last().resample("h").last().ffill()
                f=xm.assign(f=xm.dir*xm.usd).groupby(["h","sk"]).f.sum().unstack(fill_value=0).reindex(px.index,fill_value=0)
                df=pd.DataFrame({"fs":f.get(True,0)/1e4,"fu":f.get(False,0)/1e4,"fut":px.shift(-3)-px,"px":px}).dropna()
                df=df[(df.px>.03)&(df.px<.97)]; df["m"]=m; L.append(df)
            z=pd.concat(L); r=smf.ols("fut ~ fs + fu",z).fit(cov_type="cluster",cov_kwds={"groups":pd.factorize(z.m)[0]})
            rows.append(dict(company=co,markets={"V":"valuation","T":"timing"}[G],skill=name,n_skilled=len(sk),obs=len(z),contracts=z.m.nunique(),
                b_skilled=round(r.params.fs,4),t_skilled=round(r.tvalues.fs,2),b_other=round(r.params.fu,4),t_other=round(r.tvalues.fu,2)))
out=pd.DataFrame(rows); out.to_csv(paths.out("leadlag_skill_alternatives.csv"),index=False); print(out.to_string(index=False))
