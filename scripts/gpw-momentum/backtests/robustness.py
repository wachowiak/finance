"""
Robustness checks of the Momentum GPW backtest (decisions C1, C2, C5 of the
2026-10 review). Uses the frozen engine from skrypt_a_backtest.py — no strategy
parameter is changed and nothing here may be used to change one (SPEC §13.4).

  C1  Deflated Sharpe ratio (Bailey & Lopez de Prado): the Sharpe ratio a
      strategy would need just to beat the best of N random trials, for
      N = 20 / 40 / 80 tested configurations, and the probability that the
      measured Sharpe is above that bar.
  C2  Rebalance-day sensitivity ("timing luck"): the same strategy with the
      decision moved 1..K sessions before the month end. The spread of results
      shows how much of the headline number is calendar luck. The rebalance
      day itself is NOT changed on this basis.
  C5  Dependence on the best positions: results after removing the 1/3/5/10
      best stock-month contributions, with the same operation applied to the
      equal-weight universe benchmark; block-bootstrap confidence interval of
      the Sharpe ratio.

Usage (quarterly, on your Mac, ~20-40 min because of Yahoo + many engine runs):
  venv/bin/python3 robustness.py                 # downloads data, caches it
  venv/bin/python3 robustness.py --cache prices.pkl --offsets 0,1,2,3,5,8,10,15,20
Writes output/robustness_YYYY-MM-DD.md (uploaded to Drive with the rest of output/).

Educational material, not investment advice.
"""
import argparse
import os
import pickle
from statistics import NormalDist

import numpy as np
import pandas as pd

import skrypt_a_backtest as A

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
N_TRIALS = [20, 40, 80]
EULER = 0.5772156649
ND = NormalDist()


def load(cache):
    if cache and os.path.exists(cache):
        with open(cache, "rb") as f:
            return pickle.load(f)
    data = A.load_daily(A.TICKERS)
    if cache:
        with open(cache, "wb") as f:
            pickle.dump(data, f)
    return data


def stats(mr):
    return A.stats_from_monthly(mr)


# ---------------- C1: deflated Sharpe ----------------
def deflated_sharpe(mr, n_trials):
    """Monthly returns -> (SR0 annualised, DSR probability). The variance of the
    Sharpe ratio across trials is approximated by the estimator variance of
    the measured SR (no record of the individual trials exists) — an assumption
    stated in the report."""
    r = mr.dropna().values
    T = len(r)
    sr = r.mean() / r.std(ddof=1)
    g3 = pd.Series(r).skew()
    g4 = pd.Series(r).kurt() + 3.0
    denom = 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2
    v_sr = denom / (T - 1)
    sr0 = np.sqrt(v_sr) * ((1 - EULER) * ND.inv_cdf(1 - 1 / n_trials)
                           + EULER * ND.inv_cdf(1 - 1 / (n_trials * np.e)))
    dsr = ND.cdf((sr - sr0) * np.sqrt(T - 1) / np.sqrt(denom))
    return sr0 * np.sqrt(12), dsr, sr * np.sqrt(12)


# ---------------- C2: timing luck ----------------
def shifted(df, k):
    """Relabel the index k sessions forward: month boundaries in label space then
    fall k sessions before the true month end, i.e. the engine decides k
    sessions earlier. Rows without a label are dropped."""
    if k == 0:
        return df
    out = df.iloc[:-k].copy()
    out.index = df.index[k:]
    return out


def worst_dd(daily):
    """Peak date, trough date and depth of the deepest daily drawdown."""
    dd = daily / daily.cummax() - 1
    trough = dd.idxmin()
    peak = daily.loc[:trough].idxmax()
    return peak, trough, dd.min()


