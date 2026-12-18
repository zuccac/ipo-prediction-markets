"""
edgar_shares.py: share counts from the last registration filing before the day-before cut-off.

For each IPO in edgar_input.csv this script
  1. finds the company's CIK (from the CSV, else SEC's ticker list),
  2. lists its filings from data.sec.gov,
  3. picks the last S-1/F-1/S-11, amendment or post-effective amendment (POS AM) accepted before the cut-off (4 p.m. New York, day before listing)
     and the final prospectus (424B4, else 424B1/424B3) around the listing date,
  4. downloads both documents into edgar_docs/ and pulls out every "outstanding after this offering" figure,
     the offered shares and the price range, with a short text snippet around each figure.

It does NOT decide the as-converted total: several classes, concurrent placements and option shares make that a
judgement call. The script converts EDGAR acceptance times from UTC to New York time, skips amendments without a
prospectus, and writes the "The Offering" section of each document to edgar_text/ for checking by hand.

Run (Python 3.9+, standard library only):
    python edgar_shares.py
Edit USER_AGENT below first: the SEC requires a name and an e-mail address and blocks requests without one.
Runtime: about 5-10 minutes (the SEC allows at most 10 requests per second; the script stays well below).
"""
import csv, html, json, os, re, sys, time, urllib.request
from datetime import datetime, timedelta

USER_AGENT = os.environ.get("SEC_USER_AGENT", "")      # the SEC requires "name e-mail"; set SEC_USER_AGENT before running
INPUT = "edgar_input.csv"
OUT = "edgar_shares.csv"
LOG = "edgar_shares_log.txt"
TXT = "edgar_text"
DOCS = "edgar_docs"
REG_FORMS = {"S-1", "S-1/A", "F-1", "F-1/A", "S-11", "S-11/A", "POS AM"}  # POS AM: AGI cut its terms in one on the cut-off day
FINAL_FORMS = ["424B4", "424B1", "424B3"]
PAUSE = 0.25

os.makedirs(DOCS, exist_ok=True); os.makedirs(TXT, exist_ok=True)
logf = open(LOG, "w", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a); print(s); logf.write(s + "\n"); logf.flush()

def get(url, binary=False):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
            time.sleep(PAUSE)
            return b if binary else b.decode("utf-8", errors="replace")
        except Exception as e:
            err = e; time.sleep(2 * (i + 1))
    raise RuntimeError(f"{url}: {err}")

def ticker_map():
    d = json.loads(get("https://www.sec.gov/files/company_tickers.json"))
    return {v["ticker"].upper(): str(v["cik_str"]) for v in d.values()}

def filings(cik):
    """All filings of a CIK: recent block plus older pages."""
    sub = json.loads(get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"))
    blocks = [sub["filings"]["recent"]]
    for f in sub["filings"].get("files", []):
        blocks.append(json.loads(get("https://data.sec.gov/submissions/" + f["name"])))
    rows = []
    for b in blocks:
        for i in range(len(b["accessionNumber"])):
            rows.append(dict(form=b["form"][i], acc=b["accessionNumber"][i], date=b["filingDate"][i],
                             accepted=ny_from_utc(b["acceptanceDateTime"][i].replace("T", " ")).strftime("%Y-%m-%d %H:%M:%S"), doc=b["primaryDocument"][i]))
    return sub.get("name", ""), rows

def ny_from_utc(s):
    """EDGAR acceptanceDateTime is UTC. Convert to New York time with the US DST rule (2nd Sunday March - 1st Sunday Nov)."""
    t = datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
    y = t.year
    mar = datetime(y, 3, 8); start = mar + timedelta(days=(6 - mar.weekday()) % 7) + timedelta(hours=7)    # 2 a.m. EST = 07:00 UTC
    nov = datetime(y, 11, 1); end = nov + timedelta(days=(6 - nov.weekday()) % 7) + timedelta(hours=6)     # 2 a.m. EDT = 06:00 UTC
    return t - timedelta(hours=4 if start <= t < end else 5)

def doc_url(cik, acc, doc):
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{doc}"

def text_of(raw):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    t = html.unescape(t).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t)

NUM = r"(\d{1,3}(?:,\d{3}){1,4})"
PAT_OUT = re.compile(r"((?:[A-Za-z][A-Za-z\-]*\s){0,8})(?:to be\s+)?outstanding\s+(?:immediately\s+)?(?:after|following)\s+(?:this|the)\s+offering[^0-9$]{0,200}?" + NUM + r"\s+(?:shares|ordinary|units)", re.I)
PAT_OFFER = re.compile(NUM + r"\s+(?:shares\s+of\s+(?:our\s+)?(?:Class\s+[A-Z]\s+)?(?:common\s+stock|ordinary\s+shares)|(?:Class\s+[A-Z]\s+)?ordinary\s+shares|American\s+Depositary\s+Shares)", re.I)
PAT_RANGE = re.compile(r"between\s+\$\s?([\d.]+)\s+and\s+\$\s?([\d.]+)", re.I)
PAT_OPTION = re.compile(r"(?:up\s+to\s+(?:an\s+)?additional|option\s+to\s+purchase[^.]{0,80}?)\s*" + NUM + r"\s+(?:shares|ordinary|American)", re.I)

