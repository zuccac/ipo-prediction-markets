# Do prediction markets improve forecasts of an IPO's first-day value? Replication code

Code for Claudio Zucca, "Do Prediction Markets Improve Forecasts of an IPO's First-Day Value? Evidence from 57 US Listings", working paper (December 2026). Table, section and appendix numbers refer to that paper and its online appendix. The code for the earlier version on SSRN, "Can Prediction Markets Forecast IPO Underpricing? Evidence from the SpaceX and Anthropic IPOs", is on the branch `ssrn-version`.

The repository contains code only. All data used in the paper are public. The prediction-market and perpetual-futures data come from public APIs and can be collected again with the scripts in `code/` and `cross_section/`. Share counts from the final prospectuses on SEC EDGAR and the few stock closes used in Table B6 (from Yahoo Finance and, for Anthropic, Nasdaq's official closing prices) are typed into `deal.py`. The data used in the paper are available from the author on request.

## Requirements

Python 3.10 or later with pandas, numpy, scipy, statsmodels and matplotlib (`pip install -r requirements.txt`). The collectors use only the standard library. Tested with Python 3.13 and pandas 3.0.

## Layout

The scripts for SpaceX, Anthropic and Cerebras sit in `code/` and import each other, so run them from that folder. They read and write under one data folder, set with the environment variable `IPO_PAPER_ROOT` (see `paths.py`). Results go to `<root>/results` unless `IPO_PAPER_OUT` is set.

Expected layout under the root:

| Path | Content | Made by |
|---|---|---|
| `data/polymarket_raw/` | market lists and rules, Gamma event snapshot, hourly prices of the valuation and timing markets, Cerebras prices | `pm_market_lists_builder.py`, `pm_valuation_history_collector.py`, `pm_timing_history_collector.py`, `pm_cerebras_collector.py` |
| `data_pack/` | main bracket sets and timing probabilities, hourly | `build_data_pack.py` |
| `data/anthropic_ladder_long.csv`, `data/spacex_ladder_long.csv` | full hourly ladders | `ladder_collector.py` |
| `data/kalshi_anthropic_long.csv` | Kalshi hourly candles | `kalshi_collector.py` |
| `trades_compact/`, `trades_cerebras.csv` | Polymarket taker fills | `pm_trades_collector.py`, then `pm_trades_compact.py` |
| `perps/` | Hyperliquid pre-IPO perpetual candles and funding | `hl_preipo_perps_collector.py` |

## Collecting the data

All collectors use public endpoints and need no account or key.

1. `python pm_market_lists_builder.py`
2. `python pm_valuation_history_collector.py`, `python pm_timing_history_collector.py`, `python pm_cerebras_collector.py`
3. `python ladder_collector.py anthropic` and `python ladder_collector.py spacex`
4. `python pm_trades_collector.py`, then `python pm_trades_compact.py`
5. `python hl_preipo_perps_collector.py`
6. `python kalshi_collector.py`

A new pull will not match the paper exactly. Polymarket can revise or remove markets, and Hyperliquid keeps only the latest 5,000 candles per interval, so hourly perp candles no longer reach back to the listings. The paper uses pulls of 26 November 2026 (Polymarket, Kalshi) and 28 November 2026 (Hyperliquid).

Polymarket's hourly prices are the points of its CLOB price-history endpoint. The documentation does not define them; checked against the trade records, they behave like the price Polymarket displays, the bid-ask midpoint, or the last trade when the spread is wider than $0.10.

## Running the analysis

```
cd code
python run_all.py
python run_all.py --skip-ladders    # without the steps that need the full ladder files
```

`run_all.py` writes a log for each step to the results folder. The cross-section scripts read and write in the folder they are run from; run them in the order of the second table below, from a folder that holds their inputs.

## From the paper to the code

SpaceX, Anthropic and Cerebras (`code/`, Section 6 and Online Appendices A to E):

| Paper | Script |
|---|---|
| Tables 3, 4 and B2, Figures 1 and 2 series | `headline.py` (main bracket sets: `a1_forecast_vs_offer.py`) |
| Table B1 | benchmarks: `benchmark_tables.py`; Polymarket rows: `headline.py`; perpetual rows: `perps_vs_pm.py` |
| Table B3 | `calibration.py` |
| Table B4, Appendix B.3 | `perps_vs_pm.py` (Polymarket column also in `headline.py`) |
| Table B6 | `benchmark_tables.py` |
| Appendix B.4 (Cerebras) | `cerebras_analysis.py`, `text_numbers.py` |
| Table C1, Appendix C.3 | `event_study.py`, focused tests in `event_study_primary.py` |
| Bloomberg event of 9 November at 14:20 UTC (Appendix C.2) | `check_bloomberg_1420.py` |
| Anthropic pricing dated at 21:26 instead of 21:53 UTC (Appendix A.4) | `check_pricing_2126.py` |
| Figures 1, 2, B1 and C1 | `figures.py` |
| Appendix D, Table D1 | `trades_load.py`, `trades_concentration.py`, `trades_flows.py`, `skill_alt.py` |
| Appendix E.1-E.2 (Kalshi) | `kalshi_vs_polymarket.py` (quote midpoints) and `kalshi_vs_polymarket.py --trades`; both use the series built in `event_study_ladders.py` |
| Appendix E.3 | `cerebras_spillover_pm.py` |
| Other numbers in the text | `text_numbers.py` |

`series.py`, `deal.py`, `trades_load.py`, `paths.py` and `pmget.py` are modules, not steps.

Typed into the scripts rather than read from files: deal terms, share counts (final prospectuses) and the Table B6 closes, the last two in `deal.py`, event times and the Ritter (2026) cell means in `benchmark_tables.py`. Event times follow Online Appendix A.4: EDGAR acceptance times for filings, and for news the time on the publisher's website (Reuters range report 01:22 UTC on 10 November; Anthropic's pricing as reported by CNBC at 21:53 UTC; Bloomberg, 9 November, 20:30 UTC, the updated version, with 14:20 UTC for the first version as a check), except the Reuters SpaceX report of 15 May, which is dated by the first trade of the price move (18:38 UTC; Reuters gives 18:45).