def timing(adj, raw, adj_open, vol, offsets):
    rows, dds = {}, {}
    for k in offsets:
        res = A.run_engine(shifted(adj, k), shifted(raw, k), shifted(adj_open, k), shifted(vol, k),
                           "open", 0.0, True)
        st = A.stats_from_monthly(res["monthly"], res["daily"])
        name = f"{k} sessions earlier" if k else "month end (SPEC)"
        rows[name] = st
        dds[name] = worst_dd(res["daily"])
        print(f"[C2] offset {k}: CAGR {st['CAGR']:.1%}, Sharpe {st['Sharpe']:.2f}")
    return pd.DataFrame(rows).T, dds


# ---------------- C5: best positions ----------------
def contributions(base):
    """Approximate contribution of each stock-month to the strategy return:
    start-of-month weight x monthly stock return (start weight backed out of
    the recorded end-of-month weight)."""
    mret = base["mret"]
    out = []
    for h in base["history"]:
        d = h["date"]
        if d not in mret.index:
            continue
        for t, w_end in h["weights"].items():
            r = mret.loc[d].get(t, np.nan)
            if pd.isna(r) or r <= -1:
                continue
            w0 = w_end * (1 + h["net"]) / (1 + r)
            out.append((d, t, w0 * r))
    return pd.DataFrame(out, columns=["date", "ticker", "contrib"])


def without_top(mr, contrib, k):
    if k == 0:
        return mr
    top = contrib.nlargest(k, "contrib")
    adj_mr = mr.copy()
    for _, row in top.iterrows():
        if row["date"] in adj_mr.index:
            adj_mr.loc[row["date"]] -= row["contrib"]
    return adj_mr


def universe_series(base):
    mret = base["mret"]
    uni = mret.mean(axis=1).dropna()
    uni = uni[uni.index >= pd.Timestamp(A.START)]
    n = mret.notna().sum(axis=1)
    c = mret.stack().reset_index()
    c.columns = ["date", "ticker", "r"]
    c = c[c["date"] >= pd.Timestamp(A.START)]
    c["contrib"] = c["r"] / c["date"].map(n)
    return uni, c[["date", "ticker", "contrib"]]


