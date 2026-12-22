# Checks added in v3.11 (Sections 5.1, 5.3, 5.4 and Online Appendix G.5):
#  1. a historical-premium point benchmark: range midpoint or offer price times (1 + long-run mean first-day return),
#     with the mean taken from Ritter (2026): 19.0% for all US IPOs 1980-2025 (31.6% for 2020-2025 as a check);
#  2. implied first-day returns measured against the range midpoint, which was public at the cut-off,
#     and the spread of implied against realized returns;
#  3. volume before pricing against the market's absolute error and against its error relative to the offer,
#     with Figure 3;
#  4. the sample attrition from 57 IPOs to the scored forecasts;
#  5. absolute log errors (Table G4) and 6. volume against the offer's own error (added in v3.12).
# Reads scores.csv, deals.csv, ranges.csv, benchmark.csv, benchmark_realtime.csv and volume_before_pricing.csv
# in the folder it is run from. Shares cancel: every point forecast is scored against the same share count.
import pandas as pd, numpy as np
from scipy import stats

rng = np.random.default_rng(20261203); B = 20000
def ci(x):
    x = np.asarray(x); bs = rng.choice(x, (B, len(x))).mean(1)
    return x.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)

s = pd.read_csv("scores.csv")
d = pd.read_csv("deals.csv")[["company", "ticker"]]
r = pd.read_csv("ranges.csv")
s = s.merge(d, on="company").merge(r[["ticker", "range_lo", "range_hi"]], on="ticker")
s["mid"] = (s.range_lo + s.range_hi) / 2
# errors as signed fractions of the first-day value
s["err_mid"] = s.mid / s.close - 1
for prem, tag in [(0.19, "19"), (0.316, "316")]:
    s["err_mid" + tag] = s.mid * (1 + prem) / s.close - 1
    s["err_off" + tag] = s.offer * (1 + prem) / s.close - 1

print("1. Historical-premium benchmark: mean |error| and paired difference |market| - |benchmark| (points; negative = market better)")
for mo, lab in [("M1", "Day before"), ("M2", "First trade")]:
    z = s[(s.moment == mo) & s.err_mkt.notna()]
    for sub, q in [("Clean", z[z.clean == True]), ("Clean, without ten seen", z[(z.clean == True) & (~z.seen_before)]), ("All", z)]:
        cols = [("mid19", "midpoint + 19.0%"), ("off19", "offer + 19.0%"), ("mid316", "midpoint + 31.6%"), ("off316", "offer + 31.6%"), ("mid", "midpoint")] if mo == "M1" \
            else [("off19", "offer + 19.0%"), ("off316", "offer + 31.6%")]
        for c, name in cols:
            g = q.err_mkt.abs() - q["err_" + c].abs(); m, lo, hi = ci(g)
            print(f"{lab:11s} {sub:24s} {name:17s} n={len(q):2d} market {100*q.err_mkt.abs().mean():5.1f} bench {100*q['err_'+c].abs().mean():5.1f} "
                  f"diff {100*m:+6.1f} [{100*lo:+6.1f}, {100*hi:+6.1f}] market closer {int((q.err_mkt.abs() < q['err_'+c].abs()).sum())}/{len(q)}")

print("\n2. Implied first-day returns, day before listing")
z = s[(s.moment == "M1") & s.err_mkt.notna()].copy()
z["imp_off"] = (1 + z.err_mkt) / (1 + z.err_offer) - 1          # against the offer (not yet public)
z["real_off"] = z.close / z.offer - 1
z["imp_mid"] = (1 + z.err_mkt) * z.close / z.mid - 1            # against the range midpoint (public)
z["real_mid"] = z.close / z.mid - 1
for sub, q in [("All", z), ("Clean", z[z.clean == True])]:
    for base in ["off", "mid"]:
        rho, p = stats.spearmanr(q["imp_" + base], q["real_" + base])
        print(f"{sub:5s} vs {base}: n={len(q)} median implied {100*q['imp_'+base].median():5.1f}% realized {100*q['real_'+base].median():5.1f}% "
              f"SD implied {100*q['imp_'+base].std():5.1f} SD realized {100*q['real_'+base].std():5.1f} IQR implied "
              f"{100*(q['imp_'+base].quantile(.75)-q['imp_'+base].quantile(.25)):5.1f} IQR realized {100*(q['real_'+base].quantile(.75)-q['real_'+base].quantile(.25)):5.1f} "
              f"Spearman {rho:+.2f} p={p:.2f}")

