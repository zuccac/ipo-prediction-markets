"""Appendix E: Kalshi vs Polymarket, Anthropic. Kalshi timing contracts resolve when the IPO is 'confirmed' (S-1 effective,
priced, or ticker assigned); Polymarket's on the listing. Hourly closes: Kalshi = bid-ask mid (else last trade),
Polymarket = last trade; both stamped at the end of the hour. With --trades, Kalshi last-trade prices are used instead.
Inputs: data/kalshi_anthropic_long.csv (kalshi_collector.py) and the inputs of event_study_ladders.py.
Outputs: kalshi_vs_polymarket_pairs[_trades].csv, kalshi_vs_polymarket_events[_trades].csv."""
import os, sys, numpy as np, pandas as pd, statsmodels.api as sm
import paths
src=open(os.path.join(paths.HERE,"event_study_ladders.py"),encoding="utf-8").read().split("rows=[]")[0]; ns={}; exec(src,ns)
A,hourly,lg=ns["A"],ns["hourly"],ns["lg"]
K=pd.read_csv(paths.data("kalshi_anthropic_long.csv"),parse_dates=["ts"])
K["p"]=K.price_close if "--trades" in sys.argv else K["mid"].where(K["mid"].notna()&(K.yes_ask_close-K.yes_bid_close<=0.10),K.price_close)
SUF="_trades" if "--trades" in sys.argv else ""
def kser(t):
    s=K[K.ticker==t].set_index("ts").p.sort_index(); s=s[~s.index.duplicated()]
    return s.resample("1h").last().ffill()
PAIRS={"IPO before 2027":("KXIPOANTHROPIC-DATE-27JAN01",r"^Anthropic IPO before 2027\?"),
       "IPO by end Nov 2026":("KXIPOANTHROPIC-DATE-26DEC01",r"IPO by November 30, 2026"),
       "Anthropic before OpenAI":("KXOAIANTH-40-ANTH",r"Anthropic or OpenAI IPO first")}
out=[]; series={}
for name,(kt,pat) in PAIRS.items():
    k=kser(kt); p=hourly(A,pat)
    d=pd.DataFrame({"kalshi":k,"polymarket":p}).dropna()
    d=d[d.index<pd.Timestamp("2026-11-18 21:00",tz="UTC")]       # before pricing: both still uncertain
    d=d[(d.kalshi.between(.02,.98))|(d.polymarket.between(.02,.98))]
    series[name]=d
    dk=lg(d.kalshi).diff(); dp=lg(d.polymarket).diff()
    X=pd.DataFrame({"dk":dk,"dp":dp,"dk_l1":dk.shift(1),"dp_l1":dp.shift(1),"dk_l2":dk.shift(2),"dp_l2":dp.shift(2)}).dropna()
    m1=sm.OLS(X.dp,sm.add_constant(X[["dp_l1","dp_l2","dk_l1","dk_l2"]])).fit(cov_type="HC1")   # does Kalshi lead Polymarket?
    m2=sm.OLS(X.dk,sm.add_constant(X[["dk_l1","dk_l2","dp_l1","dp_l2"]])).fit(cov_type="HC1")   # does Polymarket lead Kalshi?
    f1=m1.f_test("dk_l1 = 0, dk_l2 = 0"); f2=m2.f_test("dp_l1 = 0, dp_l2 = 0")
    out.append(dict(pair=name,kalshi=kt,hours=len(d),start=str(d.index[0])[:10],mean_gap_pp=round((d.kalshi-d.polymarket).mean()*100,1),
        mean_abs_gap_pp=round((d.kalshi-d.polymarket).abs().mean()*100,1),corr_hourly_changes=round(dk.corr(dp),3),
        corr_daily_changes=round(lg(d.kalshi).resample("1D").last().diff().corr(lg(d.polymarket).resample("1D").last().diff()),3),
        kalshi_leads_F_p=round(float(f1.pvalue),4),kalshi_lag1_coef=round(m1.params.dk_l1,3),
        polymarket_leads_F_p=round(float(f2.pvalue),4),polymarket_lag1_coef=round(m2.params.dp_l1,3)))
R=pd.DataFrame(out); R.to_csv(paths.out(f"kalshi_vs_polymarket_pairs{SUF}.csv"),index=False)
pd.set_option("display.width",250); print(R.to_string())
# event reactions on both platforms (+1h, +3h, +24h), same events as event_study_ladders
EV=[e for e in ns["EV"]["A"] if e[0]<pd.Timestamp("2026-11-18 21:00",tz="UTC")]
rows=[]
for name,d in series.items():
    for t,lab,typ in EV:
        if t<d.index[0] or t>d.index[-1]: continue
        r=dict(pair=name,event=lab,event_utc=str(t)[:16])
        for plat in ["kalshi","polymarket"]:
            s=d[plat]
            v0=s.loc[:t].iloc[-1]
            for H in (1,3,24):
                v1=s.loc[:t+pd.Timedelta(hours=H)].iloc[-1]; r[f"{plat}_+{H}h"]=round(lg(v1)-lg(v0),2)
            r[f"{plat}_before"]=round(v0,3)
        rows.append(r)
E=pd.DataFrame(rows); E.to_csv(paths.out(f"kalshi_vs_polymarket_events{SUF}.csv"),index=False); print(E.to_string())