def parse(t):
    s = t.find("The Offering"); w = t[s:s + 40000] if s >= 0 else t[:80000]
    outs = []
    for m in PAT_OUT.finditer(w):
        n = int(m.group(2).replace(",", ""))
        snip = w[max(0, m.start() - 60):m.end() + 40]
        outs.append((n, snip))
    seen, uniq = set(), []
    for n, snip in outs:
        if n not in seen: seen.add(n); uniq.append((n, snip))
    off = PAT_OFFER.search(t[:20000]); rng = PAT_RANGE.search(t[:60000]); opt = PAT_OPTION.search(w)
    return dict(n_out=len(uniq), outs=uniq[:8],
                offered=int(off.group(1).replace(",", "")) if off else "",
                range_lo=rng.group(1) if rng else "", range_hi=rng.group(2) if rng else "",
                option=int(opt.group(1).replace(",", "")) if opt else "",
                offering_section_found=s >= 0)

def save_section(t, company, tag):
    """Write the prospectus summary 'The Offering' section (first occurrence followed by share figures) to a small text file."""
    best = -1
    for m in re.finditer(r"The Offering", t):
        if re.search(r"\d{1,3},\d{3},\d{3}", t[m.end():m.end() + 1500]): best = m.start(); break
    seg = t[best:best + 15000] if best >= 0 else ""
    open(os.path.join(TXT, re.sub(r"[^A-Za-z0-9]+", "_", company) + f"_{tag}.txt"), "w", encoding="utf-8").write(seg)
    return best >= 0

def fetch_doc(cik, f, tag, company):
    url = doc_url(cik, f["acc"], f["doc"])
    fn = os.path.join(DOCS, re.sub(r"[^A-Za-z0-9]+", "_", company) + f"_{tag}_{f['form'].replace('/', '')}_{f['acc']}.htm")
    if not os.path.exists(fn):
        open(fn, "wb").write(get(url, binary=True))
    return url, text_of(open(fn, encoding="utf-8", errors="replace").read())

def main():
    rows = list(csv.DictReader(open(INPUT, encoding="utf-8")))
    tmap = ticker_map()
    out = []
    for r in rows:
        co = r["company"]; rec = dict(company=co, ticker=r["ticker"], listing_date=r["listing_date"],
                                      cutoff_et=r["cutoff_et"], final_shares_m=r["final_shares_m"])
        try:
            cik = (r.get("cik") or "").strip() or tmap.get(r["ticker"].upper(), "")
            if not cik:
                rec["flag"] = "no CIK: add it to the cik column and rerun"; out.append(rec); log(co, rec["flag"]); continue
            name, F = filings(cik); rec.update(cik=cik, edgar_name=name)
            cut = datetime.strptime(r["cutoff_et"], "%Y-%m-%d %H:%M")
            lst = datetime.strptime(r["listing_date"][:10], "%Y-%m-%d")
            # acceptance times converted from UTC to New York time (ny_from_utc)
            reg = [f for f in F if f["form"] in REG_FORMS and datetime.strptime(f["accepted"], "%Y-%m-%d %H:%M:%S") <= cut]
            reg.sort(key=lambda f: f["accepted"])
            fin = []
            for form in FINAL_FORMS:
                fin = [f for f in F if f["form"] == form and abs((datetime.strptime(f["date"], "%Y-%m-%d") - lst).days) <= 5]
                if fin: break
            flags = []
            if not reg: flags.append("no registration filing before cut-off")
            if not fin: flags.append("no final prospectus within 5 days of listing (check CIK)")
            if reg and reg[-1]["accepted"][:10] == r["cutoff_et"][:10]: flags.append("last filing accepted on cut-off date: check time")
            if reg:
                # walk back past amendments without a prospectus (exhibit-only filings)
                for f in reversed(reg[-5:]):
                    url, t = fetch_doc(cik, f, "precut", co)
                    if save_section(t, co, "precut"): break
                    flags.append(f"{f['form']} {f['accepted']} has no offering section; used the previous filing")
                p = parse(t)
                same_day = [g for g in F if g["form"] in REG_FORMS and g["accepted"][:10] == r["cutoff_et"][:10]]
                rec["reg_filings_on_cutoff_date_ny"] = "; ".join(f"{g['form']} {g['accepted']}" for g in same_day)
                rec.update(pre_form=f["form"], pre_accepted_ny=f["accepted"], pre_url=url, pre_offered=p["offered"],
                           pre_range=f"{p['range_lo']}-{p['range_hi']}" if p["range_lo"] else "", pre_option=p["option"],
                           pre_section_found=p["offering_section_found"], pre_n_out=p["n_out"])
                for k, (n, snip) in enumerate(p["outs"], 1):
                    rec[f"pre_out{k}"] = n; rec[f"pre_snip{k}"] = snip
                if len(reg) > 1:
                    rec["pre_previous"] = "; ".join(f"{g['form']} {g['accepted']}" for g in reg[-4:-1])
            if fin:
                f = fin[0]; url, t = fetch_doc(cik, f, "final", co); save_section(t, co, "final"); p = parse(t)
                rec.update(fin_form=f["form"], fin_date=f["date"], fin_url=url, fin_offered=p["offered"], fin_option=p["option"], fin_n_out=p["n_out"])
                for k, (n, snip) in enumerate(p["outs"], 1):
                    rec[f"fin_out{k}"] = n; rec[f"fin_snip{k}"] = snip
            rec["flag"] = "; ".join(flags)
            log(co, cik, rec.get("pre_form", "-"), rec.get("pre_accepted_ny", "-"), rec.get("pre_n_out", "-"), rec["flag"])
        except Exception as e:
            rec["flag"] = f"error: {e}"; log(co, rec["flag"])
        out.append(rec)
    keys = []
    for rec in out:
        for k in rec:
            if k not in keys: keys.append(k)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(out)
    log(f"done: {len(out)} IPOs -> {OUT}; documents in {DOCS}/")

if __name__ == "__main__":
    if "@" not in USER_AGENT:
        sys.exit("Set USER_AGENT to your name and e-mail address first.")
    main()
