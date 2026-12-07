# Appendix G.3: the market's forecast combined with the public-information benchmark (exploratory).
"""Same forecasts as benchmark.py. Combines market and benchmark bracket probabilities with weight w on the market:
w = 0.5 fixed, and a real-time w chosen on a 0.05 grid to minimize mean RPS over earlier IPOs (0.5 until five are
available). Paired bootstrap intervals (20,000 resamples, seed 20261203) and Wilcoxon tests against the benchmark."""
import re, numpy as np, pandas as pd
from scipy import stats
exec(open('score.py').read().split('P = pd.read_csv')[0])
MIN=8
P=pd.read_csv("prices.csv",parse_dates=["t_utc"]); B=pd.read_csv("brackets.csv")
L=pd.read_csv("ipo_list.csv"); D=pd.read_csv("deals.csv"); S=pd.read_csv("shares.csv"); PC=pd.read_csv("shares_at_cutoff.csv")[["company","precut_m","source"]].rename(columns={"source":"pc_src"}); G=pd.read_csv("ranges.csv")
X=(L[(L.status=="listed")&(L.currency=="USD")][["company","main_event"]].merge(D,on="company").merge(S[["company","shares_m"]],on="company").merge(PC,on="company").merge(G[["ticker","range_lo","range_hi"]],on="ticker"))
X["close_u"]=X.close_official.fillna(X.first_day_last); X["mid"]=(X.range_lo+X.range_hi)/2
X["r_mid"]=np.log(X.close_u/X.mid); X["r_off"]=np.log(X.close_u/X.offer); X["date"]=pd.to_datetime(X.listing_date)
SEEN={"SpaceX","Anthropic","Cerebras","SOLV Energy","ARKO Petroleum","Agomab Therapeutics","Medline","StubHub","Navan","Reddit"}
def kprob(rs, lo, hi):
    # P(lo <= exp(r) < hi) under Gaussian KDE of rs; lo/hi are multipliers (may be 0 / inf)
    h=1.06*np.std(rs,ddof=1)*len(rs)**(-0.2)
    a=np.log(lo) if lo>0 else -np.inf; b=np.log(hi) if np.isfinite(hi) else np.inf
    return float(np.mean(stats.norm.cdf((b-rs)/h)-stats.norm.cdf((a-rs)/h)))
def kmedian(rs):
    h=1.06*np.std(rs,ddof=1)*len(rs)**(-0.2); g=np.linspace(rs.min()-4*h,rs.max()+4*h,4001)
    c=np.mean(stats.norm.cdf((g[:,None]-rs[None,:])/h),axis=1); return g[np.searchsorted(c,0.5)]
def rps(f,k):
    cdf=np.cumsum(f); obs=(np.arange(len(f))>=k).astype(float); return np.mean((cdf-obs)[:-1]**2)
