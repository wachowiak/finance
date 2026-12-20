# -*- coding: utf-8 -*-
"""
SKRYPT A — Backtest strategii Momentum GPW (specyfikacja zamrozona v8.1/v9)
============================================================================
Wykonanie: sygnal z zamkniecia ostatniej sesji miesiaca -> transakcja po
OTWARCIU pierwszej sesji nastepnego miesiaca. Wycena portfela DZIENNA.
Pelna ksiegowosc podatkowa (partie, zyski-straty, przenoszenie strat).
Wymagania: pip install pandas numpy yfinance
Uruchomienie: python skrypt_a_backtest.py

Plik odtworzony 1:1 z SPEC v10 (sekcja 8), 2026-10. Jedyna zmiana: opcjonalny
argument `eligible` w run_engine (domyslnie None = zachowanie bez zmian), uzywany
wylacznie przez pit_backtest.py. robustness.py importuje ten modul.
"""
import numpy as np
import pandas as pd
import yfinance as yf
# ---------------- PARAMETRY (SPECYFIKACJA ZAMROZONA — NIE ZMIENIAC) ----------------
TOP_N = 8
BUFFER_RANK = 15
COMMISSION = 0.0039
START = "2015-01-01"
MIN_HISTORY_M = 13
SMA_MONTHS = 10
MAX_WEIGHT = 0.20
VOL_MAX = 0.70
MIN_PRICE = 2.0
ABS_MOMENTUM = True
MAX_PER_SECTOR = 3
CAPITAL = 500_000
ADV_PCT = 0.05
ADV_DAYS = 3
ADV_WINDOW = 63
CASH_HAIRCUT = 0.005
EXTRA_COSTS = [0.0, 0.005, 0.01, 0.02]
NBP_RATES = [
    ("2014-10", 2.00), ("2015-03", 1.50), ("2020-03", 1.00), ("2020-04", 0.50),
    ("2020-05", 0.10), ("2021-10", 0.50), ("2021-11", 1.25), ("2021-12", 1.75),
    ("2022-01", 2.25), ("2022-02", 2.75), ("2022-03", 3.50), ("2022-04", 4.50),
    ("2022-05", 5.25), ("2022-06", 6.00), ("2022-07", 6.50), ("2022-09", 6.75),
    ("2023-09", 6.00), ("2023-10", 5.75), ("2025-05", 5.25), ("2025-07", 5.00),
    ("2025-09", 4.75), ("2025-11", 4.25),
    # UWAGA: uzupelniaj kolejne zmiany stopy NBP tutaj przy kazdej aktualizacji.
]
BENCHMARKS = {"Beta ETF WIG20TR": "ETFBW20TR.WA",
              "Beta ETF mWIG40TR": "ETFBM40TR.WA",
              "Beta ETF sWIG80TR": "ETFBS80TR.WA"}
WIG20 = ["ALE", "ACP", "BDX", "CDR", "CPS", "DNP", "JSW", "KGH", "KTY", "LPP",
         "MBK", "OPL", "PCO", "PEO", "PGE", "PKN", "PKO", "PZU", "SPL", "ZAB"]
MWIG40 = ["11B", "ABE", "AMC", "ASB", "1AT", "BFT", "BHW", "BNP", "CCC", "CIG",
          "CMR", "DAT", "DOM", "EAT", "ENA", "EUR", "GPW", "ING", "KRU", "MAB",
          "MBR", "MIL", "NEU", "PEP", "PKP", "RVU", "SNT", "TPE", "TEN", "WPL", "XTB"]
SWIG80 = ["ELT", "AGO", "AMB", "APT", "AST", "BIO", "BRS", "BOS", "CMP", "DCR",
          "ECH", "ERB", "FTE", "KGN", "MCI", "MNC", "MSZ", "SNK", "SKA", "STX",
          "STP", "SGN", "VRG", "WWL", "OPN", "ABS", "WLT", "UNI", "SEL", "QRS",
          "ATR", "BMC", "COG", "LWB", "ATC", "FRO", "VOT", "IMC", "BLO", "TOA",
          "MDG", "UNT", "ZEP", "TAR", "MLG", "MRC", "PCR", "TOR", "VGO", "WTN",
          "ENT", "ARH", "CLN", "PLW", "SCP", "CRJ", "ICE", "SLV", "DAD", "ANR",
          "HUG", "CTX", "OND", "BCX", "GRX", "SCW"]
TICKERS = sorted({t + ".WA" for t in WIG20 + MWIG40 + SWIG80})
SEKTORY = {}

def _sek(nazwa, lst):
    for t in lst:
        SEKTORY[t + ".WA"] = nazwa
