"""
Builds pit/prices/<FILE>.csv for delisted stocks from the official GPW quotes archive
(https://www.gpw.pl/archiwum-notowan): one page per session with all shares, so one
pass over the sessions serves every stock at once. Pages are cached in pit/gpw_archive/
(the run can be stopped and resumed). Uses curl (as for the GPW Benchmark PDFs),
one request per session with a pause -- a full 2013-2024 pass takes ~40-60 min.

Usage (from the scripts folder):
  venv/bin/python3 pit/gpw_archive.py                         # all stocks in pit/prices_TODO.csv
  venv/bin/python3 pit/gpw_archive.py --only COMARCH,LOTOS    # GPW names (column gpw_name)
  venv/bin/python3 pit/gpw_archive.py --final GETBACK=2018-06-30:0  # extra last row (bankruptcy)

Output columns: Date,Open,Close,Adj Close,Volume. Prices are NOMINAL (not adjusted for
dividends: conservative; not adjusted for splits: the script lists suspicious one-day
jumps > 45% for manual check). Volume = turnover / close (the archive gives turnover).
Educational material, not investment advice.
"""
import argparse
import csv
import io
import os
import subprocess
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "gpw_archive")
URL = "https://www.gpw.pl/archiwum-notowan?fetch=0&type=10&instrument=&date={:%d-%m-%Y}"
LOOKBACK_DAYS = 400   # 12-month momentum needs history before the first membership day
JUMP = 0.45
# earlier GPW short names of the same company (the archive uses the name valid on that day)
ALIASES = {"GRENEVIA": ["FAMUR"], "SANPL": ["BZWBK"], "CCC": [], "MANGATA": ["ZETKAMA"]}


def num(x):
    s = str(x).replace("\xa0", "").replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return float("nan")


