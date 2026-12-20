"""
Momentum GPW — portfolio selection (frozen spec v8.1/v9), two variants.

The universe is the current WIG20 + mWIG40 + sWIG80 composition, scraped from
bankier.pl on every run (cached in output/index_members.json as a fallback);
sectors for the per-sector cap and the quarterly financial results shown for
the selected stocks also come from bankier.pl (output/sectors.json,
refreshed every SECTOR_MAX_AGE_DAYS).
Downloads ~3y of daily prices from Yahoo Finance (re-fetching tickers the bulk
download dropped one by one), ranks stocks by 6m/12m momentum, applies the
filters below and tracks two strategies side by side (separate state files, so
they can be compared later):

  weekly   rebalances every run, on the latest session's prices
           -> weekly_YYYY-MM-DD.md, state_weekly.json
  monthly  rebalances once per month, on the last complete month's prices;
           later runs in the same month leave it unchanged
           -> monthly_YYYY-MM.md, state_monthly.json

With --dry-run it only prints the proposals: no reports, state or ERROR_*.md
are written (the index/sector caches are still refreshed), so it is safe to
run by hand. On a crash it writes ERROR_*.md. Runs weekly (Saturday) via launchd -> gpw-momentum.sh,
which then uploads OUTPUT_DIR to Google Drive.

Requires: pandas numpy yfinance (installed in ./venv)

Changes 2026-10 (implementation fidelity to SPEC v10 / Script A; strategy
parameters unchanged — switches in "Implementation switches" below):
  * Weights now drift with prices between rebalances (Script A semantics):
    current weights = weights at the last rebalance x price change since then,
    or the broker statement in output/actual_<variant>.json if present and newer.
  * CAP_MODE="cash": a position above MAX_WEIGHT is trimmed at the rebalance and
    the excess goes to cash (SPEC §5.4, Script A); new positions get the actual
    value of the sold ones. A TRIM line is printed.
  * SECTOR_SOURCE="spec": the per-sector limit uses the 13 SPEC sectors from
    sectors_spec.json (next to this script); a stock with no SPEC sector can't
    be newly bought (it is listed in the report instead).
  * VOL_NAN_REJECT: a stock whose 252d volatility can't be computed fails the
    volatility filter; daily returns use forward-filled prices (pandas-version
    independent, same as pandas 2 default).
  * Report: data-freshness check (GPW calendar approximation), current vs.
    target weights, full top-20 ranking with status, stocks rejected by filters
    with the reason, sector counts.
  * --only weekly|monthly|both. The monthly variant is not saved when the
    month's last session is missing from Yahoo (it is retried on the next run).
"""

import argparse
import functools
import io
import json
import os
import re
import sys
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import yfinance as yf

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
DEFAULT_CAPITAL = 500_000  # PLN; drives the per-stock liquidity (ADV) requirement

# ---- Strategy parameters (frozen spec — do not change) ----
TOP_N = 8
BUFFER_RANK = 15      # held stocks are kept while ranked within this
MIN_HISTORY_M = 13
SMA_MONTHS = 10       # market trend filter
MAX_WEIGHT = 0.20
VOL_MAX = 0.70        # max annualised 252d volatility
MIN_PRICE = 2.0
ABS_MOMENTUM = True   # require positive 6m and 12m returns
MAX_PER_SECTOR = 3
ADV_PCT = 0.05
ADV_DAYS = 3
ADV_WINDOW = 63

# ---- Implementation switches (fidelity to SPEC v10 / Script A, not strategy parameters) ----
CAP_MODE = "cash"        # "cash": trim > MAX_WEIGHT at rebalance, excess to cash (SPEC §5.4, Script A)
                         # "spread": pre-2026-10 behaviour (target weights only, excess spread to others)
SECTOR_SOURCE = "spec"   # "spec": 13 SPEC sectors from sectors_spec.json; "bankier": bankier.pl sectors
VOL_NAN_REJECT = True    # unknown 252d volatility fails the VOL_MAX filter
MIN_COVERAGE = 0.5       # drop trailing sessions where fewer tickers than this share have a price
RANKING_ROWS = 20        # rows of the full ranking printed in the report
CORP_EVENTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corporate_events.json")
DD_REVIEW, DD_DECISION = -0.25, -0.35   # M1 capital protocol thresholds (review only, no trades)
FORWARD_TEST_START = "2026-10"           # D11: first monthly signal of the official forward-test (executed 2026-11-02)
PAPER_N10 = {"top_n": 10, "buffer": 20, "paper": True, "start": "2026-10", "no_financials": True}  # B5 / D6 paper variant
SECTORS_SPEC_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sectors_spec.json")

INDICES = ["WIG20", "MWIG40", "SWIG80"]  # universe = current members of these
BANKIER = "https://www.bankier.pl"
INDEX_URL = BANKIER + "/inwestowanie/profile/quote.html?symbol={}"
PROFILE_URL = BANKIER + "/gielda/notowania/akcje/{}/podstawowe-dane"
INDEX_CACHE = os.path.join(OUTPUT_DIR, "index_members.json")
SECTOR_CACHE = os.path.join(OUTPUT_DIR, "sectors.json")
SECTOR_MAX_AGE_DAYS = 30  # re-fetch a stock's sector from Bankier after this
USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# Used only when Bankier has no sector for a stock (neither field nor sector index).
SECTOR_FALLBACK = {"REX": "rekreacja i wypoczynek"}  # restaurants/franchise, like EAT

SECTORS = {}  # Yahoo ticker -> bankier.pl sector, filled by load_universe()
SPEC_SECTORS = {}  # Yahoo ticker -> SPEC sector, filled by load_spec_sectors()
SPEC_SECTORS_INFO = {"approved": True, "proposed": set()}
BANKIER_SYMBOLS = {}  # GPW ticker -> Bankier symbol, filled by load_universe()

FIN_URL = BANKIER + "/gielda/notowania/akcje/{}/wyniki-finansowe"
FIN_ASSUMED_LAG_DAYS = 120  # publication date assumed this long after quarter end when Bankier gives none
FIN_QUARTERS = 5  # latest reported period + 4 before it (incl. the same one a year ago)
FIN_ROWS = [  # shown when present; banks and insurers have different top lines
    "Przychody netto ze sprzedaży",
    "Przychody z podstawowej działalności operacyjnej",
    "Wynik na działalności bankowej",
    "Zysk (strata) z dział. operacyjnej (EBIT)",
    "EBITDA",
    "Zysk (strata) netto",
    "Zysk na akcję TTM (zł)",
    "Marża zysku netto",
    "Rentowność kapitału własnego (ROE)",
]
PL_MONTHS = {"Sty": 1, "Lut": 2, "Mar": 3, "Kwi": 4, "Maj": 5, "Cze": 6,
             "Lip": 7, "Sie": 8, "Wrz": 9, "Paź": 10, "Lis": 11, "Gru": 12}


