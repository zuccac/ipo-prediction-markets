# Paired loss differences with bootstrap 95% intervals for Tables 1 and 2 (market minus offer or benchmark; negative = market better).
import pandas as pd, numpy as np
rng=np.random.default_rng(20261203); B=20000
def ci(x):
    x=np.asarray(x); bs=rng.choice(x,(B,len(x))).mean(1); return x.mean(), np.percentile(bs,2.5), np.percentile(bs,97.5)
d=pd.read_csv("scores.csv")
print("Table 1: |market error| - |offer error|, percentage points")
for mo,lab in [("M1","Day before"),("M2","First trade")]:
    z=d[(d.moment==mo)&d.err_mkt.notna()&d.err_offer.notna()]
    for sub,s in [("Clean",z[z.clean==True]),("Clean, without ten seen",z[(z.clean==True)&(~z.seen_before)]),("All",z)]:
        if lab=="First trade" and sub=="Clean, without ten seen": pass
        g=s.err_mkt.abs()-s.err_offer.abs(); m,lo,hi=ci(g)
        print(f"{lab:11s} {sub:24s} n={len(g):2d} mean {100*m:+6.1f} [{100*lo:+6.1f}, {100*hi:+6.1f}]")
b=pd.read_csv("benchmark.csv")
print("\nTable 2: RPS market - RPS benchmark")
for mo,lab in [("M1","Day before"),("M2","First trade")]:
    z=b[(b.moment==mo)&b.rps_mkt.notna()&b.rps_bench.notna()]
    for sub,s in [("Clean",z[z.clean==True]),("Clean, without ten seen",z[(z.clean==True)&(~z.seen)]),("All",z)]:
        g=s.rps_mkt-s.rps_bench; m,lo,hi=ci(g)
        print(f"{lab:11s} {sub:24s} n={len(g):2d} mean {m:+.3f} [{lo:+.3f}, {hi:+.3f}]  relative to benchmark mean {m/s.rps_bench.mean():+.0%} [{lo/s.rps_bench.mean():+.0%}, {hi/s.rps_bench.mean():+.0%}]")