_sek("banki/finanse", ["PKO", "PEO", "MBK", "MIL", "ING", "BHW", "BNP", "BOS",
                       "XTB", "GPW", "KRU", "QRS", "MCI", "VOT", "PZU"])
_sek("energetyka",    ["PGE", "TPE", "ENA", "ZEP", "KGN", "PEP", "MBR"])
_sek("paliwa",        ["PKN", "UNT"])
_sek("surowce",       ["KGH", "JSW", "LWB", "BMC", "GRX"])
_sek("gaming",        ["CDR", "11B", "CIG", "TEN", "PLW", "CRJ", "BLO", "HUG"])
_sek("technologie",   ["ACP", "CMP", "DAT", "SGN", "ABS", "WPL", "ALE", "ASB", "ABE"])
_sek("telekom/media", ["OPL", "CPS", "AGO"])
_sek("konsument",     ["LPP", "DNP", "ZAB", "PCO", "EUR", "EAT", "OPN", "DAD",
                       "ANR", "WTN", "VRG", "AMB", "WWL", "TAR", "AST", "IMC", "BFT"])
_sek("budownictwo/nieruch.", ["BDX", "DOM", "1AT", "ARH", "ECH", "MLG", "ERB",
                              "UNI", "TOR", "MSZ", "OND", "ATR", "ELT"])
_sek("przemysl",      ["KTY", "AMC", "WLT", "FTE", "SNK", "STP", "COG", "BRS",
                       "APT", "FRO", "TOA", "SEL", "SKA", "PCR", "MNC", "VGO",
                       "SCW", "DCR", "ATC", "STX"])
_sek("zdrowie/biotech", ["NEU", "MAB", "RVU", "CLN", "SLV", "BCX", "ICE", "MDG",
                         "CTX", "BIO", "SCP", "MRC", "SNT"])
_sek("transport",     ["PKP", "ENT"])
sector = lambda t: SEKTORY.get(t, "inne")

def mix_6_12(p):
    r6 = p.pct_change(6).rank(axis=1, ascending=False)
    r12 = p.pct_change(12).rank(axis=1, ascending=False)
    return -(r6 + r12) / 2.0

# Data-only fix (2026-10): renamed tickers are downloaded under the current Yahoo
# symbol and relabelled back to the SPEC name, so sectors and lists stay unchanged.
# This is not a strategy parameter (SPEC §13.4 untouched).
YAHOO_ALIASES = {"CCC.WA": "MDV.WA",   # CCC -> Modivo (MDV)
                 "SPL.WA": "EBP.WA"}   # Santander Bank Polska -> Erste Bank Polska (EBP)
DELISTED = {"CMR.WA": "Comarch, wycofany z obrotu (2024/25) - tylko przez pit/prices/CMR.csv"}

def load_daily(tickers):
    tickers = list(tickers)
    alias = {a: t for t, a in YAHOO_ALIASES.items() if t in tickers and a not in tickers}
    dl = [YAHOO_ALIASES.get(t, t) if YAHOO_ALIASES.get(t) in alias else t for t in tickers]
    dl = [t for t in dl if t not in DELISTED]
    print(f"Pobieram DZIENNE dane {len(dl)} spolek (to potrwa)...")
    if alias:
        print("[i] Aliasy: " + ", ".join(f"{t.replace('.WA','')} <- {a.replace('.WA','')}"
                                         for a, t in alias.items()))
    data = yf.download(dl, start="2013-06-01", interval="1d",
                       auto_adjust=False, progress=True, group_by="column",
                       threads=True)
    if alias:
        data = data.rename(columns=alias, level=1)
    for t in tickers:
        if t in DELISTED:
            print(f"[i] Pominieto {t.replace('.WA','')}: {DELISTED[t]}")
    adj = data["Adj Close"].dropna(axis=1, how="all")
    raw = data["Close"].reindex(columns=adj.columns)
    opn = data["Open"].reindex(columns=adj.columns)
    volu = data["Volume"].reindex(columns=adj.columns)
    factor = adj / raw
    adj_open = opn * factor
    missing = sorted(set(tickers) - set(adj.columns) - set(DELISTED))
    if missing:
        print(f"[!] Brak danych: {', '.join(m.replace('.WA','') for m in missing)}")
    now_p = pd.Timestamp.today().to_period("M")
    keep = adj.index.to_period("M") < now_p
    return (adj[keep], raw[keep], adj_open[keep], volu[keep])

