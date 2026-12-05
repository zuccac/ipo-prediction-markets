"""Score every USD IPO with a Polymarket first-day market-cap contract, following
the scoring rules written down before the IPOs not seen in advance were scored (Section 4.4), with one amendment.

Inputs (frozen): prices.csv, brackets.csv, ipo_list_realtime.csv,
deals.csv, shares.csv.  Outputs: scores_realtime.csv, tests_realtime.txt.

Rules
- Scored event: the company's main event (most volume).  'No IPO ...' and 'Other' contracts dropped.
- Price of a contract at moment t: its last hourly point stamped strictly before t.
- M1: last point before 16:00 New York time on the weekday before the first trading day
  (amendment; pricing-release times were not collected, so the 'earlier release' exception
  is never applied).  M2: last point before the first trade (New York time from massive.com
  or the press); where no first-trade time was found, before 09:30 New York time (flagged).
- Forecast: bracket prices / their sum.  Clean if raw sum in [0.9, 1.1].
- Ladder events ('above $X'), here only SpaceX: probabilities of the implied brackets are
  differences of adjacent 'above' prices (negatives set to 0, then normalised).  There is no
  raw sum; the ladder is called clean if no adjacent pair is out of order by more than 0.05.
  This rule is not in the plan and is flagged.
- Close: official close where recorded (deals.csv, close_official), else massive.com last
  regular-session trade (flagged).
"""
import re, sys
import numpy as np, pandas as pd
from zoneinfo import ZoneInfo
from scipy import stats

NY = ZoneInfo("America/New_York")
U = {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}
SEEN = {"SpaceX", "Anthropic", "Cerebras", "SOLV Energy", "ARKO Petroleum", "Agomab Therapeutics",
        "Medline", "StubHub", "Navan", "Reddit"}


def _num(x, unit=None):
    x = x.strip().replace("$", "").replace(",", "")
    m = re.match(r"([\d.]+)\s*([kmbtKMBT])?", x)
    u = m.group(2) or unit
    return float(m.group(1)), (u.lower() if u else None)


def edges(lab):
    s = re.sub(r"(?i)yuan|usd|hkd", "", lab.replace("–", "-").replace("—", "-").replace(" ", ""))
    if s.startswith("<"):
        v, u = _num(s[1:]); return -np.inf, v * U[u]
    s = s.replace("≥", ">")
    if s.startswith(">"):
        v, u = _num(s[1:]); return v * U[u], np.inf
    if s.endswith("+"):
        v, u = _num(s[:-1]); return v * U[u], np.inf
    a, c = s.split("-", 1)
    vb, ub = _num(c); va, ua = _num(a, ub)
    return va * U[ua], vb * U[ub]


def ts_ny(date, hhmm):
    return pd.Timestamp(f"{date} {hhmm}", tz=NY).tz_convert("UTC").tz_localize(None)


P = pd.read_csv("prices.csv", parse_dates=["t_utc"])
B = pd.read_csv("brackets.csv")
L = pd.read_csv("ipo_list_realtime.csv")
D = pd.read_csv("deals.csv")
S = pd.read_csv("shares.csv")
X = (L[(L.status == "listed") & (L.currency == "USD")][["company", "main_event"]]
     .merge(D, on="company", how="left").merge(S[["company", "shares_m"]], on="company", how="left"))
assert len(X) == 57, len(X)

