"""Section 5.4: concentration of taker volume and observed profits, by company.
Taker P&L from resolved outcomes (maker side unobserved). Volume = dollars paid by takers (size x price).
Outputs: wallets_<company>.csv (wallet, usd, pnl, n) and trades_concentration.csv with
  wallets, taker volume ($m; valuation and timing markets separately), top 1% of wallets by volume: share of volume,
  top 3% of wallets by profit: share of the sum of positive profits, share of wallets with positive P&L."""
import numpy as np, pandas as pd
import paths
from trades_load import load

C = paths.RAW + __import__("os").sep
res = pd.concat([pd.read_csv(C + "valuation_markets_list.csv")[["condition_id", "resolved_yes"]],
                 pd.read_csv(C + "timing_markets_list.csv")[["condition_id", "resolved_yes"]]]).drop_duplicates("condition_id")
R = dict(zip(res.condition_id, res.resolved_yes))
rows = []
for co in ("anthropic", "spacex", "cerebras"):
    d = load(co)
    d["res"] = d.condition_id.map(R)
    if co == "anthropic":
        d.loc[d.event == "timing:will-anthropic-or-openai-ipo-first", "res"] = 1   # resolved "Anthropic" (mapped to Yes)
    pay = np.where(d.outcome == "Yes", d.res, 1 - d.res)
    d["pnl"] = np.where(d.side == "BUY", (pay - d.price) * d["size"], (d.price - pay) * d["size"])
    w = d.groupby("wallet").agg(usd=("usd", "sum"), pnl=("pnl", "sum"), n=("usd", "size")).sort_values("usd", ascending=False)
    w.to_csv(paths.out(f"wallets_{co}.csv"))
    n = len(w)
    k1, k3 = int(np.ceil(n * .01)), int(np.ceil(n * .03))
    p = w.pnl.sort_values(ascending=False)
    timing = d.event.astype(str).str.startswith("timing:")
    rows.append(dict(company=co, wallets=n, taker_usd_m=round(w.usd.sum() / 1e6, 2),
                     taker_usd_m_valuation=round(d.loc[~timing, "usd"].sum() / 1e6, 1), taker_usd_m_timing=round(d.loc[timing, "usd"].sum() / 1e6, 1),
                     top1pct_share_of_volume=round(w.usd.head(k1).sum() / w.usd.sum(), 3),
                     top3pct_share_of_positive_profits=round(p.head(k3).sum() / p[p > 0].sum(), 3),
                     share_wallets_profitable=round((w.pnl > 0).mean(), 3),
                     unresolved_trades=int(d.res.isna().sum())))
T = pd.DataFrame(rows)
T.to_csv(paths.out("trades_concentration.csv"), index=False)
print(T.to_string(index=False))
