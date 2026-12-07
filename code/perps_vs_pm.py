# Pre-IPO perps (Hyperliquid) vs Polymarket: implied first-day price, hourly, from deal terms to first trade.
import os, paths
import pandas as pd, numpy as np, statsmodels.api as sm
from series import load
P=paths.PERPS+os.sep
S=load()
from deal import SHARES
N={"A":SHARES["anthropic"]/1000,"S":SHARES["spacex"]/1000}   # shares outstanding (trillions of shares -> cap in $T / N = $ per share)
CLOSE={"A":97.17,"S":160.95}; OPEN={"A":111.50,"S":150.0}
FIRST={"A":pd.Timestamp("2026-11-19 16:48",tz="UTC"),"S":pd.Timestamp("2026-06-12 15:46",tz="UTC")}
TERMS={"A":pd.Timestamp("2026-11-10 12:00",tz="UTC"),"S":pd.Timestamp("2026-06-03 21:00",tz="UTC")}
def perp(f):
    d=pd.read_csv(P+f); d=d[d.interval=="1h"].copy(); d["t"]=pd.to_datetime(d.time_utc,utc=True)
    s=d.set_index("t").close.astype(float); s.index=s.index+pd.Timedelta(hours=1)  # candle close time
    return s, d.set_index("t")
pa,da=perp("perps_candles_xyz_ANT.csv"); ps,ds=perp("perps_candles_xyz_SPCX.csv")
pm={"A":S["ant"]/N["A"],"S":S["spx"]/N["S"]}
pm={k:v.tz_convert("UTC") if v.index.tz else v.tz_localize("UTC") for k,v in pm.items()}
pp={"A":pa,"S":ps}
rows=[]; ll=[]
for c in "AS":
    a=pm[c]; b=pp[c]
    idx=a.index[(a.index>=TERMS[c])&(a.index<=FIRST[c].floor("h"))]
    x=pd.DataFrame({"pm":a.reindex(idx),"perp":b.reindex(idx).ffill()}).dropna()
    for k in ["pm","perp"]:
        x[k+"_err"]=100*(x[k]/CLOSE[c]-1)
    rows.append(dict(ipo={"A":"Anthropic","S":"SpaceX"}[c],hours=len(x),
        pm_mae=round(x.pm_err.abs().mean(),1),perp_mae=round(x.perp_err.abs().mean(),1),
        pm_closer_share=round((x.pm_err.abs()<x.perp_err.abs()).mean(),2),
        corr_levels=round(x.pm.corr(x.perp),2)))
    # lead-lag on hourly log changes (from first full data to first trade), 2 lags each
    full=pd.DataFrame({"pm":np.log(a),"perp":np.log(b.reindex(a.index).ffill())}).dropna()
    full=full[(full.index>=FIRST[c]-pd.Timedelta(days=30))&(full.index<=FIRST[c].floor("h"))].diff().dropna()
    for y,z in [("pm","perp"),("perp","pm")]:
        X=pd.concat([full[y].shift(1).rename("y1"),full[y].shift(2).rename("y2"),full[z].shift(1).rename("z1"),full[z].shift(2).rename("z2")],axis=1)
        dd=pd.concat([full[y],X],axis=1).dropna()
        m=sm.OLS(dd[y],sm.add_constant(dd[["y1","y2","z1","z2"]])).fit(cov_type="HC1")
        f=m.f_test("z1=0, z2=0")
        ll.append(dict(ipo={"A":"Anthropic","S":"SpaceX"}[c],dependent=y,lagged_other=z,n=len(dd),p_other_predicts=round(float(f.pvalue),3),b_z1=round(m.params.z1,3)))
print(pd.DataFrame(rows).to_string(index=False)); print(pd.DataFrame(ll).to_string(index=False))
# Key moments (Table B4 and the perpetual rows of Table B1). For every IPO the perp value is the close of the
# hourly candle that ENDS at the moment (series index = candle close time), so no candle reaches past the moment.
# PM = headline forecast of the first-day market cap (series.py) divided by shares outstanding.
MOM={"A":["2026-11-10 18:00","2026-11-14 12:00","2026-11-18 21:00","2026-11-18 23:00","2026-11-19 12:00","2026-11-19 16:00"],
     "S":["2026-06-03 21:00","2026-06-05 21:00","2026-06-11 19:00","2026-06-11 20:00","2026-06-12 12:00","2026-06-12 15:00"]}
BASE={"A":[78,78,78,83,83,83],"S":[135]*6}
mrows=[]
for c in "AS":
    name={"A":"Anthropic","S":"SpaceX"}[c]
    print(f"{name} moments (perp candle closing at that hour vs PM Table 4):")
    for t,base in zip(MOM[c],BASE[c]):
        T=pd.Timestamp(t,tz="UTC"); pv=pp[c].loc[:T].iloc[-1]; pmv=pm[c].loc[:T].iloc[-1]
        pe,me=100*(pv/CLOSE[c]-1),100*(pmv/CLOSE[c]-1)
        print(t, f"perp {pv:.2f} ({pe:+.1f}%; {100*(pv/base-1):+.1f}% over ${base})  PM {pmv:.1f} ({me:+.1f}%)")
        mrows.append(dict(ipo=name,moment_utc=t,perp=round(pv,2),perp_err_pct=round(pe,1),pm=round(pmv,1),pm_err_pct=round(me,1),pe_raw=pe))
M=pd.DataFrame(mrows); M.drop(columns="pe_raw").to_csv(paths.out("table4_moments.csv"),index=False)
for name,h in (("hour before pricing",(2,)),("last hour before first trade",(5,))):
    e={r.ipo:r.pe_raw for r in M.iloc[[i for i in range(len(M)) if i%6==h[0]]].itertuples()}
    print(f"Table B1, pre-IPO perpetual, {name}: SpaceX {e['SpaceX']:+.1f}%, Anthropic {e['Anthropic']:+.1f}%, MAE {(abs(e['SpaceX'])+abs(e['Anthropic']))/2:.1f}%")
# Cerebras: perp at the hour-before-pricing moment (20:00 UTC, 13 May) and in the hour before the first trade (16:59, 14 May)
pc,_=perp("perps_candles_xyz_CBRS.csv")
for t in ("2026-05-13 20:00","2026-05-14 16:00"):
    v=pc.loc[:pd.Timestamp(t,tz="UTC")].iloc[-1]; print("Cerebras perp", t, f"{v:.2f} ({100*(v/311.07-1):+.1f}% vs the $311.07 close)")
print("xyz:ANT first candle", da.index.min(), "volume $m to first trade:", round((da.volume*da.close)[da.index<FIRST['A'].floor('h')].sum()/1e6,1))  # hours ending before the hour of the first trade
print("xyz:SPCX volume $m to first trade:", round((ds.volume*ds.close)[ds.index<FIRST['S'].floor('h')].sum()/1e6,1))