rows = []
for d in X.itertuples():
    b = B[(B.event == d.main_event) & ~B.label.str.contains(r"^No |^Other$", regex=True)].copy()
    vol = B[B.event == d.main_event].volume.sum()
    p = P[P.event == d.main_event]
    b[["lo", "hi"]] = b.label.apply(lambda l: pd.Series(edges(l)))
    ladder = bool((b.hi == np.inf).all() and len(b) > 2)
    b = b.sort_values("lo").reset_index(drop=True)
    if ladder:
        th = b.lo.values
        k_real = int(b.won.sum())               # index of the implied bracket that held the close
        br = [(-np.inf, th[0])] + [(th[i], th[i + 1]) for i in range(len(th) - 1)] + [(th[-1], np.inf)]
    else:
        won = b.index[b.won]
        assert len(won) == 1, (d.company, list(b.label[b.won]))
        k_real = int(won[0]); br = list(zip(b.lo, b.hi))
    close = d.close_official if pd.notna(d.close_official) else d.first_day_last
    close_src = "official" if pd.notna(d.close_official) else ("massive last trade" if pd.notna(close) else "missing")
    actual = d.shares_m * 1e6 * close if pd.notna(close) and pd.notna(d.shares_m) else np.nan
    day = pd.Timestamp(d.listing_date)
    prev = day - pd.offsets.BDay(1)
    m1 = ts_ny(prev.date(), "16:00")
    m2 = ts_ny(day.date(), d.first_trade_et if isinstance(d.first_trade_et, str) else "09:30")
    m2_flag = "" if isinstance(d.first_trade_et, str) else "first-trade time unknown, 09:30 used"
    for mname, t in (("M1", m1), ("M2", m2)):
        q = np.array([(lambda s: s.price.iloc[-1] if len(s) else np.nan)(p[(p.label == l) & (p.t_utc < t)].sort_values("t_utc"))
                      for l in b.label])
        rec = dict(company=d.company, moment=mname, t_utc=str(t)[:16], seen_before=d.company in SEEN,
                   volume=vol, ladder=ladder, n_brackets=len(br), offer=d.offer, close=close, close_src=close_src,
                   actual_bn=actual / 1e9, realized=f"[{br[k_real][0]/1e9:g}, {br[k_real][1]/1e9:g})",
                   m2_flag=m2_flag if mname == "M2" else "")
        if np.isnan(q).all():
            rec.update(status="no price yet"); rows.append(rec); continue
        n_miss = int(np.isnan(q).sum()); q = np.nan_to_num(q)
        if ladder:
            viol = float(np.max(np.maximum(np.diff(q), 0))) if len(q) > 1 else 0.0
            f = np.r_[1 - q[0], q[:-1] - q[1:], q[-1]]
            f = np.clip(f, 0, None); raw = np.nan; clean = viol <= 0.05 and q[0] <= 1
        else:
            raw = q.sum(); f = q.copy(); clean = 0.9 <= raw <= 1.1; viol = np.nan
        f = f / f.sum(); K = len(f)
        cdf = np.cumsum(f); obs = (np.arange(K) >= k_real).astype(float)
        rps = np.mean((cdf - obs)[:-1] ** 2)
        rps_flat = np.mean((np.cumsum(np.full(K, 1 / K)) - obs)[:-1] ** 2)
        j = int(np.searchsorted(cdf, 0.5)); lo, hi = br[j]
        if np.isfinite(lo) and np.isfinite(hi):
            med = lo + (0.5 - (cdf[j] - f[j])) / f[j] * (hi - lo)
        else:
            med = np.nan
        rec.update(status="ok", raw_sum=raw, ladder_viol=viol, labels_unpriced=n_miss, clean=clean,
                   p_realized=f[k_real], p_flat=1 / K, rps=rps, rps_flat=rps_flat, rps_skill=1 - rps / rps_flat,
                   median_bn=med / 1e9, open_tail=not np.isfinite(med),
                   err_mkt=med / actual - 1 if np.isfinite(med) and np.isfinite(actual) else np.nan,
                   err_offer=d.offer / close - 1 if pd.notna(close) else np.nan,
                   err_offer19=1.19 * d.offer / close - 1 if pd.notna(close) else np.nan,
                   ret1=close / d.offer - 1 if pd.notna(close) else np.nan)
        rows.append(rec)

R = pd.DataFrame(rows)
R.to_csv("scores_realtime.csv", index=False)

out = []
def w(*a): out.append(" ".join(str(x) for x in a))

