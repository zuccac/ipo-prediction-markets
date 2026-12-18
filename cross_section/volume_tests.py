# Section 5.4: does volume traded before 4 p.m. on the day before listing separate informative from uninformative markets?
import pandas as pd, numpy as np
from scipy import stats
import statsmodels.api as sm


def spearman_p(x, y):
    """Spearman's rho with a two-sided p-value: exact (all permutations) for n < 10, else scipy's t approximation."""
    import itertools
    r = stats.spearmanr(x, y)
    n = len(x)
    if n >= 10: return r[0], r[1]
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    null = np.array([stats.spearmanr(rx, p)[0] for p in itertools.permutations(ry)])
    return r[0], float(np.mean(np.abs(null) >= abs(r[0]) - 1e-12))
V=pd.read_csv("volume_before_pricing.csv")
print("face_all / gamma volume, median %.2f" % (V.face_all/V.gamma_vol).median())
d=pd.read_csv("scores.csv"); m=d[(d.moment=="M1")&d.err_mkt.notna()&d.ret1.notna()].merge(V,on="company")
m["imp"]=(1+m.err_mkt)/(1+m.err_offer)-1; m["win"]=m.err_mkt.abs()<m.err_offer.abs()
m["lv"]=np.log1p(m.face_pre); m["lv_all"]=np.log1p(m.face_all)
print("n",len(m)," corr(log pre vol, log total vol) %.2f"%stats.spearmanr(m.lv,m.lv_all)[0])
print(m.sort_values("face_pre",ascending=False)[["company","clean","face_pre","face_all","imp","ret1","win"]].head(12).round(3).to_string())
def show(lab,s):
    r=spearman_p(s.imp.values,s.ret1.values); print("%-28s n=%2d rho %.2f p=%.3f closer %2d/%2d |mkt| %.3f |off| %.3f"%(lab,len(s),r[0],r[1],s.win.sum(),len(s),s.err_mkt.abs().mean(),s.err_offer.abs().mean()))
for thr in [1e4,2e4,4e4]:
    show(f"pre-vol >= {thr:,.0f}",m[m.face_pre>=thr]); show(f"pre-vol <  {thr:,.0f}",m[m.face_pre<thr])
q=m.face_pre.rank(pct=True)
for lo,hi,lab in [(0,1/3,"bottom third"),(1/3,2/3,"middle third"),(2/3,1.01,"top third")]: show("pre-vol "+lab,m[(q>lo)&(q<=hi)])
# threshold-free: regression of realized on implied, interacted with log pre-volume (HC1)
X=pd.DataFrame({"imp":m.imp,"lv":m.lv-m.lv.mean()}); X["imp_x_lv"]=X.imp*X.lv; X=sm.add_constant(X)
r=sm.OLS(m.ret1,X).fit(cov_type="HC1"); print(r.summary().tables[1])
# same, error gap: |mkt|-|offer| on log pre-volume
X2=sm.add_constant(pd.DataFrame({"lv":m.lv})); r2=sm.OLS(m.err_mkt.abs()-m.err_offer.abs(),X2).fit(cov_type="HC1"); print(r2.summary().tables[1])
print("Spearman(log pre vol, |mkt|-|off|) %.2f p=%.3f"%stats.spearmanr(m.lv,m.err_mkt.abs()-m.err_offer.abs()))
