# Can prediction markets forecast IPO underpricing? Replication code

Code for Claudio Zucca, "Can Prediction Markets Forecast IPO Underpricing? Evidence from the SpaceX and Anthropic IPOs", working paper (November 2026). The table and section numbers below refer to the version posted on SSRN.

The repository contains code only. No data are included. All data used in the paper are public. The prediction-market and perpetual-futures data come from public APIs and can be collected again with the scripts in `code/` (see below). Share counts from the final prospectuses on SEC EDGAR and the few stock closes used in Table 6 (from Yahoo Finance and, for Anthropic, Nasdaq's official closing prices) are typed into `deal.py`. The data used in the paper are available from the author on request.

## Requirements

Python 3.10 or later with pandas, numpy, statsmodels and matplotlib (`pip install -r requirements.txt`). The collectors use only the standard library. Tested with Python 3.13 and pandas 3.0.

## Layout

All scripts sit in `code/` and import each other, so run them from that folder. They read and write under one data folder, set with the environment variable `IPO_PAPER_ROOT` (see `paths.py`). Results go to `<root>/results` unless `IPO_PAPER_OUT` is set.

Expected layout under the root:

| Path | Content | Made by |
|---|---|---|
| `data/polymarket_raw/` | market lists and rules, Gamma event snapshot, hourly prices of the valuation and timing markets, Cerebras prices | `pm_market_lists_builder.py`, `pm_valuation_history_collector.py`, `pm_timing_history_collector.py`, `pm_cerebras_collector.py` |
| `data_pack/` | main bracket sets and timing probabilities, hourly and daily | see "Known gaps" |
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
python run_all.py --skip-v2    # without the steps that need the full ladder files
```

A full run takes under a minute and writes a log for each step to the results folder.

## From the paper to the code

| Paper | Script |
|---|---|
| Table 1, Table 1c, Table 1d, Figure 1 and 2 series | `headline.py` (main bracket sets: `a1_forecast_vs_offer.py`) |
| Table 1b | benchmarks: `tables_1b_1c_1d_4.py`; Polymarket rows: `headline.py`; perpetual rows: `perps_vs_pm.py` |
| Table 1e | `calibration.py` |
| Table 2, Appendix B | `event_study_v3.py` |
| Focused tests (Sections 4.2, 5.2) | `event_study_primary.py` |
| Figures 1-4 | `figures_v3.py` |
| Section 5.3 (Cerebras) | `cerebras_analysis.py`, `text_numbers.py` |
| Section 5.4, concentration | `trades_concentration.py` |
| Table 3, flow regressions | `trades_flows.py`, `skill_alt.py` |
| Table 4, Section 5.5 | `perps_vs_pm.py` (Polymarket column also in `headline.py`) |
| Table 5 | no script: a summary of results reported elsewhere |
| Table 6 | `tables_1b_1c_1d_4.py` |
| Appendix A.1-A.2 | `kalshi_vs_polymarket.py` (quote midpoints) and `kalshi_vs_polymarket.py --trades`; both use the series built in `event_study_v2.py` |
| Appendix A.3 | `cerebras_spillover_pm.py` |
| Other numbers in the text | `text_numbers.py` |

`series.py`, `deal.py`, `trades_load.py`, `paths.py` and `pmget.py` are modules, not steps.

Typed into the scripts rather than read from files: deal terms, share counts (final prospectuses) and the Table 6 closes, the last two in `deal.py`, event times (EDGAR acceptance times for filings, first report found for news) and the Ritter (2026) cell means in `tables_1b_1c_1d_4.py`.

## Known gaps

- `data_pack/` was built from the full ladders by a script that was not kept. `a1_forecast_vs_offer.py`, `tables_1b_1c_1d_4.py` and `headline.py` read it directly.
- The Cerebras trade narrative in Section 5.3 (wallet counts, the $7,000 fill) comes from `trades_cerebras.csv` and has no dedicated script.

## Licence

Code under the MIT licence (`LICENSE`). Please cite the paper if you use it.
