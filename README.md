# ipo-prediction-markets

Code for C. Zucca, "Do Prediction Markets Improve Forecasts of an IPO's First-Day Value? Evidence from 57 US Listings" (working paper, December 2026). Table and section numbers below refer to that paper and its online appendix. The code for the earlier SSRN version ("Can Prediction Markets Forecast IPO Underpricing? Evidence from the SpaceX and Anthropic IPOs") is on the branch `ssrn-version`.

There is no data in the repository. Everything comes from public sources: Polymarket, Kalshi and Hyperliquid through their public APIs (no account or key needed), share counts and deal terms from SEC EDGAR, closes from Yahoo Finance and Nasdaq. The files used for the paper are available from me on request.

Python 3.10 or later with pandas, numpy, scipy, statsmodels and matplotlib (`pip install -r requirements.txt`). I ran everything with Python 3.13 and pandas 3.0.

## code/ (SpaceX, Anthropic and Cerebras: Section 6 and Appendices A to E)

Run the scripts from inside `code/`. They look for the data in the folder set by `IPO_PAPER_ROOT` (see `paths.py` for the expected subfolders) and write to `<root>/results`, or to `IPO_PAPER_OUT` if set.

To collect the data:

    python pm_market_lists_builder.py
    python pm_valuation_history_collector.py
    python pm_timing_history_collector.py
    python pm_cerebras_collector.py
    python ladder_collector.py anthropic
    python ladder_collector.py spacex
    python pm_trades_collector.py
    python pm_trades_compact.py
    python hl_preipo_perps_collector.py
    python kalshi_collector.py

A new pull will not reproduce the paper exactly: Polymarket revises and removes markets, and Hyperliquid only keeps the last 5,000 candles, so the hourly perp series no longer go back to the listings. The paper uses pulls of 26 November 2026 (Polymarket, Kalshi) and 28 November 2026 (Hyperliquid). Then `build_data_pack.py` builds the hourly series of the main bracket sets, and `python run_all.py` runs the analysis (`--skip-ladders` if you don't have the full ladder files).

Which script gives what:

| Paper | Script |
|---|---|
| Tables 3, 4, B2; series for Figures 1–2 | `headline.py` (main bracket sets: `a1_forecast_vs_offer.py`) |
| Table B1 | `benchmark_tables.py`, `headline.py`, `perps_vs_pm.py` |
| Table B3 | `calibration.py` |
| Table B4, Appendix B.3 | `perps_vs_pm.py` |
| Table B6 | `benchmark_tables.py` |
| Appendix B.4 (Cerebras) | `cerebras_analysis.py`, `text_numbers.py` |
| Table C1, Appendix C.3 | `event_study.py`, `event_study_primary.py` |
| Bloomberg story at 14:20 UTC (C.2) | `check_bloomberg_1420.py` |
| Anthropic pricing: CNBC time (21:53 UTC) as a check on the Bloomberg time (21:09 UTC) (A.4) | `check_pricing_2153.py` |
| Figures | `figures.py` |
| Appendix D, Table D1 | `trades_concentration.py`, `trades_flows.py`, `skill_alt.py` |
| Appendix E | `kalshi_vs_polymarket.py` (add `--trades` for last-trade prices), `cerebras_spillover_pm.py` |
| Other numbers in the text | `text_numbers.py` |

Deal terms, share counts and a few closes are typed into `deal.py`; event times and Ritter's (2026) cell means into `benchmark_tables.py`. Event times are EDGAR acceptance times for filings and the publisher's time stamp for news (see Appendix A.4). The one exception is the Reuters SpaceX story of 15 May, dated by the first trade of the price move (18:38 UTC; Reuters shows 18:45).

Polymarket's hourly prices are the points of its CLOB price-history endpoint. The docs don't say exactly what they are; compared with the trade records they behave like the displayed price (bid-ask midpoint, or last trade if the spread is over 10 cents).

The Cerebras trade details in Appendix B.4 were read directly from `trades_cerebras.csv`; there is no script for them.

## cross_section/ (the 57 IPOs: Section 5)

These scripts read and write in the folder they are run from.

| Paper | Script |
|---|---|
| Events and hourly prices | `fetch_events.py`, `build_ipo_list.py`, `pull_prices.py` |
| Check of the resolved brackets | `check_brackets.py` |
| Table 1 | `score.py` |
| Share counts before the cut-off | `edgar_shares.py` (set `SEC_USER_AGENT` first); results checked by hand |
| Table 2 | `benchmark.py`, `benchmark_filed_counts.py`, `benchmark_leave_one_out.py` |
| Intervals in Tables 1–2 | `paired_intervals.py` |
| Section 5.3 | `implied_returns.py` |
| Section 5.4 | `volume_before_pricing.py`, `volume_tests.py`, `volume_robustness.py`, `quote_age.py`, `volume_checks.py` |
| Combined forecasts (Appendix G.3) | `combined_forecast.py` |
| Historical-premium benchmark, midpoint-based implied returns, Figure 1, sample attrition (5.1, 5.3, 5.4, Appendix G.5) | `historical_premium.py` |
| Contract set chosen at the cut-off (5.2) | `event_choice.py`, `score_realtime.py`, `benchmark_realtime.py` |

The hand-collected inputs (`deals.csv`, `ranges.csv`, `shares.csv`, `shares_at_cutoff.csv`) are available on request.

## preregistered/

The out-of-sample test is registered as AsPredicted #329186 (<https://aspredicted.org/8zt6cy.pdf>, 3 December 2026). The registration says the scoring code was frozen and its checksums would be published. The six scripts in `preregistered/` are those files exactly as they were on that date, under their working names, with their SHA-256 checksums in `SHA256SUMS` (check with `sha256sum -c SHA256SUMS`). Their counterparts in `cross_section/` are `score.py`, `check_brackets.py`, `volume_before_pricing.py`, `volume_tests.py`, `benchmark.py` and `implied_returns.py`. Five of them differ from the frozen files only in file names and comments. `benchmark.py` was changed after registration: on the day before listing it now uses the share count from the last filing before the cut-off instead of the final count (Section 5.2). The benchmark is not part of the registered tests.

MIT licence. If you use the code, please cite the paper.
