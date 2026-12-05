# Sensitivity: benchmark density from all other IPOs (uses later IPOs too, so not a real-time forecast).
"""Exploratory: a probabilistic benchmark built only from information available before each IPO.
Benchmark at M1: cap ~ shares x range midpoint x exp(r), r drawn from the empirical distribution of
log(close/midpoint) for IPOs in the sample that listed on an EARLIER date (expanding window, >= MIN prior).
Benchmark at M2: same with offer price and log(close/offer).
Distribution smoothed with a Gaussian kernel (Silverman bandwidth). Shares: at M1 the count in the last registration
filing accepted before the cut-off (shares_at_cutoff.csv), at M2 the final post-offering count (shares.csv).
Compared with the market's forecast on the same brackets: RPS (paired), P(realized), and point error of medians."""
import re, numpy as np, pandas as pd
from scipy import stats
exec(open('score.py').read().split('P = pd.read_csv')[0])
MIN=8
P=pd.read_csv("prices.csv",parse_dates=["t_utc"]); B=pd.read_csv("brackets.csv")
L=pd.read_csv("ipo_list.csv"); D=pd.read_csv("deals.csv"); S=pd.read_csv("shares.csv"); PC=pd.read_csv("shares_at_cutoff.csv")[["company","precut_m"]]; G=pd.read_csv("ranges.csv")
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
    prior=X[X.company!=d.company]  # leave-one-out: every other IPO in the sample, earlier or later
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
            p_mkt=f[k],p_bench=g[k],rps_mkt=rps(f,k),rps_bench=rps(g,k),
            err_mkt=mmed/actual-1 if np.isfinite(mmed) else np.nan,err_bench=bmed/actual-1,err_base=cap0/actual-1))
R=pd.DataFrame(rows); R.to_csv("benchmark_leave_one_out.csv",index=False)
out=[]; w=out.append
for m in ("M1","M2"):
    for lab,c in (("clean",R.clean==True),("all",R.clean.notna())):
        for sub,s in (("full",lambda z:z),("excl. 10 seen",lambda z:z[~z.seen])):
            z=s(R[(R.moment==m)&c]); n=len(z)
            if n==0: continue
            dr=z.rps_mkt-z.rps_bench; k=int((dr<0).sum()); pv=stats.wilcoxon(dr).pvalue if n>5 else np.nan
            zz=z.dropna(subset=["err_mkt"]); de=zz.err_mkt.abs()-zz.err_bench.abs()
            w(f"{m} {lab:5s} {sub:13s} n={n:2d} | RPS mkt {z.rps_mkt.mean():.3f} bench {z.rps_bench.mean():.3f} mkt better {k}/{n} Wilcoxon p={pv:.3f}"
              f" | P(real) mkt {z.p_mkt.mean():.2f} bench {z.p_bench.mean():.2f} | point n={len(zz)} MAE mkt {zz.err_mkt.abs().mean():.3f} bench {zz.err_bench.abs().mean():.3f} base {zz.err_base.abs().mean():.3f} mkt closer {int((de<0).sum())}/{len(zz)}")
txt="\n".join(out); open("benchmark_leave_one_out.txt","w").write(txt); print(txt)
print("first benchmarked IPO:", X.sort_values('date').iloc[MIN].company, "; IPOs with no benchmark (fewer than",MIN,"prior):", X[X.date<=X.sort_values('date').iloc[MIN-1].date].company.tolist())
