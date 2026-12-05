# Table 2, day-before rows restricted to IPOs whose share count was read from a filing available at the cut-off.
import pandas as pd, numpy as np
from scipy import stats
rng=np.random.default_rng(20261203)
b=pd.read_csv('benchmark.csv').merge(pd.read_csv('shares_at_cutoff.csv')[['company','source']],on='company')
z=b[(b.moment=='M1')&(b.source=='read')]
for lab,s in [('clean',z[z.clean==True]),('clean, not seen',z[(z.clean==True)&(~z.seen)]),('all',z)]:
    d=(s.rps_mkt-s.rps_bench).values; n=len(d); bs=rng.choice(d,(20000,n)).mean(1)
    print(f"{lab:16s} n={n:2d} mkt {s.rps_mkt.mean():.3f} bench {s.rps_bench.mean():.3f} diff {d.mean():+.3f} [{np.percentile(bs,2.5):+.3f}, {np.percentile(bs,97.5):+.3f}] better {(d<0).sum()}/{n} Wilcoxon p={stats.wilcoxon(d).pvalue:.2f}")
