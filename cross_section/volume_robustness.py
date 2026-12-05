# Robustness of the slope of accuracy on volume before pricing (Section 5.4).
import pandas as pd, numpy as np
from scipy import stats
import statsmodels.api as sm
V=pd.read_csv("volume_before_pricing.csv"); d=pd.read_csv("scores.csv")
m=d[(d.moment=="M1")&d.err_mkt.notna()&d.ret1.notna()].merge(V,on="company"); m["lv"]=np.log1p(m.face_pre); m["gap"]=m.err_mkt.abs()-m.err_offer.abs()
for lab,s in [("all",m),("without the ten seen",m[~m.seen_before]),("clean",m[m.clean==True]),("clean without seen",m[(m.clean==True)&(~m.seen_before)]),("without SpaceX, Anthropic",m[~m.company.isin(["SpaceX","Anthropic"])])]:
    r=sm.OLS(s.gap,sm.add_constant(s.lv)).fit(cov_type="HC1"); rho=stats.spearmanr(s.lv,s.gap)
    print("%-26s n=%2d slope %.4f se %.4f p=%.3f | Spearman %.2f p=%.3f"%(lab,len(s),r.params.lv,r.bse.lv,r.pvalues.lv,rho[0],rho[1]))
