"""
Converts a daily price file downloaded by hand (stooq.pl, bossa.pl, gpw.pl archive)
into the format expected by pit_backtest.py:  pit/prices/<TICKER>.csv
    Date,Open,Close,Adj Close,Volume

Usage (from the scripts folder):
  venv/bin/python3 pit/convert_prices.py ~/Downloads/lts_d.csv LTS
  venv/bin/python3 pit/convert_prices.py ~/Downloads/cmr_d.csv CMR --last-price 250.00 --last-date 2024-12-09

--last-price / --last-date add a final row (e.g. the squeeze-out / tender price, or 0 for
a bankruptcy) when the file ends before the last cash-out date.
Adj Close = Close (no dividend adjustment; conservative). Educational material only.
"""
import argparse
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
COLS = {  # stooq PL / EN, bossa (Metastock txt), generic
    "data": "Date", "date": "Date", "<date>": "Date",
    "otwarcie": "Open", "open": "Open", "<open>": "Open",
    "zamkniecie": "Close", "zamknięcie": "Close", "close": "Close", "<close>": "Close",
    "wolumen": "Volume", "volume": "Volume", "<vol>": "Volume",
    "adj close": "Adj Close",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("ticker")
    ap.add_argument("--last-price", type=float)
    ap.add_argument("--last-date")
    a = ap.parse_args()
    d = pd.read_csv(a.src, sep=None, engine="python")
    d.columns = [COLS.get(str(c).strip().lower(), c) for c in d.columns]
    missing = {"Date", "Open", "Close"} - set(d.columns)
    if missing:
        raise SystemExit(f"Unrecognised columns {list(d.columns)}; missing {missing}")
    fmt = "%Y%m%d" if d["Date"].astype(str).str.fullmatch(r"\d{8}").all() else None
    d["Date"] = pd.to_datetime(d["Date"].astype(str), format=fmt)
    if "Volume" not in d:
        d["Volume"] = 0
    if "Adj Close" not in d:
        d["Adj Close"] = d["Close"]
    d = d[["Date", "Open", "Close", "Adj Close", "Volume"]].sort_values("Date").drop_duplicates("Date")
    if a.last_price is not None:
        ld = pd.Timestamp(a.last_date) if a.last_date else d["Date"].iloc[-1] + pd.offsets.BDay(1)
        if ld > d["Date"].iloc[-1]:
            d.loc[len(d)] = [ld, a.last_price, a.last_price, a.last_price, 0]
    os.makedirs(os.path.join(HERE, "prices"), exist_ok=True)
    out = os.path.join(HERE, "prices", a.ticker.upper().replace(".WA", "") + ".csv")
    d.to_csv(out, index=False, date_format="%Y-%m-%d")
    print(f"[i] {out}: {len(d)} rows, {d['Date'].iloc[0]:%Y-%m-%d} – {d['Date'].iloc[-1]:%Y-%m-%d}, "
          f"last close {d['Close'].iloc[-1]}")


if __name__ == "__main__":
    main()
