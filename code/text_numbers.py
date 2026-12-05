"""Numbers cited in the text that no table script prints.
  Section 3.2: valuation and timing volumes (face value), Polymarket and Kalshi
  Section 3.2 and 6: raw bracket sums at the Table 1 moments, with the No-IPO outcome
  Section 5.1, Table 5: offer-price market an hour before the Anthropic pricing was reported
  Section 5.3: Cerebras offer-based benchmarks (Table 1b's terms) and P(first-day cap >= $50bn) on 8-10 May
  Section 5.4, Table 3 notes: net flow without the largest wallet
  Appendix A.4: Kalshi lead-left underwriter prices around Anthropic's public S-1
Inputs: data/polymarket_raw/*, data/kalshi_anthropic_long.csv, trades_compact/, results of a1_forecast_vs_offer.py and
cerebras_analysis.py (run those first; run_all.py does). Output: printed, saved by run_all.py as text_numbers.log."""
import pandas as pd
import paths
from trades_load import load

UTC = lambda s: pd.Timestamp(s, tz="UTC")
V = pd.read_csv(paths.raw("valuation_markets_list.csv"))
T = pd.read_csv(paths.raw("timing_markets_list.csv"))
P = pd.read_csv(paths.raw("valuation_prices_hourly_raw.csv"))
P["t"] = pd.to_datetime(P.time_utc, utc=True)

print("== Section 3.2: volumes at face value ($m)")
print("valuation-related:", V.groupby("company").volume.sum().div(1e6).round(1).to_dict())
a = T[T.company == "anthropic"]
date = a[a.event.isin(["anthropic-ipo-by", "anthropic-ipo-before-2027"])].volume.sum() / 1e6
print(f"Anthropic IPO-date contracts on Polymarket: {date:.1f} (all timing markets {a.volume.sum() / 1e6:.1f})")
K = pd.read_csv(paths.data("kalshi_anthropic_long.csv"), parse_dates=["ts"])
print(f"Anthropic IPO-date contracts on Kalshi (KXIPOANTHROPIC): {K[K.ticker.str.startswith('KXIPOANTHROPIC')].volume.sum() / 1e6:.1f}")

print("\n== Raw bracket sums at the Table 1 moments (main bracket sets)")
EV = {"anthropic": "anthropic-ipo-closing-market-cap-979", "spacex": "spacex-ipo-closing-market-cap"}
m = pd.read_csv(paths.out("a1_moments.csv"))
sums = []
for _, r in m.iterrows():
    x = P[(P.event == EV[r.company]) & (P.t <= pd.Timestamp(r.hour_used))]
    last = x.sort_values("t").groupby("label").price_yes.last()
    no = last[last.index.str.startswith("No IPO")].sum()
    sums.append(last.sum())
    print(f"{r.company:9s} {r.moment[:50]:50s} sum {last.sum():.3f}  No-IPO {no:.3f}")
print(f"range, including No-IPO: {min(sums):.2f}-{max(sums):.2f}")

print("\n== Offer-price market, 18 Nov 21:00 UTC (pricing reported 21:53)")
x = P[(P.event == "what-will-anthropics-ipo-price-per-share-be") & (P.time_utc == "2026-11-18 21:00")].set_index("label").price_yes
print(f"$82.01 to $86: raw {x['$82.01 to $86']:.3f}, normalized {x['$82.01 to $86'] / x.sum():.3f}")

print("\n== Cerebras: offer-based benchmarks in Table 1b's terms (offer $185, prospectus shares, close $311.07)")
from deal import SHARES, REAL
cap = 185 * SHARES['cerebras']
for lab, u in [("offer", 0), ("+19.0%", .19), ("+13.3%", .133), ("+7.0%", .07), ("+31.6%", .316), ("+37.4%", .374), ("+51% (above range)", .51)]:
    print(f"{lab:20s} {100 * (cap * (1 + u) / (REAL['cerebras']*1000) - 1):+.1f}%")
h = pd.read_csv(paths.out("cerebras_hourly_distribution.csv"), parse_dates=["ts"]).set_index("ts").p_ge50
print("P(>= $50bn): 8 May 16:00 %.3f, 8 May 18:00 %.3f, max on 9 May %.3f, 10 May 05:00 %.3f" % (
    h[UTC("2026-05-08 16:00")], h[UTC("2026-05-08 18:00")], h["2026-05-09"].max(), h[UTC("2026-05-10 05:00")]))
print("10 May jumps (hourly series): 07:00 %.3f -> 08:00 %.3f; 14:00 %.3f -> 15:00 %.3f" % tuple(
    h[UTC(t)] for t in ("2026-05-10 07:00", "2026-05-10 08:00", "2026-05-10 14:00", "2026-05-10 15:00")))

print("\n== Table 3 notes: net bullish flow without the largest wallet ($k)")
for co, t, w in (("anthropic", "2026-11-19 16:48", "pre"), ("spacex", "2026-06-11 19:03", "post")):
    d = load(co); d = d[d.event.str.endswith("-above")]
    a_, b_ = (-3, 0) if w == "pre" else (0, 3)
    y = d[(d.t >= UTC(t) + pd.Timedelta(hours=a_)) & (d.t < UTC(t) + pd.Timedelta(hours=b_))]
    z = y[y.wallet != y.groupby("wallet").usd.sum().idxmax()]
    print(f"{co} {w}: all {(y.dir * y.usd).sum() / 1e3:+.1f}, without the largest wallet {(z.dir * z.usd).sum() / 1e3:+.1f}")

print("\n== Appendix A.4: Kalshi lead-left underwriter, 26 Oct (public S-1 at 13:00 UTC), quote midpoints")
x = K[K.ticker.str.startswith("KXANTHROPICLEADLEFT") & K.ts.between(UTC("2026-10-26 10:00"), UTC("2026-10-26 16:00"))]
print(x.pivot_table(index="ts", columns="yes_sub_title", values="mid")[["Morgan Stanley", "Goldman Sachs"]].round(3).to_string())
