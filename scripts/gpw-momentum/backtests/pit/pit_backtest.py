"""
Point-in-time (PIT) backtest of Momentum GPW — decision A5 / D10 (2026-10).

Removes survivorship bias from the universe: at every decision date only the
stocks that were members of WIG20 / mWIG40 / sWIG80 ON THAT DATE are eligible,
including companies later delisted or taken over. Uses the frozen engine from
../skrypt_a_backtest.py through its `eligible` hook; no strategy parameter is
changed.

Inputs (see PLAN_PIT.md):
  pit/index_membership.csv   ticker,index,date_from,date_to,source  (date_to empty = still member)
  pit/prices/<TICKER>.csv    only for stocks Yahoo does not have (delisted):
                             Date,Open,Close,Adj Close,Volume (daily, PLN)
  pit/pit_config.json        decision thresholds — must be approved BEFORE the first run

Usage (on your Mac, from the scripts folder):
  venv/bin/python3 pit/pit_backtest.py
Writes output/pit_backtest_YYYY-MM-DD.md.

Educational material, not investment advice.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import skrypt_a_backtest as A  # noqa: E402

OUTPUT_DIR = os.path.join(os.path.dirname(HERE), "output")


def load_membership():
    m = pd.read_csv(os.path.join(HERE, "index_membership.csv"), dtype=str)
    m["date_from"] = pd.to_datetime(m["date_from"])
    m["date_to"] = pd.to_datetime(m["date_to"]).fillna(pd.Timestamp("2100-01-01"))
    m["yahoo"] = m["ticker"].str.strip().str.upper() + ".WA"
    bad = m[m["date_from"].isna()]
    if len(bad):
        raise SystemExit(f"index_membership.csv: {len(bad)} rows without date_from "
                         f"(e.g. {', '.join(bad['ticker'].head(10))}). Fill them in before running.")
    return m


MIN_MEMBERS = 130  # WIG20 + mWIG40 + sWIG80 = 140 stocks at every date


def check_complete(mem):
    """The PIT verdict is evaluated once, so an incomplete membership file must never
    produce one. Stops unless every month-end since START has >= MIN_MEMBERS members."""
    short = []
    for p in pd.period_range(pd.Timestamp(A.START), pd.Timestamp.today(), freq="M")[:-1]:
        d = p.to_timestamp(how="end")
        n = ((mem["date_from"] <= d) & (d < mem["date_to"])).groupby(mem["yahoo"]).any().sum()
        if n < MIN_MEMBERS:
            short.append(f"{p} ({n})")
    if short:
        raise SystemExit(f"index_membership.csv is incomplete: fewer than {MIN_MEMBERS} members at "
                         f"{len(short)} month-ends, e.g. {', '.join(short[:8])}. "
                         "Complete the file before the (one-time) run.")


def load_sectors():
    """Script A knows SPEC sectors only for the SPEC list; every other stock falls into
    'inne', so at most 3 historical non-SPEC stocks could be held at once. Add the sectors
    from ../sectors_spec.json (spec + proposed) and pit/sectors_pit.json for tickers Script A
    does not know. SPEC sectors already in Script A are never overridden."""
    added = 0
    for path, keys in [(os.path.join(os.path.dirname(HERE), "sectors_spec.json"), ("spec", "proposed")),
                       (os.path.join(HERE, "sectors_pit.json"), ("sectors",))]:
        if not os.path.exists(path):
            print(f"[!] {path} not found: those stocks count as sector 'inne'")
            continue
        with open(path, encoding="utf-8") as f:
            js = json.load(f)
        for k in keys:
            for t, sec in js.get(k, {}).items():
                y = t.upper() + ".WA"
                if y not in A.SEKTORY:
                    A.SEKTORY[y] = sec
                    added += 1
    print(f"[i] sectors: {added} added to Script A's SPEC map ({len(A.SEKTORY)} total)")


def load_extra_prices(tickers):
    frames = {}
    pdir = os.path.join(HERE, "prices")
    for t in tickers:
        path = os.path.join(pdir, t.replace(".WA", "") + ".csv")
        if os.path.exists(path):
            d = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
            frames[t] = d
    return frames


def main():
    with open(os.path.join(HERE, "pit_config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    if not cfg.get("approved"):
        raise SystemExit("pit_config.json is not approved: set the thresholds and approved=true "
                         "BEFORE the first run (they may not be changed afterwards).")
    load_sectors()
    mem = load_membership()
    check_complete(mem)
    universe = sorted(mem["yahoo"].unique())
    print(f"[i] PIT universe: {len(universe)} tickers ever in the indices")
    adj, raw, adj_open, vol = A.load_daily(universe)
    # a price file in pit/prices/ REPLACES Yahoo for that ticker (needed when Yahoo has a gap,
    # a different company under the same ticker, or no data after a delisting)
    extra = load_extra_prices(universe)
    for t, d in extra.items():
        adj[t] = d["Adj Close"].reindex(adj.index)
        raw[t] = d["Close"].reindex(adj.index)
        adj_open[t] = (d["Open"] * d["Adj Close"] / d["Close"]).reindex(adj.index)
        vol[t] = d["Volume"].reindex(adj.index)
    if extra:
        print(f"[i] price files used: {', '.join(sorted(t.replace('.WA', '') for t in extra))}")
    have = set(adj.columns)

    spans = {t: list(zip(g["date_from"], g["date_to"])) for t, g in mem.groupby("yahoo")}

    def eligible(t, D):
        return any(a <= D < b for a, b in spans.get(t, []))

    # coverage: member stock-months with prices
    months = pd.period_range(pd.Timestamp(A.START), adj.index[-1], freq="M")
    tot = cov = 0
    missing = set()
    for p in months:
        d = p.to_timestamp(how="end")
        for t, sp in spans.items():
            if any(a <= d < b for a, b in sp):
                tot += 1
                if t in have and not np.isnan(adj[t].loc[:d].iloc[-1] if len(adj[t].loc[:d]) else np.nan):
                    cov += 1
                else:
                    missing.add(t)
    coverage = cov / tot if tot else 0.0

    pit = A.run_engine(adj, raw, adj_open, vol, "open", 0.0, True, record=True, eligible=eligible)
    st = A.stats_from_monthly(pit["monthly"], pit["daily"])
    mret = pit["mret"]
    elig_m = pd.DataFrame({t: [eligible(t, d) for d in mret.index] for t in mret.columns}, index=mret.index)
    uni = mret.where(elig_m.shift(1, fill_value=False)).mean(axis=1).dropna()
    uni = uni[uni.index >= pd.Timestamp(A.START)]
    su = A.stats_from_monthly(uni)
    premium = st["CAGR"] - su["CAGR"]

    if coverage < cfg["min_coverage"]:
        verdict = "INCONCLUSIVE"
    elif premium >= cfg["premium_confirmed"]:
        verdict = "CONFIRMED"
    elif premium < cfg["premium_rejected"]:
        verdict = "REJECTED"
    else:
        verdict = "INCONCLUSIVE"

    L = [f"# Point-in-time backtest — {pd.Timestamp.today():%Y-%m-%d}", "",
         f"Universe: {len(universe)} tickers ever in WIG20/mWIG40/sWIG80; price coverage of member "
         f"stock-months: {coverage:.1%} (min {cfg['min_coverage']:.0%}).",
         f"Missing prices for: {', '.join(sorted(m.replace('.WA', '') for m in missing)) or 'none'}", "",
         "| | CAGR | Volatility | Sharpe | MaxDD monthly | MaxDD daily |", "|---|---|---|---|---|---|",
         f"| Strategy (PIT) | {st['CAGR']:.1%} | {st['Zmiennosc']:.1%} | {st['Sharpe']:.2f} | "
         f"{st['MaxDD (mies.)']:.1%} | {st.get('MaxDD (dzienny)', np.nan):.1%} |",
         f"| Equal-weight universe (PIT) | {su['CAGR']:.1%} | {su['Zmiennosc']:.1%} | {su['Sharpe']:.2f} | "
         f"{su['MaxDD (mies.)']:.1%} | – |", "",
         f"Premium over the PIT universe: **{premium:+.1%}** "
         f"(thresholds: confirmed >= {cfg['premium_confirmed']:.0%}, rejected < {cfg['premium_rejected']:.0%}).", "",
         f"## Verdict (thresholds approved before the run): **{verdict}**", "",
         cfg["decisions"][verdict], "",
         "Compare with SPEC §10 (current-composition backtest: CAGR 29%, Sharpe 1.63): the difference "
         "is the measured survivorship bias.", "", "---", "", "_Educational material, not investment advice._"]
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, f"pit_backtest_{pd.Timestamp.today():%Y-%m-%d}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