def sector(t):
    """Sector used by the MAX_PER_SECTOR limit; None = no SPEC sector (spec mode)."""
    if SECTOR_SOURCE == "spec":
        return SPEC_SECTORS.get(t)
    return SECTORS.get(t, "other")


def sector_label(t):
    s = sector(t)
    if s is None:
        return "NO SPEC SECTOR"
    if SECTOR_SOURCE == "spec" and short(t) in SPEC_SECTORS_INFO["proposed"] \
            and not SPEC_SECTORS_INFO["approved"]:
        return f"{s} (proposed)"
    return s


def load_spec_sectors():
    """Fill SPEC_SECTORS from sectors_spec.json: the frozen SPEC dictionary plus
    proposed mappings for stocks added to the indices after 08.2026."""
    if SECTOR_SOURCE != "spec":
        return
    if not os.path.exists(SECTORS_SPEC_FILE):
        raise SystemExit(f"SECTOR_SOURCE='spec' but {SECTORS_SPEC_FILE} is missing.")
    with open(SECTORS_SPEC_FILE, encoding="utf-8") as f:
        d = json.load(f)
    allowed = set(d["allowed_sectors"])
    mapping = {**d.get("proposed", {}), **d["spec"]}  # the SPEC dictionary wins
    bad = {t: s for t, s in mapping.items() if s not in allowed}
    if bad:
        raise SystemExit(f"Unknown sector names in {SECTORS_SPEC_FILE}: {bad}")
    SPEC_SECTORS.clear()
    SPEC_SECTORS.update({t + ".WA": s for t, s in mapping.items()})
    SPEC_SECTORS_INFO.update(approved=bool(d.get("approved")),
                             proposed=set(d.get("proposed", {})) - set(d["spec"]))
    with open(os.path.join(OUTPUT_DIR, "sectors_spec_used.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)


def gpw_holidays(year):
    """GPW session-free days (approximation: fixed holidays + Good Friday,
    Easter Monday, Corpus Christi). Used only for the data-freshness check."""
    from dateutil.easter import easter
    e = pd.Timestamp(easter(year))
    fixed = [(1, 1), (1, 6), (5, 1), (5, 3), (8, 15), (11, 1), (11, 11),
             (12, 24), (12, 25), (12, 26), (12, 31)]
    return ({pd.Timestamp(year, m, d) for m, d in fixed}
            | {e - pd.Timedelta(days=2), e + pd.Timedelta(days=1), e + pd.Timedelta(days=60)})


def last_session_on_or_before(day):
    d = pd.Timestamp(day).normalize()
    while d.weekday() >= 5 or d in gpw_holidays(d.year):
        d -= pd.Timedelta(days=1)
    return d


def short(t):
    return t.replace(".WA", "")


def fetch_html(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def fetch_index_members(index):
    """Current constituents of a GPW index as {GPW ticker: Bankier symbol},
    scraped from the index's Bankier.pl quote page (the table with a "Ticker"
    column; the name column links to each stock's page)."""
    html = fetch_html(INDEX_URL.format(index))
    tables = [t for t in pd.read_html(io.StringIO(html), extract_links="body")
              if "Ticker" in t.columns]
    if not tables:
        raise ValueError(f"no composition table on the {index} page")
    return {ticker.strip().upper(): link.split("symbol=")[-1]
            for (_, link), (ticker, _) in zip(tables[0]["Nazwa"], tables[0]["Ticker"])}


def page_lines(html):
    """Visible text of a page, one non-empty line per element."""
    html = re.sub(r"<(script|style|svg)\b.*?</\1>", "", html, flags=re.S)
    return [s for s in (line.strip() for line in re.sub(r"<[^>]+>", "\n", html).split("\n")) if s]


def fetch_sector(symbol):
    """Sector of a stock from Bankier: the first part of "Sektor/branża" on its
    basic-data page (e.g. "banki/banki komercyjne" -> "banki"). Some stocks have
    it blank; then use the GPW sector index listed on its quote page
    (e.g. WIG-BANKI -> "banki"). Returns None if neither is available."""
    lines = page_lines(fetch_html(PROFILE_URL.format(symbol)))
    if "Sektor/branża" in lines:
        name = lines[lines.index("Sektor/branża") + 1].split("/")[0].strip()
        if name and "--" not in name:
            return name
    idx = re.findall(r">\s*WIG-([A-Z]+)\s*<", fetch_html(INDEX_URL.format(symbol)))
    idx = [i for i in idx if i not in ("ESG", "POLAND")]  # not sector indices
    return idx[0].lower() if idx else None


def load_sectors(members):
    """Fill SECTORS for {GPW ticker: Bankier symbol}, re-using SECTOR_CACHE
    entries younger than SECTOR_MAX_AGE_DAYS and keeping stale ones when a
    fetch fails."""
    cache = {}
    if os.path.exists(SECTOR_CACHE):
        with open(SECTOR_CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    cutoff = pd.Timestamp.now() - pd.Timedelta(days=SECTOR_MAX_AGE_DAYS)
    todo = {t: sym for t, sym in members.items()
            if t not in cache or pd.Timestamp(cache[t]["fetched"]) < cutoff}
    if todo:
        print(f"[i] Fetching sectors of {len(todo)} stocks from bankier.pl...")
        with ThreadPoolExecutor(max_workers=8) as ex:
            futures = {t: ex.submit(fetch_sector, sym) for t, sym in todo.items()}
        failed = []
        for t, fut in futures.items():
            try:
                cache[t] = {"sector": fut.result(), "fetched": f"{pd.Timestamp.now():%Y-%m-%d}"}
            except Exception:
                failed.append(t)
        if failed:
            print(f"[!] Cannot fetch sector for: {', '.join(failed)} (using cache if any)")
        with open(SECTOR_CACHE, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(cache.items())), f, indent=2, ensure_ascii=False)
    SECTORS.clear()
    for t in members:
        name = cache.get(t, {}).get("sector") or SECTOR_FALLBACK.get(t)
        if name:
            SECTORS[t + ".WA"] = name
    no_sector = sorted(t for t in members if t + ".WA" not in SECTORS)
    if no_sector:
        print(f"[!] No sector on bankier.pl (counted as 'other'): {', '.join(no_sector)}")


def load_universe():
    """Yahoo tickers of all current index members; also fills SECTORS.
    Falls back to the last successful download (INDEX_CACHE) if Bankier is
    unavailable."""
    members = {}
    try:
        for index in INDICES:
            members[index] = fetch_index_members(index)
            print(f"[i] {index}: {len(members[index])} members (bankier.pl)")
        with open(INDEX_CACHE, "w", encoding="utf-8") as f:
            json.dump({"fetched": f"{pd.Timestamp.now():%Y-%m-%d %H:%M}", **members}, f, indent=2)
    except Exception as e:
        if not os.path.exists(INDEX_CACHE):
            raise SystemExit(f"Cannot fetch index members ({e}) and no cache {INDEX_CACHE}.")
        with open(INDEX_CACHE, encoding="utf-8") as f:
            cached = json.load(f)
        print(f"[!] Cannot fetch index members ({e}); using cache from {cached['fetched']}.")
        members = {i: cached[i] for i in INDICES}
    all_members = {t: sym for m in members.values() for t, sym in m.items()}
    BANKIER_SYMBOLS.clear()
    BANKIER_SYMBOLS.update(all_members)
    load_sectors(all_members)
    return sorted(t + ".WA" for t in all_members)


def pl_date(text):
    """Bankier date: "Cze 2026" -> 2026-06-30 (month end), "13 Sie 2026" -> 2026-08-13."""
    parts = text.split()
    month, year = PL_MONTHS[parts[-2]], int(parts[-1])
    if len(parts) == 3:
        return pd.Timestamp(year, month, int(parts[0]))
    return pd.Timestamp(year, month, 1) + pd.offsets.MonthEnd(0)


def fin_number(text):
    """"12 839 000" -> 12839000.0, "10,37%" -> 10.37, "-- --" -> None."""
    text = str(text).replace("\xa0", "").replace(" ", "").replace("zł", "")
    try:
        return float(text.rstrip("%").replace(",", "."))
    except ValueError:
        return None


@functools.lru_cache(maxsize=None)
def fin_header(col):
    """(quarter end, published date or None) from one column header of the
    Bankier results table. Copes with 1-, 2- or 3-level headers, link text and
    extra words: the publication date is the "DD Mon YYYY" part, the quarter
    the remaining "Mon YYYY" part. Returns (None, None) for non-period columns."""
    parts = col if isinstance(col, tuple) else (col,)
    text = " | ".join(str(p) for p in parts if not str(p).startswith("Unnamed"))
    months = "|".join(PL_MONTHS)
    pub = re.search(rf"\b(\d{{1,2}}) ({months}) (\d{{4}})\b", text)
    rest = text[:pub.start()] + text[pub.end():] if pub else text
    q = re.search(rf"\b({months}) (\d{{4}})\b", rest)
    if not q:
        return None, None
    return pl_date(q.group(0)), (pl_date(pub.group(0)) if pub else None)


@functools.lru_cache(maxsize=None)
def fetch_financials(symbol):
    """Quarterly results of a stock from Bankier. Returns (table, published):
    table rows are the FIN_ROWS present (PLN thousands, or % for ratios),
    columns are quarter-end dates; published maps quarter end -> the date its
    report was published or last updated (if the page gives none, assumed
    FIN_ASSUMED_LAG_DAYS after the quarter end, so there is no look-ahead)."""
    html = fetch_html(FIN_URL.format(symbol))
    tables = pd.read_html(io.StringIO(html), thousands=None)
    # Bankier may split results into several tables (e.g. income statement and
    # ratios, with different column sets): parse every table that has period
    # columns and merge their rows; the first table providing a row wins.
    parts, published = [], {}
    for tab in tables:
        cols = [(c, *fin_header(c)) for c in tab.columns[1:]]
        cols = [(c, q, p) for c, q, p in cols if q is not None]
        if not cols:
            continue
        t = tab.set_index(tab.columns[0])[[c for c, _, _ in cols]]
        t.columns = [q for _, q, _ in cols]
        t = t.loc[:, ~t.columns.duplicated(keep="last")]
        for _, q, p in cols:
            if p is not None or q not in published:
                published[q] = p or q + pd.Timedelta(days=FIN_ASSUMED_LAG_DAYS)
        parts.append(t)
    if not parts:
        raise ValueError("no results table with period columns on the page")
    t = pd.concat(parts, axis=0, sort=True)
    t = t.loc[:, ~t.columns.duplicated(keep="last")]
    t.index = [next((r for r in FIN_ROWS if str(i).startswith(r)), None) for i in t.index]
    t = t[t.index.notna()].map(fin_number)
    return t[~t.index.duplicated()], published


def financials_section(tickers, asof):
    """Report section with the latest FIN_QUARTERS quarters of results for
    each ticker, using only reports published by `asof` (no look-ahead)."""
    lines = ["", "## Financial results (bankier.pl; PLN m unless stated)", ""]
    if not tickers:
        return lines + ["(no positions)"]
    for t in tickers:
        lines += [f"### {short(t)}", ""]
        try:
            tab, published = fetch_financials(BANKIER_SYMBOLS[short(t)])
        except Exception as e:
            lines += [f"(unavailable: {type(e).__name__}: {e})", ""]
            continue
        reported = [c for c in tab.columns if published[c] <= asof]
        if not reported:
            lines += ["(no results published yet)", ""]
            continue
        latest = max(reported)
        cols = sorted(c for c in tab.columns if c <= latest)[-FIN_QUARTERS:]
        year_ago = latest - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)
        rows = [r for r in tab.index if tab.loc[r, cols].notna().any()]
        if not rows:
            lines += ["(no income-statement data on bankier.pl)", ""]
            continue
        lines += [f"Latest period: {latest:%Y-%m}, published {published[latest]:%Y-%m-%d}", "",
                  "| | " + " | ".join(f"{c:%Y-%m}" for c in cols) + " | y/y |",
                  "|---" * (len(cols) + 2) + "|"]
        for r in rows:
            pct = r.startswith(("Marża", "Rentowność"))
            eps = r.startswith("Zysk na akcję")
            vals = tab.loc[r]
            cells = ["–" if pd.isna(vals[c]) else f"{vals[c]:.1f}%" if pct
                     else f"{vals[c]:.2f} zł" if eps else f"{vals[c] / 1000:,.1f}"
                     for c in cols]
            now, before = vals[latest], vals.get(year_ago, np.nan)
            if pd.isna(now) or pd.isna(before):
                yoy = "–"
            elif pct:
                yoy = f"{now - before:+.1f} pp"
            else:
                yoy = f"{now / before - 1:+.0%}" if before > 0 else "n/a"
            lines.append(f"| {r} | " + " | ".join(cells) + f" | {yoy} |")
        lines.append("")
    return lines


def load_state(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    print(f"[i] No state file {path}, starting from scratch (no holdings).")
    return {"last_rebalance": None, "holdings": {}, "cash_weight": 1.0}


def save_state(path, state):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def rebalance_date(state):
    """Close date the stored weights refer to: state['asof'], or (older state
    files) the last session of last_rebalance (YYYY-MM or YYYY-MM-DD)."""
    if state.get("asof"):
        return pd.Timestamp(state["asof"])
    lr = state.get("last_rebalance")
    if not lr:
        return None
    if len(lr) == 7:
        return pd.Period(lr, "M").to_timestamp(how="end").normalize()
    return pd.Timestamp(lr)


def last_price(adj, t, upto):
    if t not in adj.columns:
        return np.nan
    s = adj[t].loc[:upto].dropna()
    return s.iloc[-1] if len(s) else np.nan


def current_weights(name, state, adj):
    """Weights of the holdings now, as fractions of the whole portfolio
    (positions + cash): output/actual_<name>.json if it is newer than the last
    rebalance, else the stored weights drifted with prices since then.
    Returns (weights, cash, description, growth, base_value): growth = portfolio
    value now / value at the basis date (price effect only, i.e. time-weighted),
    base_value = account value in PLN at the basis date if known, else None."""
    old = state.get("holdings", {})
    cash = state.get("cash_weight", max(0.0, 1.0 - sum(old.values())))
    D = adj.index[-1]
    base = rebalance_date(state)
    actual_path = os.path.join(OUTPUT_DIR, f"actual_{name}.json")
    if os.path.exists(actual_path):
        with open(actual_path, encoding="utf-8") as f:
            act = json.load(f)
        a_date = pd.Timestamp(act["asof"])
        if base is None or a_date >= base:
            w = {(t if t.endswith(".WA") else t + ".WA"): float(v) for t, v in act["weights"].items()}
            c = float(act.get("cash", 0.0))
            tot0 = sum(w.values()) + c
            if a_date < D:  # drift the statement to the latest close too
                w = {t: v * last_price(adj, t, D) / last_price(adj, t, a_date)
                     if last_price(adj, t, a_date) > 0 else v for t, v in w.items()}
            tot = sum(w.values()) + c
            val = act.get("value")
            return ({t: v / tot for t, v in w.items()}, c / tot,
                    f"broker statement {os.path.basename(actual_path)} as of {a_date:%Y-%m-%d}"
                    + (f", drifted with prices to {D:%Y-%m-%d}" if a_date < D else ""),
                    tot / tot0, float(val) if val else None)
    base_value = state.get("account_value")
    if not old:
        return {}, cash, "no holdings", 1.0, base_value
    if CAP_MODE == "spread" or base is None:
        return dict(old), cash, "stored target weights (no drift)", 1.0, base_value
    vals = {}
    for t, w in old.items():
        p0, p1 = last_price(adj, t, base), last_price(adj, t, D)
        vals[t] = w * p1 / p0 if p0 > 0 and p1 > 0 else w
    tot = sum(vals.values()) + cash
    tot0 = sum(old.values()) + cash
    return ({t: v / tot for t, v in vals.items()}, cash / tot,
            f"stored weights drifted with prices from {base:%Y-%m-%d} close to {D:%Y-%m-%d} close",
            tot / tot0 if tot0 > 0 else 1.0, base_value)


def cap_weights(weights):
    """Cap each weight at MAX_WEIGHT (relative to total) and spread the excess
    over the positions that still have room (pre-2026-10 behaviour, CAP_MODE="spread")."""
    tot = sum(weights.values())
    if tot <= 0:
        return weights
    rel = {t: v / tot for t, v in weights.items()}
    excess = 0.0
    for t in rel:
        if rel[t] > MAX_WEIGHT + 1e-9:
            excess += rel[t] - MAX_WEIGHT
            rel[t] = MAX_WEIGHT
    room = {t: MAX_WEIGHT - w for t, w in rel.items() if w < MAX_WEIGHT - 1e-9}
    room_tot = sum(room.values())
    if excess > 0 and room_tot > 0:
        add = min(excess, room_tot)
        for t in room:
            rel[t] += add * room[t] / room_tot
    return {t: rel[t] * tot for t in rel}


def pct(x, digits=1):
    return "–" if x is None or pd.isna(x) else f"{x:+.{digits}%}"


def load_corporate_events():
    """Manual list of corporate events (SPEC v10.1 supplement, C4):
    corporate_events.json next to this script, {"events": {"TICKER": {"type":
    "tender_100" | "delisting" | "suspended", "note": "...", "since": "YYYY-MM-DD"}}}.
    tender_100 / delisting: the stock can't be newly bought and a held one is
    sold at the rebalance (or tendered if the subscription ends earlier — human
    decision). suspended: noted in the report only."""
    if not os.path.exists(CORP_EVENTS_FILE):
        return {}
    with open(CORP_EVENTS_FILE, encoding="utf-8") as f:
        ev = json.load(f).get("events", {})
    return {t + ".WA": e for t, e in ev.items() if not t.startswith("_")}


def select(name, cfg, adj, raw, volu, state, ref_capital, data_lines, cw):
    """Run the selection on the given price history against the holdings in
    `state`. cfg: top_n, buffer, paper. cw: output of current_weights().
    Returns (report_lines, new_weights, cash_weight, trades, info)."""
    top_n, buffer_rank = cfg["top_n"], cfg["buffer"]
    D = adj.index[-1]  # latest session in this history
    madj = adj.groupby(adj.index.to_period("M")).last()
    madj_f = madj.ffill()  # explicit pad = pandas 2 default, so results don't depend on the pandas version
    r6 = madj_f.pct_change(6, fill_method=None)
    r12 = madj_f.pct_change(12, fill_method=None)
    # As in SPEC Scripts A/B: ranks are taken across all stocks with data, filters applied after.
    signal = -(r6.rank(axis=1, ascending=False) + r12.rank(axis=1, ascending=False)) / 2.0

    dret = adj.ffill().pct_change(fill_method=None)
    vol252 = dret.rolling(252).std() * np.sqrt(252)
    adv = (raw * volu).rolling(ADV_WINDOW).mean()

    cur_w, cur_cash, basis, growth, base_value = cw
    acct_value = base_value * growth if base_value else None
    liq_capital = max(ref_capital, acct_value or 0.0)  # D2: larger of reference capital and account
    min_adv = (liq_capital / top_n) / (ADV_PCT * ADV_DAYS)
    min_adv_ref = (ref_capital / top_n) / (ADV_PCT * ADV_DAYS)
    value_for_orders = acct_value or ref_capital

    # Trend filter: equal-weight market index vs its SMA.
    mkt = (1 + madj_f.pct_change(fill_method=None).mean(axis=1).fillna(0)).cumprod()
    mkt_sma = mkt.rolling(SMA_MONTHS).mean()
    if mkt_sma.dropna().empty:
        raise SystemExit("History too short for the SMA trend filter.")
    m = madj.index[-1]
    exposure = 1.0 if mkt.loc[m] >= mkt_sma.loc[m] else 0.0

    s = signal.loc[m].dropna()
    px = raw.loc[D]
    events = load_corporate_events()

    def reasons(t, min_adv_used):
        out = []
        if madj[t].loc[:m].count() < MIN_HISTORY_M:
            out.append(f"history < {MIN_HISTORY_M}m")
        if not px.get(t, 0) >= MIN_PRICE:
            out.append(f"price < {MIN_PRICE:g} zł")
        if not adv[t].get(D, 0) >= min_adv_used:
            out.append("ADV below limit")
        v = vol252[t].get(D, np.nan)
        if pd.isna(v):
            if VOL_NAN_REJECT:
                out.append("volatility unknown")
        elif v > VOL_MAX:
            out.append(f"volatility {v:.0%} > {VOL_MAX:.0%}")
        if ABS_MOMENTUM and not (r6.loc[m].get(t, -1) > 0 and r12.loc[m].get(t, -1) > 0):
            out.append("R6 or R12 <= 0")
        if events.get(t, {}).get("type") in ("tender_100", "delisting"):
            out.append(f"C4: {events[t]['type']} ({events[t].get('note', '')})")
        return out

    why = {t: reasons(t, min_adv) for t in s.index}
    valid = [t for t in s.index if not why[t]]

    held = list(cur_w)
    new_port, ranks, skip = [], {}, {}
    ranking = s[valid].sort_values(ascending=False) if valid else pd.Series(dtype=float)
    if exposure > 0 and valid:
        ranks = {t: i + 1 for i, t in enumerate(ranking.index)}
        new_port = [t for t in held if ranks.get(t, 10**9) <= buffer_rank]
        per_sector = {}
        for t in new_port:
            per_sector[sector(t)] = per_sector.get(sector(t), 0) + 1
        for t in ranking.index:
            if len(new_port) >= top_n:
                break
            if t in new_port:
                continue
            if sector(t) is None:
                skip[t] = "skipped: no SPEC sector (add to sectors_spec.json)"
                continue
            if per_sector.get(sector(t), 0) >= MAX_PER_SECTOR:
                skip[t] = f"skipped: sector limit ({sector(t)} {MAX_PER_SECTOR}/{MAX_PER_SECTOR})"
                continue
            new_port.append(t)
            per_sector[sector(t)] = per_sector.get(sector(t), 0) + 1

    sells = [t for t in held if t not in new_port]
    buys = [t for t in new_port if t not in held]
    keepers = [t for t in new_port if t in held]

    trims = {}
    if CAP_MODE == "spread":
        old_w = state.get("holdings", {})
        if not held:
            new_w = {t: exposure / top_n for t in new_port}
        else:
            new_w = {t: old_w[t] for t in keepers}
            freed = sum(old_w[t] for t in sells)
            for t in buys:
                new_w[t] = freed / len(buys) if freed > 0 else exposure / top_n
        new_w = cap_weights(new_w)
    else:  # "cash": Script A semantics on current (drifted) weights
        if not new_port:
            new_w = {}
        elif not held:
            new_w = {t: exposure / top_n for t in new_port}
        else:
            new_w = {t: cur_w[t] for t in keepers}
            freed = sum(cur_w[t] for t in sells)
            if buys:
                per = freed / len(buys) if freed > 0 else min(exposure / top_n, cur_cash / len(buys))
                for t in buys:
                    new_w[t] = per
        for t, w in list(new_w.items()):
            if w > MAX_WEIGHT + 1e-9:
                trims[t] = (w, MAX_WEIGHT)
                new_w[t] = MAX_WEIGHT
    cash_w = max(0.0, 1.0 - sum(new_w.values()))

    trades = ([("SELL", t, cur_w.get(t, 0), 0.0) for t in sells]
              + [("BUY", t, 0.0, new_w.get(t, 0)) for t in buys]
              + [("TRIM", t, a, b) for t, (a, b) in trims.items()])

    period_status = ("PAPER — not for execution" if cfg["paper"] else
                     ("OFFICIAL forward-test" if cfg.get("official") else "PILOT (before official forward-test)"))
    lines = [f"Generated: {pd.Timestamp.now():%Y-%m-%d %H:%M}",
             f"Prices as of: {D:%Y-%m-%d}",
             f"Status: {period_status}",
             f"Parameters: N={top_n}, buffer={buffer_rank}, cap {MAX_WEIGHT:.0%}, "
             f"{MAX_PER_SECTOR}/sector, vol <= {VOL_MAX:.0%}",
             f"Trend filter: index {'ABOVE' if exposure else 'BELOW'} SMA{SMA_MONTHS} "
             f"-> exposure {exposure:.0%}",
             f"Reference capital: {ref_capital:,.0f} PLN | account value (est.): "
             + (f"{acct_value:,.0f} PLN" if acct_value else "unknown")
             + f" | liquidity capital used: {liq_capital:,.0f} PLN -> required ADV per stock: "
             f"{min_adv:,.0f} PLN/session",
             f"Implementation: CAP_MODE={CAP_MODE}, SECTOR_SOURCE={SECTOR_SOURCE}, "
             f"VOL_NAN_REJECT={VOL_NAN_REJECT}",
             f"Current weights basis: {basis}", ""]
    lines += ["## Data check", ""] + data_lines + [""]
    if SECTOR_SOURCE == "spec" and not SPEC_SECTORS_INFO["approved"]:
        used = sorted({short(t) for t in list(new_port) + list(ranking.index[:RANKING_ROWS])
                       if short(t) in SPEC_SECTORS_INFO["proposed"]})
        lines += [f"**WARNING:** sectors_spec.json not approved; proposed sector mappings in use for: "
                  f"{', '.join(used) or '(none in portfolio/top ranks)'}", ""]

    lines += ["## Target portfolio", ""]
    if not new_port:
        lines.append("**NO POSITIONS — 100% CASH**")
    for t in new_port:
        lines.append(f"- **{short(t)}** — weight {new_w.get(t, 0):.1%}, rank {ranks.get(t, '?')}, "
                     f"sector: {sector_label(t)}, {'held' if t in held else 'NEW'}")
    lines.append(f"- cash — {cash_w:.1%}")

    lines += ["", "## Current weights (before trades)", "",
              "| Ticker | weight at last rebalance | current weight | target weight |",
              "|---|---|---|---|"]
    for t in held:
        lines.append(f"| {short(t)} | {state.get('holdings', {}).get(t, np.nan):.1%} | "
                     f"{cur_w[t]:.1%} | {new_w.get(t, 0):.1%} |")
    lines.append(f"| cash | {state.get('cash_weight', 0):.1%} | {cur_cash:.1%} | {cash_w:.1%} |")

    lines += ["", "## Trades (next session open, limit orders)", ""]
    for act, t, a, b in trades:
        note = ""
        if act == "SELL" and events.get(t, {}).get("type") in ("tender_100", "delisting"):
            note = f" — C4 {events[t]['type']}: sell at the rebalance or tender if the subscription ends earlier"
        elif act == "TRIM":
            note = f", excess to cash; cap {MAX_WEIGHT:.0%}"
        lines.append(f"- {act} {short(t)} (weight {a:.1%} -> {b:.1%}{note})")
    if not trades:
        lines.append("(no changes vs. current holdings)")
    susp = [t for t in new_port if events.get(t, {}).get("type") == "suspended"]
    if susp:
        lines += ["", "**C4 — trading suspended (value and document; cannot trade):** "
                  + ", ".join(f"{short(t)} ({events[t].get('note', '')})" for t in susp)]

    # B2: sector weight alarm (report only)
    alarm_level = 1.2 * MAX_PER_SECTOR / top_n
    sec_w = {}
    for t, w in new_w.items():
        sec_w[sector(t) or "NO SPEC SECTOR"] = sec_w.get(sector(t) or "NO SPEC SECTOR", 0) + w
    lines += ["", "## Sector weights (alarm, report only)", ""]
    lines += [f"- {k}: {v:.1%}" + (f" — **SECTOR ALARM** (> {alarm_level:.0%})" if v > alarm_level else "")
              for k, v in sorted(sec_w.items(), key=lambda kv: -kv[1])] or ["(none)"]

    # M2: liquidity of positions
    lines += ["", "## Liquidity (sessions to trade the position at "
              f"{ADV_PCT:.0%} of ADV; account value {'est.' if acct_value else 'unknown, using reference capital'})", "",
              "| Ticker | position (PLN) | ADV (PLN) | sessions to exit | sessions if ADV halves |",
              "|---|---|---|---|---|"]
    for t in new_port:
        val = new_w.get(t, 0) * value_for_orders
        a = adv[t].get(D, np.nan)
        sess = val / (ADV_PCT * a) if a and a > 0 else np.nan
        flag = " **> 3**" if sess > ADV_DAYS else ""
        lines.append(f"| {short(t)} | {val:,.0f} | {a:,.0f} | {sess:.2f}{flag} | {2 * sess:.2f} |")
    warnings = [f"- {short(t)}: ADV close to limit ({adv[t].get(D, np.nan):,.0f} PLN), "
                f"spread trades over 2-3 sessions"
                for t in new_port if adv[t].get(D, np.nan) < min_adv * 1.5]
    lines += ["", "Liquidity warnings:"] + (warnings or ["(no positions close to the liquidity limit)"])

    # Liquidity filter at reference vs. account capital (D2 information)
    diff_lines = []
    if acct_value and abs(acct_value - ref_capital) > 1:
        min_adv_acct = (acct_value / top_n) / (ADV_PCT * ADV_DAYS)
        for t in s.sort_values(ascending=False).index[:RANKING_ROWS + 10]:
            a = adv[t].get(D, 0)
            p_ref, p_acct = a >= min_adv_ref, a >= min_adv_acct
            if p_ref != p_acct:
                diff_lines.append(f"- {short(t)}: ADV {a:,.0f} PLN — passes at "
                                  f"{'reference' if p_ref else 'account'} capital only")
    lines += ["", f"## Liquidity filter: reference {ref_capital:,.0f} vs account "
              + (f"{acct_value:,.0f}" if acct_value else "unknown") + " PLN", ""]
    lines += diff_lines or ["(no difference among the strongest stocks)"]

    # Full ranking (A3)
    lines += ["", f"## Ranking — top {RANKING_ROWS} of stocks passing all filters", "",
              f"Signal: MIX 6+12 (average rank of R6 and R12 across all {len(s)} stocks with data; "
              f"filters applied after ranking, as in SPEC Scripts A/B). Rank = position among "
              f"{len(valid)} stocks passing filters. Held stocks stay while rank <= {buffer_rank}.", "",
              "| Rank | Ticker | R6 | R12 | Vol 252d | ADV (PLN m) | Sector | Status |",
              "|---|---|---|---|---|---|---|---|"]

    def rank_row(t, status):
        return (f"| {ranks.get(t, '?')} | {short(t)} | {pct(r6.loc[m].get(t))} | "
                f"{pct(r12.loc[m].get(t))} | {vol252[t].get(D, np.nan):.0%} | "
                f"{adv[t].get(D, np.nan) / 1e6:,.1f} | {sector_label(t)} | {status} |")
    for t in ranking.index[:RANKING_ROWS]:
        if t in new_port:
            status = "held" if t in held else "**NEW**"
        elif t in held:
            status = f"**SELL** (rank > {buffer_rank})"
        else:
            status = skip.get(t, "not selected (portfolio full)")
        lines.append(rank_row(t, status))
    for t in held:
        if t in ranks and ranks[t] > RANKING_ROWS:
            lines.append(rank_row(t, "held" if t in new_port else f"**SELL** (rank > {buffer_rank})"))

    raw_order = s.sort_values(ascending=False)
    rejected = [t for t in raw_order.index[:RANKING_ROWS + 10] if why[t]]
    rejected += [t for t in held if why.get(t) and t not in rejected]
    rejected += [t for t in held if t not in s.index]
    lines += ["", "## Strong stocks rejected by filters (and held stocks failing them)", ""]
    if rejected:
        lines += ["| Signal position | Ticker | R6 | R12 | Vol 252d | Reason |", "|---|---|---|---|---|---|"]
        for t in rejected:
            pos = list(raw_order.index).index(t) + 1 if t in raw_order.index else "–"
            reason = "; ".join(why.get(t, ["no price data / signal"]))
            v = vol252[t].get(D, np.nan) if t in vol252 else np.nan
            lines.append(f"| {pos} | {short(t)}{' (held)' if t in held else ''} | "
                         f"{pct(r6.loc[m].get(t)) if t in r6 else '–'} | "
                         f"{pct(r12.loc[m].get(t)) if t in r12 else '–'} | "
                         f"{'–' if pd.isna(v) else f'{v:.0%}'} | {reason} |")
    else:
        lines.append("(none)")

    counts = {}
    for t in new_port:
        counts[sector(t) or "NO SPEC SECTOR"] = counts.get(sector(t) or "NO SPEC SECTOR", 0) + 1
    lines += ["", "## Sector counts (limit applies per sector)", "",
              ", ".join(f"{k} {v}/{MAX_PER_SECTOR}" for k, v in sorted(counts.items())) or "(none)"]

    if not cfg.get("no_financials"):
        lines += financials_section(new_port, D)

    lines += ["", "---", "",
              "_Educational material, not investment advice. "
              "Requires human review before any action._"]
    info = {"D": D, "acct_value": acct_value, "value_for_orders": value_for_orders,
            "adv": {t: adv[t].get(D, np.nan) for t in set(new_port) | set(held)},
            "px": {t: raw[t].get(D, np.nan) for t in set(new_port) | set(held) if t in raw}}
    return lines, new_w, cash_w, trades, info


def update_monitor(name, state, growth, D, dry_run):
    """M1: drawdown of the real (monthly) portfolio from its peak, on a
    time-weighted basis (price effect only, deposits/withdrawals ignored).
    Thresholds: -25% implementation review, -35% decision review (no trades).
    Returns report lines."""
    nav = state.get("nav_index", 1.0) * growth
    path = os.path.join(OUTPUT_DIR, f"monitor_{name}.json")
    mon = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            mon = json.load(f)
    peak = max(mon.get("peak_nav", nav), nav)
    dd = nav / peak - 1
    level = ("DECISION REVIEW (<= -35%)" if dd <= DD_DECISION else
             "IMPLEMENTATION REVIEW (<= -25%)" if dd <= DD_REVIEW else "OK")
    mon.update(date=f"{D:%Y-%m-%d}", nav_index=round(nav, 6), peak_nav=round(peak, 6),
               drawdown=round(dd, 4), status=level,
               note="time-weighted from stored weights/prices; M1 capital protocol, no automatic trades")
    if not dry_run:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(mon, f, indent=2)
    return [f"- drawdown from peak (time-weighted, month-end/run dates): {dd:.1%} — **{level}**"
            if level != "OK" else f"- drawdown from peak (time-weighted, run dates): {dd:.1%} — OK"], nav


def append_log(name, period, cfg, trades, info, state_basis):
    """C3: rebalance log (output/rebalance_log.csv), one row per trade."""
    path = os.path.join(OUTPUT_DIR, "rebalance_log.csv")
    new = not os.path.exists(path)
    import csv
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["generated", "variant", "period", "prices_asof", "status", "action", "ticker",
                        "weight_before", "weight_after", "close_price", "adv_pln",
                        "order_value_pln_est", "order_pct_of_adv", "account_value_est", "weights_basis"])
        status = "paper" if cfg["paper"] else ("official" if cfg.get("official") else "pilot")
        rows = trades or [("NONE", "", 0.0, 0.0)]
        for act, t, a, b in rows:
            val = abs(b - a) * info["value_for_orders"] if t else 0.0
            adv_t = info["adv"].get(t, np.nan) if t else np.nan
            w.writerow([f"{pd.Timestamp.now():%Y-%m-%d %H:%M}", name, period, f"{info['D']:%Y-%m-%d}", status,
                        act, short(t) if t else "", f"{a:.4f}", f"{b:.4f}",
                        f"{info['px'].get(t, np.nan):.4f}" if t else "", f"{adv_t:.0f}" if t else "",
                        f"{val:.0f}", f"{val / adv_t:.4f}" if t and adv_t and adv_t > 0 else "",
                        f"{info['acct_value']:.0f}" if info["acct_value"] else "", state_basis])


def run_strategy(name, period, adj, raw, volu, capital_arg, dry_run=False, expected=None,
                 strict=False, cfg=None, account_value_arg=None):
    """Select for one strategy, then save its report and state (only print the
    report if `dry_run`). `period` labels this rebalance (a date for weekly, a
    month for monthly). `expected` is the session the data should end on; if
    it ends earlier the report is flagged, and with `strict` nothing is saved
    (the run is retried next time)."""
    cfg = cfg or {"top_n": TOP_N, "buffer": BUFFER_RANK, "paper": False}
    state_path = os.path.join(OUTPUT_DIR, f"state_{name}.json")
    state = load_state(state_path)
    if account_value_arg:
        state["account_value"] = account_value_arg
        state["asof"] = state.get("asof") or None
    cw = current_weights(name, state, adj)
    if account_value_arg:  # value given for today: no further drift
        cw = cw[:3] + (1.0, account_value_arg)

    D = adj.index[-1]
    mon_lines = []
    if cfg.get("monitor"):
        mon_lines, nav_now = update_monitor(name, state, cw[3], D, dry_run)

    if state.get("last_rebalance") == period and not dry_run:
        print(f"[i] {name}: already rebalanced for {period}, unchanged.")
        return
    ref_capital = capital_arg or state.get("capital", DEFAULT_CAPITAL)

    cov = adj.loc[D].notna().mean()
    data_lines = [f"- last session in data: {D:%Y-%m-%d} (tickers with a price that day: {cov:.0%})"]
    stale = expected is not None and D < expected
    if expected is not None:
        data_lines.append(f"- expected last session (GPW calendar, approximate): {expected:%Y-%m-%d}"
                          + (" — **DATA STALE**" if stale else " — OK"))
    data_lines += mon_lines
    if stale and strict and not dry_run:
        print(f"[!] {name}: data ends {D:%Y-%m-%d}, expected {expected:%Y-%m-%d}; "
              f"not saving, will retry on the next run.")
        return

    lines, new_w, cash_w, trades, info = select(name, cfg, adj, raw, volu, state, ref_capital,
                                                data_lines, cw)
    tag = " [PAPER]" if cfg["paper"] else ""
    report = "\n".join([f"# {name.capitalize()} rebalance proposal{tag} — {period}", ""] + lines)
    print("\n" + report + "\n")
    if dry_run:
        print(f"[i] {name}: dry run, report and state not saved.")
        return
    report_path = os.path.join(OUTPUT_DIR, f"{name}_{period}.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"[i] Saved report: {report_path}")
    append_log(name, period, cfg, trades, info, cw[2])

    acct = info["acct_value"]
    state.update(last_rebalance=period, asof=f"{D:%Y-%m-%d}", holdings=new_w, capital=ref_capital,
                 cash_weight=cash_w, weights_basis=cw[2],
                 implementation={"CAP_MODE": CAP_MODE, "SECTOR_SOURCE": SECTOR_SOURCE,
                                 "VOL_NAN_REJECT": VOL_NAN_REJECT})
    if acct:
        state["account_value"] = acct
    if cfg.get("monitor"):
        state["nav_index"] = nav_now
    save_state(state_path, state)
    print(f"[i] Saved state: {state_path} (this is a proposal; put the broker statement in "
          f"output/actual_{name}.json if actual trades differed)")


def yahoo_download(tickers, threads):
    return yf.download(tickers, period="3y", interval="1d", auto_adjust=False,
                       progress=False, group_by="column", threads=threads,
                       multi_level_index=True)


def download_prices(tickers):
    """~3y of daily prices as (field, ticker) columns. The bulk download
    sometimes drops random tickers ("possibly delisted"), so those are fetched
    again one at a time."""
    print(f"Downloading {len(tickers)} stocks from Yahoo Finance...")
    data = yahoo_download(tickers, threads=True)
    got = data["Adj Close"].dropna(axis=1, how="all").columns
    missing = [t for t in tickers if t not in got]
    if not missing:
        return data
    print(f"[i] Retrying {len(missing)} tickers one by one: {', '.join(short(t) for t in missing)}")
    parts = [data.drop(columns=missing, level=1, errors="ignore")]
    for t in missing:
        part = yahoo_download([t], threads=False)
        if not part.empty and part["Adj Close"].notna().any().any():
            parts.append(part)
    return pd.concat(parts, axis=1).sort_index()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capital", type=float, default=None)
    ap.add_argument("--dry-run", action="store_true",
                    help="print the proposals without saving reports or state")
    ap.add_argument("--only", choices=["weekly", "monthly", "both"], default="both",
                    help="which variant to run (the 1st-of-month launchd run uses 'monthly')")
    ap.add_argument("--account-value", type=float, default=None,
                    help="current account value in PLN for the monthly (real) variant; "
                         "alternatively put 'value' in output/actual_monthly.json")
    args = ap.parse_args()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    tickers = load_universe()
    load_spec_sectors()
    data = download_prices(tickers)
    # Drop empty tickers and empty sessions (Yahoo often returns a blank latest row).
    adj = data["Adj Close"].dropna(axis=1, how="all").dropna(axis=0, how="all")
    # ...and trailing sessions only a few tickers have (partially published latest day).
    while len(adj) and adj.iloc[-1].notna().mean() < MIN_COVERAGE:
        print(f"[i] Dropping {adj.index[-1]:%Y-%m-%d}: only "
              f"{adj.iloc[-1].notna().mean():.0%} of tickers have a price.")
        adj = adj.iloc[:-1]
    if adj.empty:
        raise SystemExit("No data from Yahoo Finance, aborting.")
    raw = data["Close"].reindex(index=adj.index, columns=adj.columns)
    volu = data["Volume"].reindex(index=adj.index, columns=adj.columns)
    missing = sorted(set(tickers) - set(adj.columns))
    if missing:
        print(f"[!] No data for: {', '.join(short(m) for m in missing)}")

    today = pd.Timestamp.today().normalize()
    if args.only in ("weekly", "both"):
        # D5: the weekly variant is a paper forward-test only
        run_strategy("weekly", f"{adj.index[-1]:%Y-%m-%d}", adj, raw, volu, args.capital,
                     args.dry_run, expected=last_session_on_or_before(today - pd.Timedelta(days=1)),
                     cfg={"top_n": TOP_N, "buffer": BUFFER_RANK, "paper": True})

    if args.only in ("monthly", "both"):
        # Monthly: only complete months, i.e. drop the current (partial) month.
        full = adj.index.to_period("M") < today.to_period("M")
        if not full.any():
            raise SystemExit("No complete month in the data.")
        month = adj.index[full][-1].to_period("M")
        expected = last_session_on_or_before(month.to_timestamp(how="end"))
        run_strategy("monthly", str(month), adj[full], raw[full], volu[full], args.capital,
                     args.dry_run, expected=expected, strict=True,
                     cfg={"top_n": TOP_N, "buffer": BUFFER_RANK, "paper": False, "monitor": True,
                          "official": str(month) >= FORWARD_TEST_START},
                     account_value_arg=args.account_value)
        # B5 / D6: paper variant N=10 / buffer 20 (registered in SPEC for out-of-sample testing)
        if str(month) >= PAPER_N10["start"]:
            run_strategy("monthly_n10", str(month), adj[full], raw[full], volu[full], args.capital,
                         args.dry_run, expected=expected, strict=True, cfg=PAPER_N10)


def write_error_report(message):
    """Leave an error file in the output folder so it also shows up on Drive."""
    path = os.path.join(OUTPUT_DIR, f"ERROR_{pd.Timestamp.now():%Y-%m-%d_%H%M}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# Selection script failed\n\nTime: {pd.Timestamp.now():%Y-%m-%d %H:%M}\n\n"
                f"```\n{message}\n```\n\nState files and reports may not have been updated.\n")
    print(f"[!] Saved error report: {path}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code is None or isinstance(e.code, int):
            raise  # normal exit (e.g. argparse --help or usage error), not a failure
        print(f"[!] Aborted: {e}", file=sys.stderr)
        if "--dry-run" not in sys.argv:
            write_error_report(str(e))
        sys.exit(1)
    except Exception:
        err = traceback.format_exc()
        print(f"[!] FATAL ERROR:\n{err}", file=sys.stderr)
        if "--dry-run" not in sys.argv:
            try:
                write_error_report(err)
            except Exception:
                pass
        sys.exit(1)
