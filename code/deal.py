"""Share counts and first-day closes from public sources (no Bloomberg).
Shares: all classes outstanding immediately after the offering, excluding the underwriters' option,
as stated in each final prospectus (Form 424B4) on SEC EDGAR.
  Anthropic: 7,583,103,996 Class A + 5,636,538,278 Class N (after the offering and the concurrent private placement)
  SpaceX:    7,380,196,910 Class A + 5,695,668,265 Class B
  Cerebras:  30,000,000 Class A + 185,110,345 Class B (no Class N)
Closes: Nasdaq official closing prices on the first trading day."""
SHARES = {"anthropic": (7_583_103_996 + 5_636_538_278) / 1e9,     # bn shares
          "spacex": (7_380_196_910 + 5_695_668_265) / 1e9,
          "cerebras": (30_000_000 + 185_110_345) / 1e9}
# same, if the underwriters' option is counted as exercised (sensitivity only)
SHARES_OPT = {"anthropic": SHARES["anthropic"] + 0.147, "spacex": SHARES["spacex"] + 0.083333333,
              "cerebras": SHARES["cerebras"] + 0.0045}
CLOSE = {"anthropic": 97.17, "spacex": 160.95, "cerebras": 311.07}
REAL = {k: SHARES[k] * CLOSE[k] / 1000 for k in SHARES}           # $T

# Daily closes used in Table B6 (listing day, trading days 1, 5, 20 and 60 after it, and 25 November 2026; Anthropic to 18 December 2026).
# Nasdaq Composite (CCMP), CBRS and SPCX: Yahoo Finance history pages; ANT: Nasdaq official closing prices
# (https://www.nasdaq.com/market-activity/stocks/ant/historical-nocp, read 29 November 2026).
# Nasdaq's quote page uses the same ANT share count: market cap $1,214,620,732,319 / $91.88 (27 Nov) = 13,219,642,276.
PUBLIC_CLOSE_CSV = """date,CCMP,CBRS,SPCX,ANT
2026-05-14,26635.22,311.07,,
2026-05-15,26225.14,279.72,,
2026-05-21,26293.10,281.86,,
2026-06-12,25888.84,214.00,160.95,
2026-06-15,26683.94,,192.50,
2026-06-22,26166.60,,154.60,
2026-07-14,26107.01,,136.08,
2026-08-11,26445.45,234.76,,
2026-09-09,26253.34,,147.55,
2026-11-19,23879.20,,,97.17
2026-11-20,22617.73,,,88.91
2026-11-25,23585.80,89.68,127.44,82.79
2026-11-27,24129.50,,,91.88
2026-12-18,24888.18,,,155.07
"""