def block_bootstrap_sharpe(mr, block=6, n=2000, seed=7):
    r = mr.dropna().values
    rng = np.random.default_rng(seed)
    T = len(r)
    out = []
    for _ in range(n):
        idx = []
        while len(idx) < T:
            s = rng.integers(0, T - block + 1)
            idx.extend(range(s, s + block))
        x = r[np.array(idx[:T])]
        out.append(x.mean() / x.std(ddof=1) * np.sqrt(12))
    return np.percentile(out, [5, 50, 95])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="prices_backtest.pkl")
    ap.add_argument("--offsets", default="0,1,2,3,4,5,7,10,12,15,18,20")
    args = ap.parse_args()
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    adj, raw, adj_open, vol = load(args.cache)
    base = A.run_engine(adj, raw, adj_open, vol, "open", 0.0, True, record=True)
    mr = base["monthly"]
    st = A.stats_from_monthly(mr, base["daily"])
    L = [f"# Robustness of the Momentum GPW backtest — {pd.Timestamp.today():%Y-%m-%d}", "",
         f"Data: {adj.shape[1]} stocks, {adj.index[0]:%Y-%m-%d} – {adj.index[-1]:%Y-%m-%d}. "
         f"Engine: skrypt_a_backtest.py (frozen SPEC v10). Base: CAGR {st['CAGR']:.1%}, "
         f"Sharpe {st['Sharpe']:.2f}, MaxDD daily {st.get('MaxDD (dzienny)', np.nan):.1%}.", "",
         "_Diagnostics only: no strategy parameter may be changed on the basis of this report (SPEC §13.4)._", ""]

    # C1
    L += ["## C1 — Deflated Sharpe ratio", "",
          "Bar = Sharpe ratio expected from the best of N worthless trials; DSR = probability that the "
          "measured Sharpe exceeds it. Assumption: cross-trial Sharpe variance ≈ estimator variance.", "",
          "| Trials N | measured Sharpe | bar (SR0) | Sharpe above bar | DSR |", "|---|---|---|---|---|"]
    for n in N_TRIALS:
        sr0, dsr, sr = deflated_sharpe(mr, n)
        L.append(f"| {n} | {sr:.2f} | {sr0:.2f} | {sr - sr0:.2f} | {dsr:.1%} |")
    lo, med, hi = block_bootstrap_sharpe(mr)
    L += ["", f"Block bootstrap (6-month blocks, 2000 draws) Sharpe: median {med:.2f}, "
          f"90% interval {lo:.2f} – {hi:.2f}.", ""]

    # C2
    offs = [int(x) for x in args.offsets.split(",")]
    tab, dds = timing(adj, raw, adj_open, vol, offs)
    L += ["## C2 — Rebalance-day sensitivity (timing luck)", "",
          "| Decision day | CAGR | Volatility | Sharpe | MaxDD monthly | MaxDD daily |",
          "|---|---|---|---|---|---|"]
    for k, r in tab.iterrows():
        L.append(f"| {k} | {r['CAGR']:.1%} | {r['Zmiennosc']:.1%} | {r['Sharpe']:.2f} | "
                 f"{r['MaxDD (mies.)']:.1%} | {r.get('MaxDD (dzienny)', np.nan):.1%} |")
    L += ["", f"Spread across offsets: CAGR {tab['CAGR'].min():.1%} – {tab['CAGR'].max():.1%}, "
          f"Sharpe {tab['Sharpe'].min():.2f} – {tab['Sharpe'].max():.2f}. "
          "The month-end result is one draw from this distribution.", "",
          f"Median across decision days: CAGR {tab['CAGR'].median():.1%}, Sharpe {tab['Sharpe'].median():.2f}, "
          f"MaxDD daily {tab['MaxDD (dzienny)'].median():.1%} (worst {tab['MaxDD (dzienny)'].min():.1%}).", "",
          "Deepest daily drawdown per decision day (peak → trough):", "",
          "| Decision day | Peak | Trough | Depth |", "|---|---|---|---|"]
    for k, (pk, tr, depth) in dds.items():
        L.append(f"| {k} | {pk:%Y-%m-%d} | {tr:%Y-%m-%d} | {depth:.1%} |")
    n20 = sum(1 for pk, tr, _ in dds.values() if pd.Timestamp("2020-02-01") <= tr <= pd.Timestamp("2020-06-30"))
    L += ["", f"Troughs in Feb–Jun 2020 (COVID): {n20} of {len(dds)} decision days.", ""]

    # C5
    contrib = contributions(base)
    uni, ucontrib = universe_series(base)
    L += ["## C5 — Dependence on the best positions", "",
          "Removing the k best stock-month contributions from the strategy and, symmetrically, from the "
          "equal-weight universe (same survivorship bias on both sides).", "",
          "| k removed | strategy CAGR | strategy Sharpe | universe CAGR | excess CAGR |", "|---|---|---|---|---|"]
    for k in [0, 1, 3, 5, 10]:
        s1 = stats(without_top(mr, contrib, k))
        u1 = stats(without_top(uni, ucontrib, k))
        L.append(f"| {k} | {s1['CAGR']:.1%} | {s1['Sharpe']:.2f} | {u1['CAGR']:.1%} | "
                 f"{s1['CAGR'] - u1['CAGR']:+.1%} |")
    top = contrib.nlargest(10, "contrib")
    L += ["", "Top 10 contributions: " + ", ".join(
        f"{r.ticker.replace('.WA', '')} {r.date:%Y-%m} {r.contrib:+.1%}" for r in top.itertuples()),
        "", "---", "", "_Educational material, not investment advice._"]

    path = os.path.join(OUTPUT_DIR, f"robustness_{pd.Timestamp.today():%Y-%m-%d}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\n[i] Saved {path}")


if __name__ == "__main__":
    main()