def cash_daily_series(index):
    rates = pd.Series({pd.Period(d, "M"): r / 100.0 for d, r in NBP_RATES}).sort_index()
    per = index.to_period("M")
    ann = np.array([max(rates[rates.index <= p].iloc[-1] - CASH_HAIRCUT, 0.0)
                    if (rates.index <= p).any() else 0.0 for p in per])
    return pd.Series((1 + ann) ** (1 / 252) - 1, index=index)

def stats_from_monthly(mr, daily_total=None):
    mr = mr.dropna()
    years = len(mr) / 12.0
    eq = (1 + mr).cumprod()
    v = mr.std() * np.sqrt(12)
    out = {"CAGR": eq.iloc[-1] ** (1 / years) - 1, "Zmiennosc": v,
           "Sharpe": (mr.mean() * 12) / v if v > 0 else np.nan,
           "MaxDD (mies.)": (eq / eq.cummax() - 1).min()}
    if daily_total is not None:
        dd = (daily_total / daily_total.cummax() - 1).min()
        out["MaxDD (dzienny)"] = dd
    return out

def after_tax_cagr_from_daily(dt, tax_by_year):
    at = dt.copy()
    for y, tax in tax_by_year.items():
        cutoff = at.index[at.index.year > y]
        if len(cutoff) and tax > 0:
            ref = at[at.index.year <= y].iloc[-1]
            at.loc[at.index.year > y] *= max(1 - tax / ref, 0)
    yrs = (at.index[-1] - at.index[0]).days / 365.25
    return (at.iloc[-1] / at.iloc[0]) ** (1 / yrs) - 1

def apply_cap_rel(rel, cap):
    trims = {}
    for t in list(rel):
        if rel[t] > cap + 1e-9:
            trims[t] = rel[t] - cap
            rel[t] = cap
    excess = sum(trims.values())
    under = {t: cap - rel[t] for t in rel if rel[t] < cap - 1e-9}
    room = sum(under.values())
    if excess > 0 and room > 0:
        add = min(excess, room)
        for t in under:
            rel[t] += add * under[t] / room
    return rel, trims

