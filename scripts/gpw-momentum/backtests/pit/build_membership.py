"""
Builds pit/index_membership.csv from the GPW Benchmark historical index portfolios
(https://gpwbenchmark.pl/historyczne-portfele-indeksow): one PDF per revision and index
(WIG20, mWIG40, sWIG80), listing ISIN + GPW short name of every member.

Usage (on your Mac, from the scripts folder; needs: venv/bin/pip install pypdf requests truststore):
  venv/bin/python3 pit/build_membership.py            # downloads PDFs to pit/gpwb_pdf/ (cached)
  venv/bin/python3 pit/build_membership.py --offline  # re-parse cached PDFs only

Outputs:
  pit/index_membership.csv   ticker,index,date_from,date_to,source  (input of pit_backtest.py)
  pit/membership_review.csv  every ISIN: GPW name, ticker used, mapped?, first/last membership
                             -> CHECK IT. Unmapped names are used as the ticker as-is
                             (fine for delisted stocks: name the price file pit/prices/<NAME>.csv;
                             for stocks still listed add the Yahoo ticker to pit/ticker_map.csv).

Assumption: the PDF dated D is the portfolio valid AFTER the revision session D, i.e. from
D+1 until the next revision. Extraordinary mid-quarter changes (delistings) are not in the
quarterly files: such a stock stays "member" until the next revision, which is harmless
once its last price is in pit/prices/.
Educational material, not investment advice.
"""
import argparse
import csv
import os
import re
import sys
import time

import pandas as pd

try:  # use the macOS Keychain for TLS: it completes certificate chains that the server
    import truststore  # sends incomplete (gpwbenchmark.pl), which certifi cannot. Verification stays ON.
    truststore.inject_into_ssl()
except ImportError:
    truststore = None

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = "https://gpwbenchmark.pl/historyczne-portfele-indeksow"
BASE = "https://gpwbenchmark.pl/pub/BENCHMARK/files/PDF/historyczne/"
PDF_DIR = os.path.join(HERE, "gpwb_pdf")
MAP_FILE = os.path.join(HERE, "ticker_map.csv")
FIRST = "2014-01-01"          # need the portfolio valid at the backtest start (2015-01)
SIZE = {"WIG20": 20, "mWIG40": 40, "sWIG80": 80}
LINK = re.compile(r"(\d{4})_(\d{2})_(\d{2})_(WIG20|mWIG40|sWIG80)(?:_MIS80)?\.pdf", re.I)
RESERVE = re.compile(r"lista\s+rezerwowa|reserve\s+list", re.I)
ROW = re.compile(r"\b([A-Z]{2}[A-Z0-9]{9}\d)\s+([A-Z0-9][A-Z0-9.&\-]*)")


def http_get(url):
    import requests
    try:
        r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        return r
    except requests.exceptions.RequestException as e:
        root = e
        while root.__cause__ or root.__context__:
            root = root.__cause__ or root.__context__
        hint = ("venv/bin/pip install truststore, then run again; if it still fails, "
                if truststore is None and isinstance(e, requests.exceptions.SSLError) else "")
        raise SystemExit(
            f"\n[!] Download failed: {url}\n    {type(e).__name__}: {e}\n"
            f"    root cause: {type(root).__name__}: {root}\n"
            f"Fix: {hint}download the PDFs by hand in the browser into pit/gpwb_pdf/ "
            "(original names, e.g. 2015_03_20_sWIG80.pdf) and run with --offline.\n"
            "     List of expected links: venv/bin/python3 pit/build_membership.py --urls")


def list_files(offline):
    if offline:
        names = os.listdir(PDF_DIR) if os.path.isdir(PDF_DIR) else []
    else:
        names = LINK.findall(http_get(PAGE).text)
        names = [f"{y}_{m}_{d}_{i}.pdf" for y, m, d, i in names]
    out = {}
    for n in set(names):
        mt = LINK.fullmatch(n) or LINK.search(n)
        if not mt:
            continue
        y, m, d, idx = mt.groups()
        idx = {"wig20": "WIG20", "mwig40": "mWIG40", "swig80": "sWIG80"}[idx.lower()]
        date = pd.Timestamp(f"{y}-{m}-{d}")
        if date >= pd.Timestamp(FIRST):
            out[(date, idx)] = n
    return out


def get_pdf(name, offline):
    path = os.path.join(PDF_DIR, name)
    if not os.path.exists(path):
        if offline:
            raise SystemExit(f"missing {path}")
        r = http_get(BASE + name)
        os.makedirs(PDF_DIR, exist_ok=True)
        with open(path, "wb") as f:
            f.write(r.content)
        time.sleep(0.5)
    return path


