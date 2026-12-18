# Volume check over all contract sets (Section 4.3), alternative thresholds (Section 5.4) and timing of trading (Section 4.3).
# Inputs: ipo_events.json, trades/<slug>.json (from volume_before_pricing.py), volume_before_pricing.csv, scores.csv, deals.csv, ipo_list.csv.
import pandas as pd, json, os
from scipy import stats
import numpy as np


def spearman_p(x, y):
    """Spearman's rho with a two-sided p-value: exact (all permutations) for n < 10, else scipy's t approximation."""
    import itertools
    r = stats.spearmanr(x, y)
    n = len(x)
    if n >= 10: return r[0], r[1]
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    null = np.array([stats.spearmanr(rx, p)[0] for p in itertools.permutations(ry)])
    return r[0], float(np.mean(np.abs(null) >= abs(r[0]) - 1e-12))
ev = {e["slug"]: e.get("volume") for e in json.load(open("ipo_events.json")) if isinstance(e, dict)}
gaps = []
for f in sorted(os.listdir("trades")):
    s = f[:-5]; T = pd.DataFrame(json.load(open("trades/" + f)))
    if s in ev and ev[s]: gaps.append((T["size"].sum() if len(T) else 0) / ev[s] - 1)
print(f"contract sets checked {len(gaps)}, largest gap {max(abs(g) for g in gaps):.4f}")

V = pd.read_csv("volume_before_pricing.csv"); d = pd.read_csv("scores.csv")
m = d[(d.moment == "M1") & d.err_mkt.notna() & d.ret1.notna()].merge(V, on="company")
m["imp"] = (1 + m.err_mkt) / (1 + m.err_offer) - 1; m["win"] = m.err_mkt.abs() < m.err_offer.abs()
for thr in [3e4, 4e4, 6e4]:
    for lab, s in [(">=", m[m.face_pre >= thr]), ("<", m[m.face_pre < thr])]:
        r = spearman_p(s.imp.values, s.ret1.values)
        print(f"{lab}{thr:,.0f} n={len(s)} rho {r[0]:.2f} p={r[1]:.3f} closer {s.win.sum()}/{len(s)} "
              f"market {s.err_mkt.abs().mean():.3f} offer {s.err_offer.abs().mean():.3f}")

D = pd.read_csv("deals.csv").set_index("company"); L = pd.read_csv("ipo_list.csv").set_index("company")
M1 = d[d.moment == "M1"].set_index("company").t_utc; out = []
for co in M1.index:
    T = pd.DataFrame(json.load(open(f"trades/{L.loc[co, 'main_event']}.json")))
    t = pd.to_datetime(T.timestamp, unit="s", utc=True); tot = T["size"].sum()
    a = pd.Timestamp(M1[co]); a = a.tz_localize("UTC") if a.tzinfo is None else a
    ft = pd.Timestamp(f"{D.loc[co, 'listing_date']} {D.loc[co, 'first_trade_et']}").tz_localize("America/New_York").tz_convert("UTC")
    out.append(dict(before_cutoff=T["size"][t <= a].sum() / tot, cutoff_to_first_trade=T["size"][(t > a) & (t < ft)].sum() / tot,
                    after_first_trade=T["size"][t >= ft].sum() / tot))
o = pd.DataFrame(out); print("IPOs", len(o)); print("median shares of face value traded\n", o.median().round(3))
