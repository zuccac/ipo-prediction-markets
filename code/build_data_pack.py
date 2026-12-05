"""Builds data_pack/pm_hourly_anthropic.csv and data_pack/pm_hourly_spacex.csv, the hourly series of the main
bracket sets, from the raw Polymarket files.

Inputs (made by pm_valuation_history_collector.py and pm_timing_history_collector.py):
  data/polymarket_raw/valuation_prices_hourly_raw.csv(.gz)
  data/polymarket_raw/timing_prices_hourly.csv(.gz)

Construction:
  - Main bracket sets: Anthropic event anthropic-ipo-closing-market-cap-979 (six brackets from <$0.6T to $1.8T+),
    SpaceX event spacex-ipo-closing-market-cap (seven brackets from <$1.0T to $3.5T+). "No IPO" outcomes excluded.
  - Each raw point keeps its own time stamp: a price-history point stamped t is the price at t (its hourly changes
    match trade prices best with no lag). The series is put on an hourly grid and carried forward, and bracket
    prices are divided by their sum (columns br_*), rounded to 4 decimals.
  - expected_cap_T: sum of normalized bracket prices times bracket values in $ trillion: Anthropic 0.5, 0.75, 1.05,
    1.35, 1.65, 2.0; SpaceX 0.8, 1.25, 1.75, 2.25, 2.75, 3.25, 3.75 (bracket midpoints; open ends set as listed).
  - Timing columns: last price of the named market, on the same hourly grid.
  - Every column is carried forward to the end of each window, so the last hours after trading stopped repeat
    the last price.
  - Windows: Anthropic 28 May-5 June 2026 and 1 October-20 November 2026; SpaceX 28 March-5 April 2026 and
    13 May-14 June 2026 (UTC, inclusive).
"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, ".")
try:
    import paths
    VAL, TIM, OUTF = paths.raw("valuation_prices_hourly_raw.csv"), paths.raw("timing_prices_hourly.csv"), paths.pack
except Exception:  # standalone use: files in the current folder
    VAL, TIM, OUTF = "valuation_prices_hourly_raw.csv.gz", "timing_prices_hourly.csv.gz", (lambda f: f)

SPEC = {
    "anthropic": dict(
        event="anthropic-ipo-closing-market-cap-979",
        labels=["<0.6T", "0.6–0.9T", "0.9–1.2T", "1.2–1.5T", "1.5–1.8T", "1.8T+"],
        cols=["br_<0.6T", "br_0.6-0.9T", "br_0.9-1.2T", "br_1.2-1.5T", "br_1.5-1.8T", "br_>=1.8T"],
        values=[0.5, 0.75, 1.05, 1.35, 1.65, 2.0],
        timing={"p_before_2027": "Anthropic IPO before 2027?",
                "p_by_dec31": "Will Anthropic IPO by December 31, 2026?",
                "p_vs_openai": "Will Anthropic or OpenAI IPO first?"},
        windows=[("2026-05-28 00:00", "2026-06-05 00:00"), ("2026-10-01 00:00", "2026-11-20 01:00")]),
    "spacex": dict(
        event="spacex-ipo-closing-market-cap",
        labels=["<1.0T", "1.0T-1.5T", "1.5T-2.0T", "2.0T-2.5T", "2.5T-3.0T", "3.0T-3.5T", "3.5T+"],
        cols=["br_<1.0T", "br_1.0-1.5T", "br_1.5-2.0T", "br_2.0-2.5T", "br_2.5-3.0T", "br_3.0-3.5T", "br_>=3.5T"],
        values=[0.8, 1.25, 1.75, 2.25, 2.75, 3.25, 3.75],
        timing={"p_by_jun30": "Will SpaceX IPO by June 30, 2026?"},
        windows=[("2026-03-28 00:00", "2026-04-05 00:00"), ("2026-05-13 00:00", "2026-06-14 00:00")]),
}


def hourly(df, key, keep):
    d = df[df[key].isin(keep)].copy()
    d["h"] = pd.to_datetime(d.time_utc, utc=True)    # v2: the point's own time
    w = d.pivot_table(index="h", columns=key, values="price_yes", aggfunc="last")
    return w.resample("1h").last().ffill()


def build(co, val, tim):
    s = SPEC[co]
    w = hourly(val[val.event == s["event"]], "label", s["labels"])[s["labels"]]
    p = w.div(w.sum(axis=1), axis=0)
    out = pd.DataFrame(index=p.index)
    out["expected_cap_T"] = (p.values * np.array(s["values"])).sum(axis=1)
    for c, l in zip(s["cols"], s["labels"]):
        out[c] = p[l]
    t = hourly(tim, "question", list(s["timing"].values()))
    for c, q in s["timing"].items():
        out[c] = t[q].reindex(out.index) if q in t else np.nan
    grid = pd.DatetimeIndex([])
    for a, b in s["windows"]:
        grid = grid.append(pd.date_range(pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC"), freq="1h"))
    # last available value carried to the end of each window (prices stop shortly after the listing)
    out = out.reindex(out.index.union(grid)).ffill().reindex(grid).round(4)
    out.index.name = "ts_utc"
    return out


if __name__ == "__main__":
    val, tim = pd.read_csv(VAL), pd.read_csv(TIM)
    for co in SPEC:
        o = build(co, val, tim)
        o.to_csv(OUTF(f"pm_hourly_{co}.csv"))
        print(co, len(o), "rows")