def parse(path, size):
    """Members are the first table; the reserve list follows it. Cut at the reserve-list
    heading; if the text order is unusual, fall back to the first `size` ISIN rows."""
    from pypdf import PdfReader
    text = "\n".join(p.extract_text() or "" for p in PdfReader(path).pages)

    def rows_of(t):
        seen, rows = set(), []
        for isin, name in ROW.findall(t):
            if isin not in seen:
                seen.add(isin)
                rows.append((isin, name))
        return rows

    cut = RESERVE.search(text)
    rows = rows_of(text[:cut.start()]) if cut else []
    if len(rows) != size:
        rows = rows_of(text)[:size]
    return rows


def load_map():
    m = {}
    if os.path.exists(MAP_FILE):
        with open(MAP_FILE, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("key") and r.get("ticker"):
                    m[r["key"].strip().upper()] = r["ticker"].strip().upper()
    return m


def third_fridays():
    """Expected revision dates: 3rd Friday of Mar/Jun/Sep/Dec (GPW Benchmark rule)."""
    out = []
    for y in range(int(FIRST[:4]), pd.Timestamp.today().year + 1):
        for m in (3, 6, 9, 12):
            d = pd.Timestamp(y, m, 1)
            d += pd.Timedelta(days=(4 - d.weekday()) % 7 + 14)
            if pd.Timestamp(FIRST) <= d <= pd.Timestamp.today():
                out.append(d)
    return out


def write_urls():
    path = os.path.join(HERE, "gpwb_urls.txt")
    with open(path, "w") as f:
        for d in third_fridays():
            for i in SIZE:
                suffix = "_MIS80" if (i == "sWIG80" and d.year <= 2014) else ""
                f.write(f"{BASE}{d:%Y_%m_%d}_{i}{suffix}.pdf\n")
    print(f"[i] wrote {path} ({3 * len(third_fridays())} URLs). Download them into pit/gpwb_pdf/, e.g.:\n"
          "    mkdir -p pit/gpwb_pdf && cd pit/gpwb_pdf && xargs -n1 curl -sSfO < ../gpwb_urls.txt; cd ../..\n"
          "  (a missing date = revision moved by a holiday: take it from the web page by hand)\n"
          "  then: venv/bin/python3 pit/build_membership.py --offline")


def check_yahoo(review, names, ticker):
    """For every company: Yahoo name and price range under the ticker used. Flags
    (a) possible wrong mapping (Yahoo name shares no word with the GPW name),
    (b) stocks that need pit/prices/<TICKER>.csv (no Yahoo prices during membership)."""
    import yfinance as yf
    tick = sorted({ticker(i) + ".WA" for i in review})
    print(f"[i] checking {len(tick)} tickers in Yahoo (a few minutes)...")
    px = yf.download(tick, start="2013-06-01", auto_adjust=False, progress=True, threads=True)["Close"]
    rows = []
    for isin, (a_, b_) in sorted(review.items(), key=lambda kv: names[kv[0]]):
        t = ticker(isin) + ".WA"
        s_ = px[t].dropna() if t in px else pd.Series(dtype=float)
        first = s_.index[0] if len(s_) else None
        last = s_.index[-1] if len(s_) else None
        try:
            yname = (yf.Ticker(t).info or {}).get("longName") or ""
        except Exception:
            yname = ""
        end = b_ if b_ is not None else pd.Timestamp.today()
        need_px = first is None or first > a_ + pd.Timedelta(days=40) or last < end - pd.Timedelta(days=40)
        g = re.sub(r"[^A-Z]", "", names[isin].upper())
        y = re.sub(r"[^A-Z]", "", yname.upper())
        name_ok = "" if not yname else ("ok" if g[:4] in y or y[:4] in g else "CHECK")
        rows.append([isin, names[isin], t.replace(".WA", ""), yname, name_ok,
                     f"{first:%Y-%m-%d}" if first is not None else "", f"{last:%Y-%m-%d}" if last is not None else "",
                     f"{a_:%Y-%m-%d}", f"{b_:%Y-%m-%d}" if b_ is not None else "", "YES" if need_px else ""])
    path = os.path.join(HERE, "membership_check.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["isin", "gpw_name", "ticker", "yahoo_name", "name_check", "yahoo_first", "yahoo_last",
                    "member_from", "member_to", "needs_price_file"])
        w.writerows(rows)
    n_px = sum(r[-1] == "YES" for r in rows)
    n_nm = sum(r[4] == "CHECK" for r in rows)
    print(f"[i] wrote {path}: {n_px} need a price file in pit/prices/, {n_nm} names to check")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--urls", action="store_true", help="only write pit/gpwb_urls.txt (expected PDF links)")
    ap.add_argument("--check-yahoo", action="store_true",
                    help="after building, check every ticker in Yahoo -> pit/membership_check.csv")
    a = ap.parse_args()
    if a.urls:
        return write_urls()
    files = list_files(a.offline)
    if not files and a.offline:
        raise SystemExit("pit/gpwb_pdf/ is empty or missing. Download the PDFs first:\n"
                         "  venv/bin/python3 pit/build_membership.py --urls\n"
                         "  mkdir -p pit/gpwb_pdf && cd pit/gpwb_pdf && xargs -n1 curl -sSfO < ../gpwb_urls.txt; cd ../..\n"
                         "(or save them from the web page in a browser), then run --offline again.")
    if not files:
        raise SystemExit("No PDF links found (page layout changed?). Download PDFs by hand into pit/gpwb_pdf/ "
                         "keeping names like 2015_03_20_sWIG80.pdf and use --offline.")
    dates = sorted({d for d, _ in files})
    print(f"[i] {len(dates)} revisions {dates[0]:%Y-%m-%d} – {dates[-1]:%Y-%m-%d}, {len(files)} PDFs")

    snap, names, problems = {}, {}, []
    for (d, idx), n in sorted(files.items()):
        rows = parse(get_pdf(n, a.offline), SIZE[idx])
        if len(rows) != SIZE[idx]:
            problems.append(f"{n}: {len(rows)} members (expected {SIZE[idx]})")
        for isin, name in rows:
            snap.setdefault(d, {})[isin] = idx
            names[isin] = name          # files processed in date order -> latest name wins
    for d in dates:
        missing = [i for i in SIZE if (d, i) not in files]
        if missing:
            problems.append(f"{d:%Y-%m-%d}: no file for {', '.join(missing)}")

    tmap = load_map()
    if not tmap:
        print(f"[!] {MAP_FILE} not found or empty: no GPW name -> Yahoo ticker mapping is applied.")
    def ticker(isin):
        return tmap.get(isin) or tmap.get(names[isin].upper()) or names[isin].upper()

    # periods: snapshot d valid from d+1 until next revision d'+1
    out, review = [], {}
    bounds = [d + pd.Timedelta(days=1) for d in dates] + [None]
    for isin in names:
        run = None
        for k, d in enumerate(dates):
            idx = snap.get(d, {}).get(isin)
            if run and run[0] != idx:
                out.append((isin, run[0], run[1], bounds[k]))
                run = None
            if idx and not run:
                run = (idx, bounds[k])
        if run:
            out.append((isin, run[0], run[1], None))
    with open(os.path.join(HERE, "index_membership.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "index", "date_from", "date_to", "source"])
        for isin, idx, a_, b_ in sorted(out, key=lambda r: (ticker(r[0]), r[2])):
            w.writerow([ticker(isin), idx.upper(), f"{a_:%Y-%m-%d}", f"{b_:%Y-%m-%d}" if b_ is not None else "",
                        f"GPW Benchmark {names[isin]} {isin}"])
            rv = review.setdefault(isin, [a_, b_])
            rv[0] = min(rv[0], a_)
            rv[1] = None if (b_ is None or rv[1] is None) else max(rv[1], b_)
    with open(os.path.join(HERE, "membership_review.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["isin", "gpw_name", "ticker", "mapped", "first_from", "last_to", "member_now"])
        for isin, (a_, b_) in sorted(review.items(), key=lambda kv: names[kv[0]]):
            mapped = isin in tmap or names[isin].upper() in tmap
            w.writerow([isin, names[isin], ticker(isin), "yes" if mapped else "NO",
                        f"{a_:%Y-%m-%d}", f"{b_:%Y-%m-%d}" if b_ is not None else "", "yes" if b_ is None else ""])
    if a.check_yahoo:
        check_yahoo(review, names, ticker)
    n_un = sum(1 for i in review if not (i in tmap or names[i].upper() in tmap))
    print(f"[i] {len(out)} membership rows, {len(review)} companies, {n_un} without ticker mapping")
    print("[i] wrote pit/index_membership.csv and pit/membership_review.csv")
    if problems:
        print("[!] CHECK:\n  " + "\n  ".join(problems))
        sys.exit(1)


if __name__ == "__main__":
    main()
