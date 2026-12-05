"""Tables 1b, 1c, 1d and 6 of the paper (headline.py gives Table 1 and the headline versions of 1b-1d).
  Table 1b: historical benchmarks, offer price x (1 + expected first-day return), against the first-day close
  Table 1c: median forecast error with the main bracket sets and with the finest ("above $X") strikes
  Table 1d: market-implied first-day return over the latest deal price (most liquid ladders, series.py)
  Table 6:  close-to-close returns after the first-day close, raw and net of the Nasdaq Composite
Inputs: data/polymarket_raw/valuation_prices_hourly_raw.csv(.gz), data_pack/pm_hourly_*.csv; closes for Table 6 from deal.py.
Outputs (results folder): table1b.csv, table1c.csv, table1d.csv, table4.csv.
The Polymarket rows of Table 1b repeat Table 1 and Table 1c; its perpetual-futures rows come from perps_vs_pm.py.
"""
import re
import numpy as np, pandas as pd
import paths
from series import load, hourly_wide, survival_median

UTC = lambda s: pd.Timestamp(s, tz="UTC")
from deal import SHARES as SH, REAL
OFFER = {"anthropic": 83.0, "spacex": 135.0}
RANGE_POS = {"anthropic": "above", "spacex": "within"}   # SpaceX sold at a fixed price, treated as within

# ---------------- Table 1b: cell means from Ritter (2026), IPOs-Underpricing.pdf and IPOs-Tech.pdf
# 2020-2025 means are averages of the yearly figures weighted by the number of IPOs in each year.
BENCH = [("Offer price", 0.0),
         ("Offer + 19.0% (all IPOs 1980-2025)", 0.190),
         ("Offer + 13.3% (sales of $500m or more, 2001-2025)", 0.133),
         ("Offer + 7.0% (proceeds-weighted, 1980-2025)", 0.070),
         ("Offer + 31.6% (all IPOs 2020-2025)", 0.316),
         ("Offer + 51% above range, + 21% within (2020-2025)", None),
         ("Offer + 37.4% (tech IPOs 2020-2025)", 0.374)]


def err(cap, co):
    return (cap / REAL[co] - 1) * 100


rows = []
for lab, r in BENCH:
    e = {}
    for co in ("spacex", "anthropic"):
        rr = r if r is not None else (0.51 if RANGE_POS[co] == "above" else 0.21)
        e[co] = err(OFFER[co] * SH[co] / 1000 * (1 + rr), co)
    rows.append(dict(forecast=lab, spacex=round(e["spacex"], 1), anthropic=round(e["anthropic"], 1),
                     mae=round((abs(e["spacex"]) + abs(e["anthropic"])) / 2, 1)))

# ---------------- main bracket sets (as in a1_forecast_vs_offer.py)
EDGES = {"anthropic": [0, .6, .9, 1.2, 1.5, 1.8, 2.4], "spacex": [0, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.5]}
WIN = {"anthropic": "br_1.2-1.5T", "spacex": "br_2.0-2.5T"}


def bracket_median_row(p, edges):
    if np.isnan(p).any() or p.sum() == 0:
        return np.nan
    p = p / p.sum(); c = np.cumsum(p); k = np.searchsorted(c, .5)
    prev = c[k - 1] if k > 0 else 0
    return edges[k] + (edges[k + 1] - edges[k]) * (.5 - prev) / p[k]


BR = {}
for co in ("anthropic", "spacex"):
    h = pd.read_csv(paths.pack(f"pm_hourly_{co}.csv"), parse_dates=["ts_utc"]).set_index("ts_utc")
    cols = [c for c in h.columns if c.startswith("br_")]
    BR[co] = (h[cols].apply(lambda x: bracket_median_row(x.values.astype(float), EDGES[co]), axis=1), h[WIN[co]])

# ---------------- finest strikes: "above $X" ladders, survival made monotone, linear between strikes
S = load()
raw = S["raw"]
FINE, SURV = {}, {}
for co, ev in (("anthropic", "anthropic-ipo-closing-market-cap-above"), ("spacex", "spacex-ipo-closing-market-cap-above")):
    w = hourly_wide(raw[raw.event == ev])
    strikes = [float(re.findall(r"[\d.]+", c)[0]) for c in w.columns]
    FINE[co] = survival_median(w, strikes)
    SURV[co] = (w, strikes)


def last(s, ts):
    x = s.loc[:UTC(ts)].dropna()
    return x.iloc[-1] if len(x) else np.nan


def p_interval(co, ts, lo, hi):
    w, k = SURV[co]
    row = w.loc[:UTC(ts)].iloc[-1]
    sv = pd.Series(row.values, index=k).dropna().sort_index()
    sv = pd.Series(np.minimum.accumulate(sv.values), index=sv.index)
    return sv.get(lo, np.nan) - sv.get(hi, np.nan)


# moments: last full hour before each event (same stamps as a1_forecast_vs_offer.py)
M = {"Before the public S-1": {"anthropic": "2026-10-26 12:59", "spacex": "2026-05-20 20:39"},
     "Hour before pricing": {"anthropic": "2026-11-18 21:52", "spacex": "2026-06-11 19:02"},
     "After pricing, before first trade": {"anthropic": "2026-11-19 16:47", "spacex": "2026-06-12 15:45"}}
