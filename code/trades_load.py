import pandas as pd, numpy as np, glob
import os, paths
U=paths.TRADES+os.sep
def load(co):
    if co=="cerebras":
        d=pd.read_csv(paths.TRADES_CEREBRAS)
        d=d.rename(columns={"q_event":"event","q_label":"label","proxy_wallet":"wallet","timestamp":"ts"})
    else:
        d=pd.concat([pd.read_csv(f) for f in sorted(glob.glob(U+f"trades_{co}_part*.csv.gz"))])
        m=pd.read_csv(U+f"markets_{co}.csv"); d=d.merge(m,on="m",how="left")
    d["outcome"]=d.outcome.replace({"Anthropic":"Yes","OpenAI":"No","Up":"Yes","Down":"No"})
    d["t"]=pd.to_datetime(d.ts,unit="s",utc=True)
    d["usd"]=d["size"]*d.price
    d["yes_px"]=np.where(d.outcome=="Yes",d.price,1-d.price)
    d["dir"]=np.where(((d.side=="BUY")&(d.outcome=="Yes"))|((d.side=="SELL")&(d.outcome=="No")),1,-1)
    return d
