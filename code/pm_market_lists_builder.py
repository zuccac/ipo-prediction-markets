"""Builds the Polymarket market lists used by the price collectors and the analysis:
  data/polymarket_raw/valuation_markets.csv       (one row per valuation market, with tokens and resolution rules)
  data/polymarket_raw/valuation_markets_list.csv  (same without the rules)
  data/polymarket_raw/valuation_event_rules.csv   (one row per event: title and rules)
  data/polymarket_raw/timing_markets_list.csv     (IPO-timing markets)
Usage: python pm_market_lists_builder.py [--offline]
Source: the Gamma API event records. If data/polymarket_raw/ipo_events_raw.json(.gz) exists, events are taken from it
(the snapshot used for the paper); events missing there are fetched from https://gamma-api.polymarket.com/events?slug=...
"""
import os, sys, json, gzip, csv
import paths
from pmget import get

VALUATION_EVENTS = {
    "anthropic": ["anthropic-closes-below-ipo-price-by", "anthropic-closing-share-price-on-ipo-day", "anthropic-ipo-closing-market-cap",
                  "anthropic-ipo-closing-market-cap-119", "anthropic-ipo-closing-market-cap-979", "anthropic-ipo-closing-market-cap-above",
                  "anthropic-ipo-closing-market-cap-higher-strikes", "anthropic-ipo-closing-price-above-ipo-price-on-first-day",
                  "anthropic-ipo-first-day-pop-above", "anthropic-ipo-open-price-above-ipo-price", "anthropic-opening-share-price-on-ipo-day",
                  "how-many-anthropic-shares-will-trade-on-ipo-day", "how-many-shares-will-anthropic-sell-in-its-ipo",
                  "how-much-will-anthropic-raise-in-its-ipo", "how-much-will-anthropics-stock-move-on-ipo-day",
                  "what-will-anthropics-ipo-price-per-share-be", "what-will-anthropics-ipo-valuation-be"],
    "cerebras": ["cerebras-ipo-closing-market-cap", "cerebras-ipo-closing-market-cap-539"],
    "spacex": ["how-much-will-spacex-raise-in-its-ipo", "spacex-ipo-closing-market-cap", "spacex-ipo-closing-market-cap-above",
               "spacex-ipo-closing-market-cap-higher-strikes", "spacex-ipo-closing-market-cap-lowest-strikes",
               "spacex-ipo-closing-share-price-20260607171825124", "spacex-ipo-closing-share-price-updown-on-first-day-20260607181533420",
               "spacex-ipo-open-price-above-ipo-price-20260608141838202", "spacex-ipo-opening-share-price-20260609222037808",
               "what-will-spacexs-ipo-valuation-be"]}
TIMING_EVENTS = {"anthropic": ["anthropic-ipo-before-2027", "anthropic-ipo-by", "will-anthropic-or-openai-ipo-first"],
                 "spacex": ["spacex-ipo-by"]}


def load_snapshot():
    for f in ("ipo_events_raw.json", "ipo_events_raw.json.gz"):
        p = os.path.join(paths.RAW, f)
        if os.path.exists(p):
            op = gzip.open if p.endswith(".gz") else open
            with op(p, "rt", encoding="utf-8") as fh:
                return json.load(fh)
    return {}


SNAP = load_snapshot()


OFFLINE = "--offline" in sys.argv   # use the snapshot only; skip events missing from it


def event(slug):
    if slug in SNAP:
        return SNAP[slug]
    if OFFLINE:
        print("not in snapshot, skipped:", slug)
        return {"markets": []}
    r = get(f"https://gamma-api.polymarket.com/events?slug={slug}&closed=true") or get(f"https://gamma-api.polymarket.com/events?slug={slug}")
    if r:
        return r[0]
    # a single market listed under a multi-company event (e.g. anthropic-ipo-before-2027 sits in ipos-before-2027)
    m = get(f"https://gamma-api.polymarket.com/markets?slug={slug}&closed=true") or get(f"https://gamma-api.polymarket.com/markets?slug={slug}")
    if not m:
        raise RuntimeError("event or market not found: " + slug)
    return {"title": m[0].get("question", ""), "markets": m}


def rows_for(company, slug):
    e = event(slug)
    for m in e["markets"]:
        toks = json.loads(m.get("clobTokenIds") or "[]")
        outs = json.loads(m.get("outcomes") or "[]")
        prices = json.loads(m.get("outcomePrices") or "[]")
        yes = toks[0] if toks else ""
        no = toks[1] if len(toks) > 1 else ""
        resolved = ""
        if m.get("closed") and prices:
            resolved = 1 if str(prices[0]) == "1" else 0
        yield dict(company=company, event=slug, event_title=e.get("title", ""), question=m.get("question", ""),
                   label=m.get("groupItemTitle") or "", condition_id=m.get("conditionId", ""),
                   yes_token=yes, no_token=no, volume=round(float(m.get("volumeNum") or m.get("volume") or 0), 2),
                   start=m.get("startDate", ""), end=m.get("endDate", ""), closed=bool(m.get("closed")),
                   resolved_yes=resolved, rules=(m.get("description") or "").replace("\n", " "))


def write(fn, rows, cols):
    with open(os.path.join(paths.RAW, fn), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    os.makedirs(paths.RAW, exist_ok=True)
    val = [r for co, ev in VALUATION_EVENTS.items() for s in ev for r in rows_for(co, s)]
    val.sort(key=lambda r: r["event"])   # stable: markets keep their order within an event
    cols = ["company", "event", "event_title", "question", "label", "condition_id", "yes_token", "no_token", "volume", "start", "end", "closed", "resolved_yes", "rules"]
    write("valuation_markets.csv", val, cols)
    write("valuation_markets_list.csv", val, cols[:-1])
    ev_rules = {}
    for r in val:
        ev_rules.setdefault(r["event"], dict(company=r["company"], event=r["event"], event_title=r["event_title"], rules=r["rules"]))
    write("valuation_event_rules.csv", list(ev_rules.values()), ["company", "event", "event_title", "rules"])
    tim = [r for co, ev in TIMING_EVENTS.items() for s in ev for r in rows_for(co, s)]
    for r in tim:
        r["volume"] = int(round(r["volume"]))
    write("timing_markets_list.csv", tim, ["company", "event", "question", "label", "condition_id", "volume", "start", "end", "resolved_yes"])
    print("valuation markets", len(val), "timing markets", len(tim), "->", paths.RAW)
