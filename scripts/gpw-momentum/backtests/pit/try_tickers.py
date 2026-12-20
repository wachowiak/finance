"""
Tries candidate Yahoo tickers for GPW names that have no prices yet and writes
pit/ticker_candidates.csv (name, candidate, Yahoo name, first/last price date).
Send the file back to Claude (or pick the right rows yourself) to update ticker_map.csv.

Usage: venv/bin/python3 pit/try_tickers.py
"""
import csv
import os

import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
CANDIDATES = {
    "GRENEVIA": ["FMF", "GEA", "GRV"], "CREOTECH": ["CRI", "CRQ", "CRT"], "TIM": ["TIM"],
    "CORMAY": ["CRM", "CMY", "CRY"], "EKOEXPORT": ["EEX", "EKO"], "WORKSERV": ["WSE", "WRK", "GWS"],
    "ALTUSTFI": ["ALI", "ALT"], "ALCHEMIA": ["ALC", "ACH"], "KREZUS": ["KRS", "KZS", "KRZ"],
    "COLIAN": ["COL", "CLH"], "GROCLIN": ["GCN", "IGR"], "BYTOM": ["BTM", "BYT"], "PCM": ["PCM", "PCX"],
    "BSCDRUK": ["BSC"], "BAHOLDING": ["BAH", "MVP"], "JWCONSTR": ["JWC"], "BRASTER": ["BRA"],
    "OVOSTAR": ["OVO"], "SKOTAN": ["SKT"], "STSHOLDING": ["STS", "STH"], "KRVITAMIN": ["KRV"],
    "PURE": ["PUR", "PBL"], "MIDAS": ["MDS"], "PRAIRIE": ["PDZ"], "PETROLINV": ["OIL", "PTI"],
    "STELMET": ["STL", "STE"], "GLCOSMED": ["GLC", "GCM"], "ATM": ["ATM"], "ACE": ["ACE"],
    "KOFOLA": ["KOF", "HOP"], "DUDA": ["PKM", "DUD"], "GINOROSSI": ["GRI", "GNR"], "GRAAL": ["GRL"],
    "MSXRESOUR": ["MSX"], "AIGAMES": ["ALG", "AIG"], "BRIJU": ["BRU", "BRJ"], "IFSA": ["IFI", "IFS"],
    "OPENFIN": ["OPF"], "PCGUARD": ["PCG"], "SERINUS": ["SEN"], "EMPERIA": ["EMP"],
}


def main():
    rows = []
    for name, cands in CANDIDATES.items():
        for c in cands:
            t = c + ".WA"
            try:
                h = yf.download(t, start="2013-06-01", progress=False, auto_adjust=False)["Close"].dropna()
            except Exception:
                h = []
            try:
                yname = (yf.Ticker(t).info or {}).get("longName") or ""
            except Exception:
                yname = ""
            first = f"{h.index[0]:%Y-%m-%d}" if len(h) else ""
            last = f"{h.index[-1]:%Y-%m-%d}" if len(h) else ""
            print(f"{name:12s} {c:5s} {yname[:40]:40s} {first} – {last}")
            rows.append([name, c, yname, first, last])
    path = os.path.join(HERE, "ticker_candidates.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["gpw_name", "candidate", "yahoo_name", "first", "last"])
        w.writerows(rows)
    print(f"[i] wrote {path}")


if __name__ == "__main__":
    main()