print("\n3. Volume before pricing and accuracy, clean day-before forecasts")
V = pd.read_csv("volume_before_pricing.csv")[["company", "face_pre"]]
c = z[z.clean == True].merge(V, on="company")
c["rel"] = c.err_mkt.abs() - c.err_offer.abs(); c["lv"] = np.log10(c.face_pre.clip(lower=1))
for sub, q in [("Clean", c), ("Clean, without ten seen", c[~c.seen_before])]:
    for y, name in [("rel", "|market| - |offer|"), ("abs", "|market|")]:
        yy = q.rel if y == "rel" else q.err_mkt.abs()
        rho, p = stats.spearmanr(q.face_pre, yy)
        print(f"{sub:24s} n={len(q):2d} Spearman(volume, {name:18s}) {rho:+.2f} p={p:.3f}")
c[["company", "seen_before", "face_pre", "err_mkt", "err_offer", "rel"]].to_csv("volume_accuracy.csv", index=False)
try:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.4, 3.9))
    for seen, mk, lab in [(False, "o", "Not examined in advance"), (True, "^", "Among the ten examined in advance")]:
        q = c[c.seen_before == seen]
        ax.scatter(q.face_pre.clip(lower=100), 100 * q.rel, marker=mk, s=34,
                   facecolors="none" if not seen else "black", edgecolors="black", linewidths=0.9, label=lab)
    ax.set_xscale("log"); ax.axhline(0, color="grey", lw=0.8); ax.axvline(40000, color="grey", lw=0.8, ls="--")
    ax.set_xlabel("Volume before pricing (face value, $, log scale)")
    ax.set_ylabel("|market error| − |offer error| (points)")
    ax.text(42000, ax.get_ylim()[1] * 0.92, "$40,000", fontsize=8, color="grey")
    ax.legend(frameon=False, fontsize=8, loc="lower left"); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig("figure3_volume_accuracy.png", dpi=200)
    print("saved figure3_volume_accuracy.png")
except ImportError:
    print("matplotlib not installed: figure skipped")

print("\n4. Sample attrition")
b = pd.read_csv("benchmark.csv"); bt = pd.read_csv("benchmark_realtime.csv")
for mo in ["M1", "M2"]:
    q = s[s.moment == mo]; ok = q[q.status == "ok"]
    print(f"{mo}: IPOs {len(q)} | with prices {len(ok)} | defined median {ok.err_mkt.notna().sum()} | clean {int(ok.clean.sum())} | "
          f"clean with median {int((ok.clean & ok.err_mkt.notna()).sum())} | clean with median, not seen {int((ok.clean & ok.err_mkt.notna() & ~ok.seen_before).sum())} | "
          f"benchmark (8+ earlier IPOs) {int(((b.moment==mo)).sum())}, clean {int(((b.moment==mo)&b.clean).sum())}, clean not seen {int(((b.moment==mo)&b.clean&~b.seen).sum())} | "
          f"read counts clean {int(((bt.moment==mo)&bt.clean).sum())}, clean not seen {int(((bt.moment==mo)&bt.clean&~bt.seen).sum())}")

print("\n5. Absolute log errors |log(forecast / first-day value)|, in log points x 100 (the median is the optimal point forecast under this loss)")
for mo, lab in [("M1", "Day before"), ("M2", "First trade")]:
    z = s[(s.moment == mo) & s.err_mkt.notna()].copy()
    le = lambda e: np.abs(np.log1p(e))
    for sub, q in [("Clean", z[z.clean == True]), ("Clean, without ten seen", z[(z.clean == True) & (~z.seen_before)]), ("All", z)]:
        cols = [("offer", "offer"), ("mid19", "midpoint + 19.0%")] if mo == "M1" else [("offer", "offer"), ("off19", "offer + 19.0%")]
        for cc, name in cols:
            eb = q.err_offer if cc == "offer" else q["err_" + cc]
            g = le(q.err_mkt) - le(eb); m, lo, hi = ci(g)
            print(f"{lab:11s} {sub:24s} vs {name:17s} n={len(q):2d} market {100*le(q.err_mkt).mean():5.1f} bench {100*le(eb).mean():5.1f} "
                  f"diff {100*m:+6.1f} [{100*lo:+6.1f}, {100*hi:+6.1f}] market closer {int((le(q.err_mkt) < le(eb)).sum())}/{len(q)}")

print("\n6. Volume before pricing and the offer's own error, clean day-before forecasts")
for sub, q in [("Clean", c), ("Clean, without ten seen", c[~c.seen_before])]:
    rho, p = stats.spearmanr(q.face_pre, q.err_offer.abs())
    print(f"{sub:24s} n={len(q):2d} Spearman(volume, |offer|) {rho:+.2f} p={p:.3f}")
