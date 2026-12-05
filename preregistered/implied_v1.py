# Section 6.4: market-implied first-day return over the offer against the realized return (day before listing).
import pandas as pd
from scipy import stats
d=pd.read_csv('scores_all_v6.csv')
m=d[(d.moment=='M1')&d.err_mkt.notna()&d.ret1.notna()].copy()
m['imp']=(1+m.err_mkt)/(1+m.err_offer)-1
m['win']=m.err_mkt.abs()<m.err_offer.abs()
print('n',len(m),'median implied %.3f median realized %.3f'%(m.imp.median(),m.ret1.median()))
for lab,s in [('clean',m[m.clean==True]),('vol>=100k',m[m.volume>=1e5]),('vol<100k',m[m.volume<1e5]),
              ('seen clean',m[(m.seen_before)&(m.clean==True)]),('unseen clean',m[(~m.seen_before)&(m.clean==True)])]:
    r=stats.spearmanr(s.imp,s.ret1)
    print('%-12s n=%2d spearman %.2f p=%.3f market closer %d mean|mkt| %.3f mean|offer| %.3f'%(lab,len(s),r[0],r[1],s.win.sum(),s.err_mkt.abs().mean(),s.err_offer.abs().mean()))
print('ret1>10%%: market closer %d/%d; others %d/%d'%(m[m.ret1>0.1].win.sum(),(m.ret1>0.1).sum(),m[m.ret1<=0.1].win.sum(),(m.ret1<=0.1).sum()))
print(m[m.volume>=1e5][['company','clean','volume','imp','ret1','win']].round(3).to_string())
