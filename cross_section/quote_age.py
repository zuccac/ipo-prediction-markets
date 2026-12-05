# Staleness at the day-before cut-off (4 p.m. NY): hours since the last trade in the main event, and trades in the 24 hours before.
import pandas as pd, numpy as np, json
from scipy import stats
import statsmodels.api as sm
L=pd.read_csv("ipo_list.csv").set_index("company")
d=pd.read_csv("scores.csv"); V=pd.read_csv("volume_before_pricing.csv")
m=d[(d.moment=="M1")&d.err_mkt.notna()&d.err_offer.notna()].merge(V[["company","face_pre"]],on="company")
rows=[]
for _,r in m.iterrows():
    T=pd.DataFrame(json.load(open(f"trades/{L.loc[r.company,'main_event']}.json")))
    t=pd.to_datetime(T.timestamp,unit="s",utc=True); cut=pd.Timestamp(r.t_utc); cut=cut.tz_localize("UTC") if cut.tzinfo is None else cut
    pre=t[t<=cut]
    rows.append(dict(company=r.company,age_h=(cut-pre.max()).total_seconds()/3600 if len(pre) else np.nan,
                     n24=int(((t<=cut)&(t>cut-pd.Timedelta(hours=24))).sum())))
Q=m.merge(pd.DataFrame(rows),on="company")
Q["gap"]=Q.err_mkt.abs()-Q.err_offer.abs(); Q["lv"]=np.log1p(Q.face_pre); Q["lage"]=np.log1p(Q.age_h.fillna(Q.age_h.max()))
Q[["company","clean","seen_before","face_pre","age_h","n24","gap"]].to_csv("quote_age.csv",index=False)
print("no trade before cut-off:",Q.age_h.isna().sum(),"of",len(Q))
print("hours since last trade: median %.1f, IQR %.1f-%.1f"%(Q.age_h.median(),Q.age_h.quantile(.25),Q.age_h.quantile(.75)))
print("trades in 24h before: median %d; zero in %d"%(Q.n24.median(),(Q.n24==0).sum()))
print("Spearman(age, log volume) %.2f"%stats.spearmanr(Q.lage,Q.lv)[0])
for lab,s in [("all",Q),("without ten seen",Q[~Q.seen_before]),("clean",Q[Q.clean==True])]:
    a=stats.spearmanr(s.lage,s.gap); print(f"{lab:17s} n={len(s)} Spearman(log age, gap) {a[0]:+.2f} p={a[1]:.3f}")
    X=sm.add_constant(s[["lv","lage"]]); r=sm.OLS(s.gap,X).fit(cov_type="HC1")
    print("   gap on log volume and log age: volume %.4f (p=%.3f), age %.4f (p=%.3f)"%(r.params.lv,r.pvalues.lv,r.params.lage,r.pvalues.lage))