def h1(df, bench, label):
    z = df.dropna(subset=["err_mkt", bench])
    dd = (z.err_mkt.abs() - z[bench].abs()).values
    n = len(dd)
    if n == 0:
        w(f"  {label}: n=0"); return
    rng = np.random.default_rng(1)
    bs = [rng.choice(dd, n).mean() for _ in range(10000)]
    wins = int((dd < 0).sum())
    pv = stats.binomtest(wins, n - int((dd == 0).sum()), 0.5, alternative="greater").pvalue
    w(f"  {label}: n={n}  MAE market={z.err_mkt.abs().mean():.3f}  MAE bench={z[bench].abs().mean():.3f}  "
      f"mean diff={dd.mean():+.3f} [95% CI {np.percentile(bs,2.5):+.3f}, {np.percentile(bs,97.5):+.3f}]  "
      f"median diff={np.median(dd):+.3f}  market closer in {wins}/{n}  sign test p={pv:.3f}")

for mname in ("M1", "M2"):
    for setname, cond in (("clean", lambda r: r.clean == True), ("all", lambda r: r.status == "ok")):
        for sub, sc in (("full sample", lambda r: True), ("not seen before", lambda r: ~r.seen_before),
                        ("seen before", lambda r: r.seen_before)):
            df = R[(R.moment == mname) & cond(R) & sc(R)]
            w(f"\n== {mname} | {setname} forecasts | {sub}: {len(df)} IPOs "
              f"(open-tail median {int(df.open_tail.sum())}, no close {int(df.close.isna().sum())})")
            h1(df, "err_offer", "H1 vs offer")
            h1(df, "err_offer19", "H1 vs offer x1.19")
            w(f"  P(realized) above flat in {int((df.p_realized > df.p_flat).sum())}/{len(df)};"
              f" mean P(realized)={df.p_realized.mean():.3f} vs flat {df.p_flat.mean():.3f};"
              f" mean RPS skill={df.rps_skill.mean():+.3f}, RPS better than flat in {int((df.rps_skill>0).sum())}/{len(df)}")
            if len(df) > 4:
                lv = np.log(df.volume)
                r1 = stats.spearmanr(lv, df.rps_skill); r2 = stats.spearmanr(lv, df.p_realized)
                w(f"  H2 Spearman(log volume, RPS skill)={r1.statistic:+.3f} one-sided p={r1.pvalue/2 if r1.statistic>0 else 1-r1.pvalue/2:.3f};"
                  f" (log volume, P(realized))={r2.statistic:+.3f} one-sided p={r2.pvalue/2 if r2.statistic>0 else 1-r2.pvalue/2:.3f}")
                z = df.dropna(subset=["err_mkt", "err_offer"])
                if len(z) > 4:
                    y = (z.err_mkt.abs() - z.err_offer.abs()).values; x = z.ret1.abs().values
                    Xm = np.c_[np.ones_like(x), x]; beta = np.linalg.lstsq(Xm, y, rcond=None)[0]
                    e = y - Xm @ beta; XtXi = np.linalg.inv(Xm.T @ Xm)
                    V = XtXi @ (Xm.T * e**2) @ Xm @ XtXi * len(y) / (len(y) - 2)
                    se = np.sqrt(np.diag(V))
                    w(f"  H3 diff = {beta[0]:+.3f} {beta[1]:+.3f}*|ret1|  (HC1 se {se[1]:.3f}, t={beta[1]/se[1]:+.2f}, n={len(y)})")

w("\nMissing / flagged:")
for r in R[(R.status != "ok")].itertuples():
    w(f"  {r.company} {r.moment}: {r.status}")
for r in R[(R.moment == "M2") & (R.m2_flag != "")].itertuples():
    w(f"  {r.company} M2: {r.m2_flag}")
for r in R[(R.moment == "M1") & (R.close_src != "official")].drop_duplicates("company").itertuples():
    w(f"  {r.company}: close = {r.close_src}")
open("tests_realtime.txt", "w").write("\n".join(out)); print("\n".join(out))