c_rows = []
for lab, tt in M.items():
    r = dict(moment=lab)
    for co in ("anthropic", "spacex"):
        r[f"{co}_brackets"] = round(err(last(BR[co][0], tt[co]), co), 1)
        r[f"{co}_finest"] = round(err(last(FINE[co], tt[co]), co), 1)
    c_rows.append(r)
t = M["After pricing, before first trade"]
c_rows.append(dict(moment="Probability on the realized strike interval, after pricing",
                   anthropic_brackets=round(last(BR["anthropic"][1], t["anthropic"]) * 100),
                   anthropic_finest=round(p_interval("anthropic", t["anthropic"], 1.25, 1.3) * 100),
                   spacex_brackets=round(last(BR["spacex"][1], t["spacex"]) * 100),
                   spacex_finest=round(p_interval("spacex", t["spacex"], 2.0, 2.2) * 100)))
T1c = pd.DataFrame(c_rows)

# Polymarket rows of Table 1b
ev, ap = c_rows[1], c_rows[2]
for lab, sp, an in (("Polymarket, hour before pricing", ev["spacex_brackets"], ev["anthropic_brackets"]),
                    ("Polymarket, after pricing, before first trade", ap["spacex_brackets"], ap["anthropic_brackets"]),
                    ("Same, finest strikes", ap["spacex_finest"], ap["anthropic_finest"])):
    rows.append(dict(forecast=lab, spacex=sp, anthropic=an, mae=round((abs(sp) + abs(an)) / 2, 1)))
T1b = pd.DataFrame(rows)

# ---------------- Table 1d: implied first-day return over the latest public deal price (most liquid ladders)
NA, NS = SH["anthropic"], SH["spacex"]
ant, spx = S["ant"], S["spx"]
D = [("Evening of the terms or range filing", "2026-06-03 21:00", "2026-11-10 12:00", 78),
     ("A few days later", "2026-06-05 21:00", "2026-11-14 12:00", 78),
     ("Hour before pricing", "2026-06-11 19:00", "2026-11-18 21:00", 78),
     ("Just after pricing", "2026-06-11 20:00", "2026-11-18 23:00", 83),
     ("Listing morning", "2026-06-12 12:00", "2026-11-19 12:00", 83),
     ("Last hour before the first trade", "2026-06-12 15:00", "2026-11-19 16:00", 83)]
d_rows = []
for lab, ts_s, ts_a, base in D:
    us = last(spx, ts_s) / (135 * NS / 1000) - 1
    ua = last(ant, ts_a) / (base * NA / 1000) - 1
    d_rows.append(dict(moment=lab, spacex_hour=ts_s, spacex_pct=round(us * 100), anthropic_hour=ts_a,
                       anthropic_base=f"${base}", anthropic_pct=round(ua * 100)))
ua_own = last(ant, "2026-11-18 21:00") / (83.4 * NA / 1000) - 1    # over the market's own offer forecast ($83.4)
d_rows.append(dict(moment="Hour before pricing, over the market's offer forecast ($83.4)", anthropic_pct=round(ua_own * 100)))
d_rows.append(dict(moment="Realized", spacex_pct=round((REAL["spacex"] / (135 * SH["spacex"] / 1000) - 1) * 100, 1),
                   anthropic_pct=round((REAL["anthropic"] / (83 * SH["anthropic"] / 1000) - 1) * 100, 1)))
T1d = pd.DataFrame(d_rows)

# ---------------- Table 6: returns after the first-day close
# Closes on the listing day and on trading days 1, 5, 20 and 60 after it (4 for Anthropic), typed into deal.py
# from Yahoo Finance history pages (Nasdaq Composite, CBRS, SPCX) and Nasdaq official closing prices (ANT).
import io
from deal import PUBLIC_CLOSE_CSV
P = pd.read_csv(io.StringIO(PUBLIC_CLOSE_CSV), parse_dates=["date"]).set_index("date")
DAYS = {"CBRS": {0: "2026-05-14", 1: "2026-05-15", 5: "2026-05-21", 20: "2026-06-12", 60: "2026-08-11"},
        "SPCX": {0: "2026-06-12", 1: "2026-06-15", 5: "2026-06-22", 20: "2026-07-14", 60: "2026-09-09"},
        "ANT": {0: "2026-11-19", 1: "2026-11-20", 4: "2026-11-25"}}
r4 = []
for k in (1, 5, 20, 60):
    r = dict(trading_days=k)
    for tk, dd in DAYS.items():
        kk = k if k in dd else (4 if k == 5 and tk == "ANT" else None)
        if kk is None:
            r[tk] = "n.a."; continue
        d0, d1 = pd.Timestamp(dd[0]), pd.Timestamp(dd[kk])
        ret = P.loc[d1, tk] / P.loc[d0, tk] - 1
        mret = P.loc[d1, "CCMP"] / P.loc[d0, "CCMP"] - 1
        r[tk] = f"{ret * 100:+.1f}% ({(ret - mret) * 100:+.1f}%)" + (f", day {kk}" if kk < k else "")
    r4.append(r)
T4 = pd.DataFrame(r4)

for name, T in (("table1b", T1b), ("table1c", T1c), ("table1d", T1d), ("table4", T4)):
    T.to_csv(paths.out(name + ".csv"), index=False)
    print(f"\n=== {name}\n" + T.to_string(index=False))