def run_engine(adj, raw, adj_open, volume, exec_mode="open", extra_cost=0.0,
               trend_on=True, record=False, eligible=None):
    # eligible: optional callable (ticker, decision_date) -> bool, used ONLY by the
    # point-in-time backtest (pit_backtest.py) to restrict the universe to the index
    # members at each decision date. Default None = frozen SPEC behaviour, unchanged.
    days = adj.index
    per = days.to_period("M")
    months = per.unique().sort_values()
    last_day = {p: days[per == p][-1] for p in months}
    first_day = {p: days[per == p][0] for p in months}
    madj = adj.groupby(per).last()
    madj.index = madj.index.to_timestamp("M")
    mret = madj.pct_change()
    r6 = madj.pct_change(6)
    r12 = madj.pct_change(12)
    sig = mix_6_12(madj)
    mkt_idx = (1 + mret.mean(axis=1).fillna(0)).cumprod()
    mkt_sma = mkt_idx.rolling(SMA_MONTHS).mean()
    dret = adj.pct_change()
    vol252 = dret.rolling(252).std() * np.sqrt(252)
    advv = (raw * volume).rolling(ADV_WINDOW).mean()
    min_adv_needed = (CAPITAL / TOP_N) / (ADV_PCT * ADV_DAYS)
    cash_d = cash_daily_series(days)
    start_p = pd.Timestamp(START).to_period("M")
    mlist = [p for p in months if p >= start_p and p < months[-1]]
    pos, basis, cash = {}, {}, 1.0
    cost_rate = COMMISSION + extra_cost
    daily_total, dt_index = [], []
    monthly_rets, expo, swaps = [], [], []
    n_buys = n_sells = n_tax_ev = 0
    realized_by_year, history = {}, []
    min_adv_port = np.inf
    for p in mlist:
        D = last_day[p]
        p1 = p + 1
        d1 = first_day[p1]
        mdate = madj.index[months.get_loc(p)]
        total0 = sum(pos.values()) + cash
        E = 1.0
        if trend_on:
            E = 1.0 if mkt_idx.loc[mdate] >= mkt_sma.loc[mdate] else 0.0
        s = sig.loc[mdate].dropna()
        valid = [t for t in s.index
                 if (eligible is None or eligible(t, D))
                 and madj[t].loc[:mdate].count() >= MIN_HISTORY_M
                 and not np.isnan(adj[t].get(d1, np.nan))
                 and raw[t].get(D, 0) >= MIN_PRICE
                 and advv[t].get(D, 0) >= min_adv_needed
                 and not vol252[t].get(D, np.nan) > VOL_MAX
                 and (not ABS_MOMENTUM or (r6.loc[mdate].get(t, -1) > 0
                                           and r12.loc[mdate].get(t, -1) > 0))]
        held = list(pos)
        if E > 0 and valid:
            ranking = s[valid].sort_values(ascending=False)
            ranks = {t: r + 1 for r, t in enumerate(ranking.index)}
            keep = [t for t in held if ranks.get(t, 10**9) <= BUFFER_RANK]
            new_port, sc = list(keep), {}
            for t in new_port:
                sc[sector(t)] = sc.get(sector(t), 0) + 1
            for t in ranking.index:
                if len(new_port) >= TOP_N:
                    break
                if t in new_port or sc.get(sector(t), 0) >= MAX_PER_SECTOR:
                    continue
                new_port.append(t)
                sc[sector(t)] = sc.get(sector(t), 0) + 1
        else:
            new_port = []
        sells = [t for t in held if t not in new_port]
        buys = [t for t in new_port if t not in held]
        def px_exec(t):
            if exec_mode == "open":
                v = adj_open[t].get(d1, np.nan)
                return v if not np.isnan(v) and v > 0 else adj[t].loc[D]
            return adj[t].loc[D]
        pool = 0.0
        for t in sells:
            v_exec = pos.pop(t) * (px_exec(t) / adj[t].loc[D])
            proceeds = v_exec * (1 - cost_rate)
            pnl = proceeds - basis.pop(t)
            realized_by_year[d1.year] = realized_by_year.get(d1.year, 0) + pnl
            pool += proceeds
            n_sells += 1
            n_tax_ev += 1
        cash += pool if not buys else 0.0
        swaps.append(len(sells) if held else 0)
        if buys:
            from_pool = bool(held) and pool > 0
            per_gross = (pool / len(buys)) if from_pool else total0 * E / TOP_N
            for t in buys:
                spend = per_gross if from_pool else min(per_gross, max(cash, 0.0))
                if not from_pool:
                    cash -= spend
                inv = spend * (1 - cost_rate)
                pos[t] = inv * (adj[t].loc[d1] / px_exec(t))
                basis[t] = spend
                n_buys += 1
            pool = 0.0
        for t in [x for x in pos if x not in buys]:
            pos[t] *= adj[t].loc[d1] / adj[t].loc[D]
        tot_now = sum(pos.values()) + cash
        for t in list(pos):
            wgt = pos[t] / tot_now
            if wgt > MAX_WEIGHT + 1e-9:
                cut_frac = 1 - (MAX_WEIGHT * tot_now) / pos[t]
                sold_val = pos[t] * cut_frac
                proceeds = sold_val * (1 - cost_rate)
                pnl = proceeds - basis[t] * cut_frac
                realized_by_year[d1.year] = realized_by_year.get(d1.year, 0) + pnl
                basis[t] *= (1 - cut_frac)
                pos[t] -= sold_val
                cash += proceeds
                n_sells += 1
                n_tax_ev += 1
        cash *= (1 + cash_d.loc[d1])
        dt_index.append(d1)
        daily_total.append(sum(pos.values()) + cash)
        rest = days[(per == p1) & (days > d1)]
        for d in rest:
            for t in list(pos):
                r = dret[t].get(d, np.nan)
                if not np.isnan(r):
                    pos[t] *= (1 + r)
            cash *= (1 + cash_d.loc[d])
            dt_index.append(d)
            daily_total.append(sum(pos.values()) + cash)
        tot1 = sum(pos.values()) + cash
        monthly_rets.append(tot1 / total0 - 1)
        expo.append(sum(pos.values()) / tot1)
        if record:
            if pos:
                min_adv_port = min(min_adv_port,
                                   min(advv[t].get(D, np.inf) for t in pos))
            history.append({"date": madj.index[months.get_loc(p1)],
                            "E": sum(pos.values()) / tot1,
                            "weights": {t: pos[t] / tot1 for t in pos},
                            "net": tot1 / total0 - 1})
    dt = pd.Series(daily_total, index=pd.DatetimeIndex(dt_index))
    mr = pd.Series(monthly_rets, index=[madj.index[months.get_loc(p + 1)] for p in mlist])
    loss_carry, tax_by_year = 0.0, {}
    for y in sorted(realized_by_year):
        net = realized_by_year[y]
        if net > 0:
            use = min(net, loss_carry)
            tax_by_year[y] = 0.19 * (net - use)
            loss_carry -= use
        else:
            loss_carry += -net
            tax_by_year[y] = 0.0
    years = len(mr) / 12.0
    return {"monthly": mr, "daily": dt, "stats": stats_from_monthly(mr, dt),
            "Wymiany/rok": np.mean(swaps) * 12,
            "Transakcje/rok": (n_buys + n_sells) / years,
            "Zdarz. podatkowe/rok": n_tax_ev / years,
            "Sr. ekspozycja": np.mean(expo), "tax_by_year": tax_by_year,
            "history": history, "held": list(pos), "min_adv_port": min_adv_port,
            "mret": mret, "min_adv_needed": min_adv_needed}

