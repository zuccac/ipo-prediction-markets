"""
Shrink the Polymarket trade files into small compressed parts.

Run in the project root (where trades_anthropic.csv and trades_spacex.csv are):
    python pm_trades_compact.py

Reads   trades_anthropic.csv, trades_spacex.csv, trades_cerebras.csv (whichever exist)
Writes  trades_compact\\trades_<company>_partNN.csv.gz   (about 1.6 MB each)
        trades_compact\\markets_<company>.csv             (lookup: market id -> event, label, condition id)

Keeps only what the analysis needs: market id, unix time, wallet, pseudonym, side, outcome,
size, price and a short transaction hash. Standard library only; no download.
"""
import csv, gzip, os, sys

import paths
HERE = paths.ROOT   # reads trades_<company>.csv from the project root, writes trades_compact/
OUT = os.path.join(HERE, "trades_compact")
ROWS_PER_PART = 50000          # about 1.6 MB per gzipped part
csv.field_size_limit(10**7)

KEEP = ["m", "ts", "wallet", "pseudonym", "side", "outcome", "size", "price", "tx"]


def compact(company):
    src = os.path.join(HERE, f"trades_{company}.csv")
    if not os.path.exists(src):
        return
    os.makedirs(OUT, exist_ok=True)
    markets, part, n_part, n_all, w, fh = {}, 0, 0, 0, None, None

    def new_part():
        nonlocal part, w, fh
        if fh:
            fh.close()
        part += 1
        fh = gzip.open(os.path.join(OUT, f"trades_{company}_part{part:02d}.csv.gz"), "wt",
                       newline="", encoding="utf-8", compresslevel=9)
        w = csv.writer(fh)
        w.writerow(KEEP)

    with open(src, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key = (r.get("q_event", ""), r.get("q_label", ""), r.get("q_condition_id", ""))
            if key not in markets:
                markets[key] = len(markets) + 1
            if w is None or n_part >= ROWS_PER_PART:
                new_part()
                n_part = 0
            try:
                size = f"{float(r.get('size') or 0):.4f}".rstrip("0").rstrip(".")
            except ValueError:
                size = r.get("size", "")
            w.writerow([markets[key], r.get("timestamp", ""), r.get("proxy_wallet", ""),
                        r.get("pseudonym", ""), r.get("side", ""), r.get("outcome", ""),
                        size, r.get("price", ""), (r.get("transaction_hash") or "")[:18]])
            n_part += 1
            n_all += 1
    if fh:
        fh.close()
    with open(os.path.join(OUT, f"markets_{company}.csv"), "w", newline="", encoding="utf-8") as f:
        mw = csv.writer(f)
        mw.writerow(["m", "event", "label", "condition_id"])
        for (ev, lab, cid), i in markets.items():
            mw.writerow([i, ev, lab, cid])
    sizes = [os.path.getsize(os.path.join(OUT, x)) for x in os.listdir(OUT) if x.startswith(f"trades_{company}_part")]
    print(f"{company}: {n_all} trades, {len(markets)} markets -> {part} parts, largest {max(sizes)/1e6:.1f} MB")


if __name__ == "__main__":
    for c in (sys.argv[1:] or ["anthropic", "spacex", "cerebras"]):
        compact(c)
    print("Done. Files are in", OUT)