The 57-IPO cross-section (`cross_section/`, Section 5):

| Paper | Script |
|---|---|
| Event list and hourly prices | `fetch_events.py`, `build_ipo_list.py`, `pull_prices.py` (slugs in `listed_events.json`) |
| Bracket check | `check_brackets.py` |
| Table 1 | `score.py` |
| Share counts before the cut-off | `edgar_shares.py` (set `SEC_USER_AGENT` to "name e-mail" first, as the SEC requires); the counts it finds were checked by hand |
| Table 2 | `benchmark.py`; first three rows `benchmark_filed_counts.py`; leave-one-out comparison `benchmark_leave_one_out.py` |
| Intervals in Tables 1 and 2 | `paired_intervals.py` (reads `benchmark.py` output) |
| Section 5.3 | `implied_returns.py` |
| Section 5.4 | `volume_before_pricing.py`, `volume_tests.py`, `volume_robustness.py`, `quote_age.py` |
| Volume check over all contract sets, alternative thresholds, timing of trading (Sections 4.3 and 5.4) | `volume_checks.py` |
| Contract choice at the cut-off (Section 5.2) | `event_choice.py`; `score_realtime.py` and `benchmark_realtime.py` read `ipo_list_realtime.csv`, the IPO list with each company's contract set chosen by volume before the cut-off |

Hand-collected inputs (offer prices, ranges, closes, first-trade times and share counts: `deals.csv`, `ranges.csv`, `shares.csv`, `shares_at_cutoff.csv`) are available from the author. The registered out-of-sample test is AsPredicted #329186.

## Known gaps

- The Cerebras trade narrative in Appendix B.4 (wallet counts, the $7,000 fill) comes from `trades_cerebras.csv` and has no dedicated script.

## Licence

Code under the MIT licence (`LICENSE`). Please cite the paper if you use it.