def fetch(day, pause):
    path = os.path.join(CACHE, f"{day:%Y-%m-%d}.html")
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    r = subprocess.run(["curl", "-sS", "--fail", "--max-time", "60", "-A", "Mozilla/5.0", URL.format(day)],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"{day:%Y-%m-%d}: curl exit {r.returncode}: {r.stderr.decode(errors='replace')[:200]}")
    html = r.stdout.decode("utf-8", errors="replace")
    os.makedirs(CACHE, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    time.sleep(pause)
    return html


def parse(html):
    """-> DataFrame name, open, close, turnover_pln (empty on non-session days)."""
    try:
        tabs = pd.read_html(io.StringIO(html), thousands=None, decimal=",")
    except ValueError:
        return None
    for t in tabs:
        cols = [str(c).lower() for c in t.columns]
        if any("nazwa" in c for c in cols) and any("zamkni" in c for c in cols):
            def col(key):
                return t.columns[[i for i, c in enumerate(cols) if key in c][0]]
            out = pd.DataFrame({"name": t[col("nazwa")].astype(str).str.strip().str.upper(),
                                "open": t[col("otwarcia")].map(num),
                                "close": t[col("zamkni")].map(num),
                                "turnover": t[col("obrotu")].map(num) * 1000.0})
            return out
    return None


def targets(only):
    rows = list(csv.DictReader(open(os.path.join(HERE, "prices_TODO.csv"), encoding="utf-8")))
    check = {}
    cpath = os.path.join(HERE, "membership_check.csv")
    if os.path.exists(cpath):
        for r in csv.DictReader(open(cpath, encoding="utf-8")):
            a = pd.Timestamp(r["member_from"])
            b = pd.Timestamp(r["member_to"]) if r["member_to"] else pd.Timestamp.today()
            lo, hi = check.get(r["gpw_name"], (a, b))
            check[r["gpw_name"]] = (min(lo, a), max(hi, b))
    want = {}
    for r in rows:
        n = r["gpw_name"].upper()
        if only and n not in only:
            continue
        a, b = check.get(n, (pd.Timestamp("2014-03-22"), pd.Timestamp.today()))
        want[n] = (r["plik_pit_prices"], a - pd.Timedelta(days=LOOKBACK_DAYS), b + pd.Timedelta(days=45))
    return want


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated GPW names (default: all in prices_TODO.csv)")
    ap.add_argument("--final", action="append", default=[], help="NAME=YYYY-MM-DD:PRICE extra last row")
    ap.add_argument("--pause", type=float, default=0.7)
    ap.add_argument("--alias", action="append", default=[], help="NAME=OLDNAME (earlier GPW short name)")
    a = ap.parse_args()
    only = {x.strip().upper() for x in a.only.split(",")} if a.only else None
    want = targets(only)
    if not want:
        raise SystemExit("nothing to do (check --only names against gpw_name in prices_TODO.csv)")
    start = min(v[1] for v in want.values())
    end = min(max(v[2] for v in want.values()), pd.Timestamp.today())
    days = pd.bdate_range(start, end)
    print(f"[i] {len(want)} stocks, {len(days)} weekdays {start:%Y-%m-%d} – {end:%Y-%m-%d} "
          f"(cached pages are reused; stop with Ctrl+C and rerun to resume)")
    alias = {k: list(v) for k, v in ALIASES.items()}
    for x in a.alias:
        n, old = x.split("=", 1)
        alias.setdefault(n.strip().upper(), []).append(old.strip().upper())
    lookup = {}
    for n in want:
        lookup[n] = n
        for old in alias.get(n, []):
            lookup[old] = n
    data = {n: [] for n in want}
    for k, day in enumerate(days, 1):
        live = [n for n, (_, lo, hi) in want.items() if lo <= day <= hi]
        if not live:
            continue
        t = parse(fetch(day, a.pause))
        if t is None or t.empty:
            continue
        t = t[t["name"].map(lookup).isin(live)]
        for _, r in t.iterrows():
            if r["close"] > 0:
                data[lookup[r["name"]]].append((day, r["open"], r["close"], r["turnover"]))
        if k % 100 == 0:
            print(f"    {k}/{len(days)} {day:%Y-%m-%d}")

    finals = {}
    for f in a.final:
        n, rest = f.split("=", 1)
        d, p = rest.split(":")
        finals[n.strip().upper()] = (pd.Timestamp(d), float(p))
    os.makedirs(os.path.join(HERE, "prices"), exist_ok=True)
    for n, (fname, lo, _) in want.items():
        rows = data[n]
        if not rows:
            print(f"[!] {n}: no quotes found in the archive (name differs? check the GPW short name)")
            continue
        d = pd.DataFrame(rows, columns=["Date", "Open", "Close", "Turnover"]).drop_duplicates("Date")
        d["Open"] = d["Open"].where(d["Open"] > 0, d["Close"])
        d["Volume"] = (d["Turnover"] / d["Close"]).round()
        if n in finals:
            fd, fp = finals[n]
            if fd > d["Date"].iloc[-1]:
                d.loc[len(d)] = [fd, fp, fp, 0.0, 0.0]
        d["Adj Close"] = d["Close"]
        jumps = d[(d["Close"].pct_change().abs() > JUMP)]
        out = os.path.join(HERE, "prices", f"{fname}.csv")
        d[["Date", "Open", "Close", "Adj Close", "Volume"]].to_csv(out, index=False, date_format="%Y-%m-%d")
        msg = f"[i] {fname}.csv ({n}): {len(d)} rows {d['Date'].iloc[0]:%Y-%m-%d} – {d['Date'].iloc[-1]:%Y-%m-%d}, " \
              f"last {d['Close'].iloc[-1]}"
        if d["Date"].iloc[0] > lo + pd.Timedelta(days=LOOKBACK_DAYS + 60):
            msg += (f"\n    [!] quotes start late (membership needs data from {lo + pd.Timedelta(days=LOOKBACK_DAYS):%Y-%m-%d}):"
                    f" earlier GPW name? rerun with --alias {n}=OLDNAME")
        if len(jumps):
            msg += "\n    [!] one-day jumps > 45% (split/consolidation? check): " + ", ".join(
                f"{r.Date:%Y-%m-%d} {r.Close}" for r in jumps.itertuples())
        print(msg)


if __name__ == "__main__":
    main()
