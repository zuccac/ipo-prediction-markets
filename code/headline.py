"""Tables 3, 4 and B2, the Polymarket rows of Tables B1 and B4, and the numbers on the headline series in Section 6.
Headline series (series.py): Anthropic higher-strike brackets (main set below $1.25T), SpaceX "above $X" ladder.
Main bracket sets and Anthropic's finest strikes are the robustness columns of Table B2."""
import re, numpy as np, pandas as pd
import paths
from series import load, hourly_wide, survival_median

U = lambda s: pd.Timestamp(s, tz="UTC")
from deal import SHARES as SH, REAL, CLOSE
S = load(); raw = S["raw"]
HEAD = {"anthropic": S["ant"], "spacex": S["spx"]}


def last(s, ts):
    x = s.loc[:U(ts)].dropna()
    return x.iloc[-1] if len(x) else np.nan


def err(v, co):
    return (v / REAL[co] - 1) * 100


# main bracket sets (as a1_forecast_vs_offer.py)
EDGES = {"anthropic": [0, .6, .9, 1.2, 1.5, 1.8, 2.4], "spacex": [0, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.5]}
def bmed(p, e):
    if np.isnan(p).any() or p.sum() == 0: return np.nan
    p = p / p.sum(); c = np.cumsum(p); k = np.searchsorted(c, .5); prev = c[k - 1] if k > 0 else 0
    return e[k] + (e[k + 1] - e[k]) * (.5 - prev) / p[k]
MAIN = {}
for co in ("anthropic", "spacex"):
    h = pd.read_csv(paths.pack(f"pm_hourly_{co}.csv"), parse_dates=["ts_utc"]).set_index("ts_utc")
    cols = [c for c in h.columns if c.startswith("br_")]
    MAIN[co] = h[cols].apply(lambda x: bmed(x.values.astype(float), EDGES[co]), axis=1)

# Anthropic finest strikes
w = hourly_wide(raw[raw.event == "anthropic-ipo-closing-market-cap-above"])
FINE_A = survival_median(w, [float(re.findall(r"[\d.]+", c)[0]) for c in w.columns])

# probability on the realized bracket of the headline series
hs = hourly_wide(raw[raw.event == "anthropic-ipo-closing-market-cap-higher-strikes"])
val = [c for c in hs.columns if not c.startswith("No IPO")]
def p_ant(ts):
    r = hs.loc[:U(ts)].iloc[-1]
    return r["$1.25–$1.5T"] / r[val].sum(), r.sum()
sl = hourly_wide(raw[raw.event == "spacex-ipo-closing-market-cap-above"])
k_s = [float(re.findall(r"[\d.]+", c)[0]) for c in sl.columns]
def p_spx(ts, lo=2.0, hi=2.2):  # the ladder's own bracket holding the $2.105T close (strikes $0.2T apart)
    r = sl.loc[:U(ts)].iloc[-1]
    sv = pd.Series(r.values, index=k_s).dropna().sort_index()
    sv = pd.Series(np.minimum.accumulate(sv.values), index=sv.index)
    hiv = sv.get(hi, np.interp(hi, sv.index, sv.values))
    return sv.get(lo) - hiv

M = [("Before the public S-1", "2026-10-26 12:00", "2026-05-20 20:00"),
     ("Evening of the range or terms filing", "2026-11-10 18:00", "2026-06-03 21:00"),
     ("Hour before pricing", "2026-11-18 21:00", "2026-06-11 19:00"),
     ("Last hour before the first trade", "2026-11-19 16:00", "2026-06-12 15:00")]
rows = []
for lab, ta, ts in M:
    rows.append(dict(moment=lab, ant_head=round(err(last(HEAD["anthropic"], ta), "anthropic"), 1),
                     spx_head=round(err(last(HEAD["spacex"], ts), "spacex"), 1),
                     ant_main=round(err(last(MAIN["anthropic"], ta), "anthropic"), 1),
                     spx_main=round(err(last(MAIN["spacex"], ts), "spacex"), 1),
                     ant_fine=round(err(last(FINE_A, ta), "anthropic"), 1),
                     ant_head_T=round(last(HEAD["anthropic"], ta), 3), spx_head_T=round(last(HEAD["spacex"], ts), 3),
                     p_ant=round(p_ant(ta)[0], 3), rawsum_ant=round(p_ant(ta)[1], 3), p_spx=round(p_spx(ts), 3)))
T1 = pd.DataFrame(rows)
print(T1.to_string(index=False))
T1.to_csv(paths.out("table1_headline.csv"), index=False)

# raw sums of the Anthropic higher-strike set at hourly points from range to first trade
r = hs.loc[U("2026-10-26 12:00"):U("2026-11-19 16:00")].sum(axis=1)
print("Anthropic higher-strike raw sum, public S-1 to first trade: min %.3f max %.3f" % (r.min(), r.max()))
print("bounds of $1.25-1.5T bracket: %.1f%% to %.1f%%" % (err(1.25, "anthropic"), err(1.5, "anthropic")))

# Table 4 exact and Table B4 Polymarket column
D = [("Evening of the terms or range filing", "2026-06-03 21:00", "2026-11-10 18:00", 78),
     ("A few days later", "2026-06-05 21:00", "2026-11-14 12:00", 78),
     ("Hour before pricing", "2026-06-11 19:00", "2026-11-18 21:00", 78),
     ("Just after pricing", "2026-06-11 20:00", "2026-11-18 23:00", 83),
     ("Listing morning", "2026-06-12 12:00", "2026-11-19 12:00", 83),
     ("Last hour before the first trade", "2026-06-12 15:00", "2026-11-19 16:00", 83)]
NA, NS = SH["anthropic"], SH["spacex"]
d = []
for lab, t_s, t_a, b in D:
    vs, va = last(HEAD["spacex"], t_s), last(HEAD["anthropic"], t_a)
    us, ua = vs / (135 * NS / 1000) - 1, va / (b * NA / 1000) - 1
    ps, pa = vs / NS * 1000, va / NA * 1000
    d.append(dict(moment=lab, spx_U=round(us * 100, 1), ant_U=round(ua * 100, 1), ant_base=b,
                  spx_px=round(ps, 2), spx_err=round((ps / CLOSE["spacex"] - 1) * 100, 1),
                  ant_px=round(pa, 2), ant_err=round((pa / CLOSE["anthropic"] - 1) * 100, 1)))
T = pd.DataFrame(d); print(T.to_string(index=False)); T.to_csv(paths.out("table1d_table4_pm.csv"), index=False)

# range of Anthropic implied premium over $78, 10 Nov 13:00 to 18 Nov 21:00
a = HEAD["anthropic"].loc[U("2026-11-10 13:00"):U("2026-11-18 21:00")] / (78 * NA / 1000) - 1
print("Anthropic premium over $78, 10 Nov 13:00-18 Nov 21:00: min %.1f max %.1f" % (a.min() * 100, a.max() * 100))
print(a.resample("1D").agg(["min", "max", "last"]).mul(100).round(1))
