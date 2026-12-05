"""Folder layout used by every script in this package.

Set the environment variable IPO_PAPER_ROOT to the data folder, or edit ROOT below.
Expected layout under ROOT:
  data/polymarket_raw/   Polymarket market lists, rules and hourly prices (valuation_prices_hourly_raw.csv.gz, ...)
  data/                  Kalshi and ladder files
  data_pack/             compact Polymarket and Kalshi series (pm_hourly_*.csv, pm_daily_*.csv, ...)
  trades_compact/        Polymarket trades (trades_<company>_partNN.csv.gz, markets_<company>.csv)
  trades_cerebras.csv    Cerebras trades
  perps/                 Hyperliquid pre-IPO perpetual candles and funding
Results go to ROOT/results unless IPO_PAPER_OUT is set.
"""
import os

ROOT = os.environ.get("IPO_PAPER_ROOT", r"C:\research\polymarket")
HERE = os.path.dirname(os.path.abspath(__file__))


def _p(*a):
    return os.path.join(ROOT, *a)


RAW = _p("data", "polymarket_raw")
DATA = _p("data")
DATAPACK = _p("data_pack")
TRADES = _p("trades_compact")
TRADES_CEREBRAS = _p("trades_cerebras.csv")
PERPS = _p("perps")
OUT = os.environ.get("IPO_PAPER_OUT", _p("results"))
os.makedirs(OUT, exist_ok=True)


def raw(f):
    """Polymarket raw file; falls back to the .gz copy if the plain file is absent (pandas reads both)."""
    p = os.path.join(RAW, f)
    return p if os.path.exists(p) or not os.path.exists(p + ".gz") else p + ".gz"


def data(f):
    p = os.path.join(DATA, f)
    # Kalshi: the 26 November pull is kept zipped; use it when it is newer than the plain CSV.
    if f == "kalshi_anthropic_long.csv":
        z = os.path.join(DATA, "kalshi_anthropic_long_26nov.zip")
        if os.path.exists(z) and (not os.path.exists(p) or os.path.getmtime(z) > os.path.getmtime(p)):
            return z
    return p


def pack(f):
    return os.path.join(DATAPACK, f)


def perps(f):
    return os.path.join(PERPS, f)


def out(f):
    return os.path.join(OUT, f)