rows=[]
for d in X.itertuples():
    prior=X[X.date<d.date]
    if len(prior)<MIN: continue
    b=B[(B.event==d.main_event)&~B.label.str.contains(r"^No |^Other$",regex=True)].copy()
    b[["lo","hi"]]=b.label.apply(lambda l: pd.Series(edges(l))); b=b.sort_values("lo").reset_index(drop=True)
    ladder=bool((b.hi==np.inf).all() and len(b)>2)
    if ladder:
        th=b.lo.values; k=int(b.won.sum()); br=[(-np.inf,th[0])]+[(th[i],th[i+1]) for i in range(len(th)-1)]+[(th[-1],np.inf)]
    else:
        k=int(b.index[b.won][0]); br=list(zip(b.lo,b.hi))
    actual=d.shares_m*1e6*d.close_u; p=P[P.event==d.main_event]
    day=d.date; t1=ts_ny((day-pd.offsets.BDay(1)).date(),"16:00"); t2=ts_ny(day.date(),d.first_trade_et)
    for m,t,base,rcol in (("M1",t1,d.mid,"r_mid"),("M2",t2,d.offer,"r_off")):
        pp=p[p.t_utc<t]
        if pp.empty: continue
        q=np.array([(lambda s: s.price.iloc[-1] if len(s) else np.nan)(pp[pp.label==l].sort_values("t_utc")) for l in b.label])
        if np.isnan(q).all(): continue
        q=np.nan_to_num(q)
        f=np.clip(np.r_[1-q[0],q[:-1]-q[1:],q[-1]],0,None) if ladder else q.copy()
        raw=np.nan if ladder else q.sum(); clean=(not ladder and 0.9<=raw<=1.1) or (ladder and np.max(np.maximum(np.diff(q),0))<=0.05)
        if f.sum()==0: continue
        f=f/f.sum()
        cap0=(d.precut_m if m=="M1" else d.shares_m)*1e6*base;  # M1: shares in the last registration filing before the cut-off
        rs=prior[rcol].values
        g=np.array([kprob(rs, max(lo,0)/cap0 if np.isfinite(lo) else 0, hi/cap0) for lo,hi in br]); g=g/g.sum()
        bmed=cap0*np.exp(kmedian(rs))
        cdf=np.cumsum(f); j=int(np.searchsorted(cdf,0.5)); lo,hi=br[j]
        mmed=lo+(0.5-(cdf[j]-f[j]))/f[j]*(hi-lo) if np.isfinite(lo) and np.isfinite(hi) else np.nan
        rows.append(dict(company=d.company,moment=m,clean=clean,seen=d.company in SEEN,n_prior=len(prior),
            p_mkt=f[k],p_bench=g[k],f=list(f),g=list(g),k=k,date=d.date,src=d.pc_src,rps_mkt=rps(f,k),rps_bench=rps(g,k),
            err_mkt=mmed/actual-1 if np.isfinite(mmed) else np.nan,err_bench=bmed/actual-1,err_base=cap0/actual-1))
R=pd.DataFrame(rows)

rng=np.random.default_rng(20261203)
def pool(f,g,w): return w*np.array(f)+(1-w)*np.array(g)
R["rps_eq"]=[rps(pool(r.f,r.g,.5),r.k) for r in R.itertuples()]
W=np.round(np.arange(0,1.0001,.05),2); wt=[]
for r in R.itertuples():
    E=R[(R.moment==r.moment)&(R.date<r.date)]
    if len(E)<5: wt.append(.5); continue
    sc=[np.mean([rps(pool(e.f,e.g,w),e.k) for e in E.itertuples()]) for w in W]; wt.append(float(W[int(np.argmin(sc))]))
R["w_rt"]=wt; R["rps_rt"]=[rps(pool(r.f,r.g,r.w_rt),r.k) for r in R.itertuples()]
def ci(x,B=20000):
    x=np.asarray(x); m=rng.integers(0,len(x),(B,len(x))); b=x[m].mean(1); return np.percentile(b,[2.5,97.5])
out=[]
for m in ("M1","M2"):
    sets=[("clean",R.clean==True),("all",R.clean.notna())]
    if m=="M1": sets.insert(1,("clean, read",(R.clean==True)&(R.src=="read")))
    for lab,c in sets:
        for sub in ("full","excl. seen"):
            z=R[(R.moment==m)&c]; z=z if sub=="full" else z[~z.seen]; n=len(z)
            if n<3: continue
            line=f"{m} {lab:11s} {sub:10s} n={n:2d} | RPS bench {z.rps_bench.mean():.3f} mkt {z.rps_mkt.mean():.3f} eq {z.rps_eq.mean():.3f} rt {z.rps_rt.mean():.3f}"
            for col in ("rps_eq","rps_rt"):
                d=z[col]-z.rps_bench; lo,hi=ci(d); p=stats.wilcoxon(d).pvalue if n>5 and (d!=0).any() else np.nan
                line+=f" | {col[4:]}-bench {d.mean():+.4f} [{lo:+.4f},{hi:+.4f}] better {int((d<0).sum())}/{n} p={p:.3f}"
            out.append(line)
wl=R[R.moment=="M1"].sort_values("date")[["company","w_rt"]]
out.append("M1 real-time weights on the market (in listing order): "+", ".join(f"{a} {b:.2f}" for a,b in wl.values))
wl=R[R.moment=="M2"].sort_values("date")[["company","w_rt"]]
out.append("M2 real-time weights: "+", ".join(f"{a} {b:.2f}" for a,b in wl.values))
txt="\n".join(out); open("combined_forecast.txt","w").write(txt); print(txt)
R.drop(columns=["f","g"]).to_csv("combined_forecast.csv",index=False)
