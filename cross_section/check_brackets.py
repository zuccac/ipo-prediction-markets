# Check: shares x first-day close falls in the bracket each event resolved to.
import pandas as pd, re, numpy as np
U={'k':1e3,'m':1e6,'b':1e9,'t':1e12}
def num(x,unit=None):
    x=x.strip().replace('$','').replace(',','')
    m=re.match(r'([\d.]+)\s*([kmbtKMBT])?',x)
    if not m: return None,None
    u=(m.group(2) or unit); return float(m.group(1)), (u.lower() if u else None)
def parse(lab):
  try: return _parse(lab)
  except Exception: return None
def _parse(lab):
    s=lab.replace('–','-').replace('—','-').replace(' ','')
    s=re.sub(r'(?i)yuan|usd','',s)
    if s.startswith('<'):
        v,u=num(s[1:]); return (-np.inf, v*U[u])
    if s.startswith('>'):
        v,u=num(s[1:]); return (v*U[u], np.inf)
    if s.endswith('+'):
        v,u=num(s[:-1]); return (v*U[u], np.inf)
    if '-' in s:
        a,c=s.split('-',1); vb,ub=num(c); va,ua=num(a,ub); return (va*U[ua], vb*U[ub])
    return None
d=pd.read_csv('deals.csv'); s=pd.read_csv('shares.csv'); L=pd.read_csv('ipo_list.csv')
x=d.merge(s,on='company').merge(L[['company','main_event_winning','currency']],on='company',how='left')
x["close"]=x.close_official.fillna(x.first_day_last); x["cap_bn"]=x.shares_m*x["close"]/1e3
out=[]
for _,r in x.iterrows():
    w=str(r.main_event_winning); p=parse(w) if w!='nan' else None
    ok=None
    if p and pd.notna(r.cap_bn): ok=p[0]<=r.cap_bn*1e9<=p[1]
    out.append((r.company,r["close"],round(r.cap_bn,3) if pd.notna(r.cap_bn) else None,w,ok))
o=pd.DataFrame(out,columns=['company','close','cap_bn','winning','in_bracket'])
o.to_csv('bracket_check.csv',index=False)
print(o.to_string())
print(o.in_bracket.value_counts(dropna=False))