if __name__ == "__main__":
    adj, raw, adj_open, volume = load_daily(TICKERS)
    print(f"\nDane: {adj.shape[1]} spolek, {adj.index[0]:%Y-%m-%d} -> {adj.index[-1]:%Y-%m-%d}\n")
    pd.set_option("display.float_format", lambda x: f"{x:,.2f}")
    base = run_engine(adj, raw, adj_open, volume, "open", 0.0, True, record=True)
    old = run_engine(adj, raw, adj_open, volume, "close", 0.0, True)
    print("=" * 100 + "\n1. WYNIK BAZOWY (OPEN t+1 vs stare CLOSE t)\n" + "=" * 100)
    def full_row(r):
        d = dict(r["stats"])
        d.update({k: r[k] for k in ["Wymiany/rok", "Transakcje/rok",
                                    "Zdarz. podatkowe/rok", "Sr. ekspozycja"]})
        return d
    print(pd.DataFrame({"OPEN t+1 (poprawne)": full_row(base),
                        "CLOSE t (stare)": full_row(old)}).T.to_string())
    crow = {}
    for ec in EXTRA_COSTS:
        r = base if ec == 0 else run_engine(adj, raw, adj_open, volume, "open", ec, True)
        crow[f"koszt dodatkowy {ec:.1%}"] = r["stats"]
    print("\n" + "=" * 100 + "\n2. WRAZLIWOSC NA KOSZT WYKONANIA\n" + "=" * 100)
    print(pd.DataFrame(crow).T.to_string())
    sel_only = run_engine(adj, raw, adj_open, volume, "open", 0.0, trend_on=False)
    mret, mkt_idx = base["mret"], (1 + base["mret"].mean(axis=1).fillna(0)).cumprod()
    mkt_sma = mkt_idx.rolling(SMA_MONTHS).mean()
    cash_m = ((1 + cash_daily_series(adj.index)).groupby(adj.index.to_period("M")).prod() - 1)
    cash_m.index = cash_m.index.to_timestamp("M")
    uni = mret.mean(axis=1).dropna()
    uni = uni[uni.index >= pd.Timestamp(START)]
    trend_only = pd.Series([uni.loc[d] if mkt_idx.shift(1).loc[d] >= mkt_sma.shift(1).loc[d]
                            else cash_m.loc[d] for d in uni.index], index=uni.index)
    print("\n" + "=" * 100 + "\n3. DEKOMPOZYCJA ZRODEL WYNIKU\n" + "=" * 100)
    print(pd.DataFrame({
        "Uniwersum B&H": stats_from_monthly(uni),
        "Sam filtr trendu": stats_from_monthly(trend_only),
        "Sama selekcja (bez filtra)": stats_from_monthly(sel_only["monthly"], sel_only["daily"]),
        "Pelna strategia": stats_from_monthly(base["monthly"], base["daily"]),
    }).T.to_string())
    print("\n" + "=" * 100 + "\n4. PODATEK\n" + "=" * 100)
    print(f"  CAGR brutto/IKE:  {stats_from_monthly(base['monthly'])['CAGR']:.2%}")
    print(f"  CAGR netto:       {after_tax_cagr_from_daily(base['daily'], base['tax_by_year']):.2%}")
    print("\n" + "=" * 100 + "\n5. OSTATNIE 12 MIESIECY / SKLAD / POJEMNOSC\n" + "=" * 100)
    for h in base["history"][-12:]:
        skl = ", ".join(f"{t.replace('.WA','')} {w:.0%}" for t, w in h["weights"].items()) or "GOTOWKA"
        print(f"{h['date']:%Y-%m} [E={h['E']:.0%}] {skl}  || {h['net']:+.2%}")
    if np.isfinite(base["min_adv_port"]):
        cap_est = base["min_adv_port"] * ADV_PCT * ADV_DAYS * TOP_N
        print(f"\nPojemnosc (przy {ADV_PCT:.0%} ADV x {ADV_DAYS} sesje): ~{cap_est/1e6:.1f} mln zl")
    print("\nOtwarte: survivorship bias, test out-of-sample. Material edukacyjny.")
