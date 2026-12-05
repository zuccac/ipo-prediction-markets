import pandas as pd, numpy as np, re
import paths
RAW=paths.raw("valuation_prices_hourly_raw.csv"); TIM=paths.raw("timing_prices_hourly.csv")
def hourly_wide(d, key="label"):
    d=d.copy(); d["time"]=pd.to_datetime(d.time_utc,utc=True)
    w=d.pivot_table(index="time",columns=key,values="price_yes",aggfunc="last")
    w=w.resample("1h").last().ffill()
    return w
def bracket_median(w, edges):
    """w: wide frame of bracket prices (value brackets only, ordered); edges: list of (lo,hi) per column, open ends as None"""
    P=w.div(w.sum(axis=1),axis=0)
    c=P.cumsum(axis=1).values; out=np.full(len(P),np.nan)
    for i in range(len(P)):
        if np.isnan(c[i]).any(): continue
        k=np.searchsorted(c[i],0.5)
        lo,hi=edges[k]
        if lo is None or hi is None: continue
        prev=c[i][k-1] if k>0 else 0.0; pk=P.values[i][k]
        out[i]=lo+(0.5-prev)/pk*(hi-lo) if pk>0 else np.nan
    return pd.Series(out,index=P.index)
def survival_median(w, strikes):
    o=np.argsort(strikes); k=np.array(strikes)[o]; W=w.iloc[:,o].values
    out=np.full(len(w),np.nan)
    for i in range(len(w)):
        sv=W[i]; m=~np.isnan(sv)
        if m.sum()<3: continue
        kk=k[m]; s=np.minimum.accumulate(sv[m])
        if not ((s<0.5).any() and (s>=0.5).any()): continue
        j=np.argmax(s<0.5); out[i]=kk[j-1]+(s[j-1]-0.5)/(s[j-1]-s[j])*(kk[j]-kk[j-1])
    return pd.Series(out,index=w.index)
def load():
    d=pd.read_csv(RAW)
    # Anthropic higher-strike brackets
    a=hourly_wide(d[d.event=="anthropic-ipo-closing-market-cap-higher-strikes"])
    cols=["<$1.25T","$1.25–$1.5T","$1.5–$1.75T","$1.75–$2.0T","$2.0–$2.25T","$2.25–$2.5T","$2.5–$2.75T","$2.75–$3.0T","$3.0T+"]
    edges=[(None,1.25),(1.25,1.5),(1.5,1.75),(1.75,2.0),(2.0,2.25),(2.25,2.5),(2.5,2.75),(2.75,3.0),(3.0,None)]
    ant=bracket_median(a[cols],edges)
    # fallback below 1.25T: main bracket set (0.3T brackets)
    b=hourly_wide(d[d.event=="anthropic-ipo-closing-market-cap-979"])
    bc=["<0.6T","0.6–0.9T","0.9–1.2T","1.2–1.5T","1.5–1.8T","1.8T+"]; be=[(None,.6),(.6,.9),(.9,1.2),(1.2,1.5),(1.5,1.8),(1.8,None)]
    antb=bracket_median(b[bc],be)
    ant=ant.combine_first(antb.reindex(ant.index))
    # SpaceX above-$X ladder
    s=hourly_wide(d[d.event=="spacex-ipo-closing-market-cap-above"])
    strikes=[float(re.findall(r"[\d.]+",c)[0]) for c in s.columns]
    spx=survival_median(s,strikes)
    # SpaceX main bracket set (for calibration)
    t=pd.read_csv(TIM); t["time"]=pd.to_datetime(t.time_utc,utc=True)
    tw=t.pivot_table(index="time",columns="question",values="price_yes",aggfunc="last").resample("1h").last().ffill()
    return dict(ant=ant.dropna(), spx=spx.dropna(), timing=tw, raw=d)
