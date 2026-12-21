# Monthly rebalance proposal — 2026-11

Generated: 2026-12-20 17:43
Prices as of: 2026-11-30
Status: OFFICIAL forward-test
Parameters: N=8, buffer=15, cap 20%, 3/sector, vol <= 70%
Trend filter: index ABOVE SMA10 -> exposure 100%
Reference capital: 500,000 PLN | account value (est.): unknown | liquidity capital used: 500,000 PLN -> required ADV per stock: 416,667 PLN/session
Implementation: CAP_MODE=cash, SECTOR_SOURCE=spec, VOL_NAN_REJECT=True
Current weights basis: stored weights drifted with prices from 2026-09-30 close to 2026-11-30 close

## Data check

- last session in data: 2026-11-30 (tickers with a price that day: 100%)
- expected last session (GPW calendar, approximate): 2026-11-30 — OK
- drawdown from peak (time-weighted, run dates): 0.0% — OK

## Target portfolio

- **ASB** — weight 10.7%, rank 1, sector: technologie, held
- **PCO** — weight 14.0%, rank 6, sector: konsument, held
- **GPW** — weight 13.3%, rank 12, sector: banki/finanse, held
- **CMP** — weight 13.3%, rank 14, sector: technologie, held
- **BFT** — weight 17.5%, rank 4, sector: konsument, held
- **DIG** — weight 10.0%, rank 5, sector: telekom/media, held
- **ALE** — weight 10.5%, rank 3, sector: technologie, NEW
- **PGE** — weight 10.5%, rank 7, sector: energetyka, NEW
- cash — 0.0%

## Current weights (before trades)

| Ticker | weight at last rebalance | current weight | target weight |
|---|---|---|---|
| ASB | 12.5% | 10.7% | 10.7% |
| XTB | 12.5% | 9.5% | 0.0% |
| PCO | 12.5% | 14.0% | 14.0% |
| GPW | 12.5% | 13.3% | 13.3% |
| CMP | 12.5% | 13.3% | 13.3% |
| BFT | 12.5% | 17.5% | 17.5% |
| PKO | 12.5% | 11.6% | 0.0% |
| DIG | 12.5% | 10.0% | 10.0% |
| cash | 0.0% | 0.0% | 0.0% |

## Trades (next session open, limit orders)

- SELL XTB (weight 9.5% -> 0.0%)
- SELL PKO (weight 11.6% -> 0.0%)
- BUY ALE (weight 0.0% -> 10.5%)
- BUY PGE (weight 0.0% -> 10.5%)

## Sector weights (alarm, report only)

- technologie: 34.6%
- konsument: 31.6%
- banki/finanse: 13.3%
- energetyka: 10.5%
- telekom/media: 10.0%

## Liquidity (sessions to trade the position at 5% of ADV; account value unknown, using reference capital)

| Ticker | position (PLN) | ADV (PLN) | sessions to exit | sessions if ADV halves |
|---|---|---|---|---|
| ASB | 53,651 | 49,899,305 | 0.02 | 0.04 |
| PCO | 70,205 | 59,612,355 | 0.02 | 0.05 |
| GPW | 66,294 | 8,403,051 | 0.16 | 0.32 |
| CMP | 66,583 | 1,226,339 | 1.09 | 2.17 |
| BFT | 87,709 | 34,409,971 | 0.05 | 0.10 |
| DIG | 50,192 | 5,922,356 | 0.17 | 0.34 |
| ALE | 52,682 | 283,057,694 | 0.00 | 0.01 |
| PGE | 52,682 | 57,603,966 | 0.02 | 0.04 |

Liquidity warnings:
(no positions close to the liquidity limit)

## Liquidity filter: reference 500,000 vs account unknown PLN

(no difference among the strongest stocks)

## Ranking — top 20 of stocks passing all filters

Signal: MIX 6+12 (average rank of R6 and R12 across all 136 stocks with data; filters applied after ranking, as in SPEC Scripts A/B). Rank = position among 49 stocks passing filters. Held stocks stay while rank <= 15.

| Rank | Ticker | R6 | R12 | Vol 252d | ADV (PLN m) | Sector | Status |
|---|---|---|---|---|---|---|---|
| 1 | ASB | +112.4% | +421.0% | 54% | 49.9 | technologie | held |
| 2 | ACT | +81.1% | +117.0% | 32% | 0.9 | NO SPEC SECTOR | skipped: no SPEC sector (add to sectors_spec.json) |
| 3 | ALE | +95.0% | +111.5% | 31% | 283.1 | technologie | **NEW** |
| 4 | BFT | +58.2% | +97.1% | 28% | 34.4 | konsument | held |
| 5 | DIG | +38.4% | +123.9% | 47% | 5.9 | telekom/media | held |
| 6 | PCO | +46.7% | +84.7% | 30% | 59.6 | konsument | held |
| 7 | PGE | +53.6% | +64.8% | 43% | 57.6 | energetyka | **NEW** |
| 8 | CAR | +29.3% | +88.6% | 27% | 5.3 | konsument | not selected (portfolio full) |
| 9 | PAS | +30.2% | +77.5% | 51% | 1.3 | NO SPEC SECTOR | not selected (portfolio full) |
| 10 | TOA | +60.6% | +50.4% | 33% | 0.9 | przemysl | not selected (portfolio full) |
| 11 | LPP | +27.1% | +71.5% | 36% | 105.2 | konsument | not selected (portfolio full) |
| 12 | GPW | +29.2% | +65.1% | 31% | 8.4 | banki/finanse | held |
| 13 | KGN | +28.3% | +60.7% | 32% | 0.9 | energetyka | not selected (portfolio full) |
| 14 | CMP | +23.5% | +71.2% | 45% | 1.2 | technologie | held |
| 15 | AGO | +45.6% | +37.6% | 28% | 0.8 | telekom/media | not selected (portfolio full) |
| 16 | MBK | +25.6% | +56.7% | 35% | 36.9 | banki/finanse | not selected (portfolio full) |
| 17 | MBR | +26.7% | +45.0% | 23% | 1.8 | energetyka | not selected (portfolio full) |
| 18 | EBP | +21.3% | +57.2% | 29% | 65.0 | banki/finanse | not selected (portfolio full) |
| 19 | BNP | +18.8% | +58.7% | 31% | 3.6 | banki/finanse | not selected (portfolio full) |
| 20 | OPL | +7.6% | +81.4% | 32% | 20.8 | telekom/media | not selected (portfolio full) |
| 22 | XTB | +12.2% | +64.6% | 43% | 102.5 | banki/finanse | **SELL** (rank > 15) |
| 21 | PKO | +15.2% | +53.4% | 27% | 330.2 | banki/finanse | **SELL** (rank > 15) |

## Strong stocks rejected by filters (and held stocks failing them)

| Signal position | Ticker | R6 | R12 | Vol 252d | Reason |
|---|---|---|---|---|---|
| 26 | SEL | +14.6% | +44.4% | 35% | ADV below limit |

## Sector counts (limit applies per sector)

banki/finanse 1/3, energetyka 1/3, konsument 2/3, technologie 3/3, telekom/media 1/3

## Financial results (bankier.pl; PLN m unless stated)

### ASB

Latest period: 2026-09, published 2026-11-05

| | 2025-09 | 2025-12 | 2026-03 | 2026-06 | 2026-09 | y/y |
|---|---|---|---|---|---|---|
| Przychody netto ze sprzedaży | 3,375.5 | 4,494.0 | 4,745.2 | 6,397.8 | 8,407.8 | +149% |
| Zysk (strata) z dział. operacyjnej (EBIT) | 84.7 | 172.1 | 203.9 | 236.0 | 286.0 | +238% |
| Zysk (strata) netto | 43.0 | 105.5 | 136.6 | 167.7 | 199.1 | +363% |
| EBITDA | 93.4 | 182.6 | 217.6 | 250.5 | 301.7 | +223% |
| Zysk na akcję TTM (zł) | 3.03 zł | 3.94 zł | 5.35 zł | 6.70 zł | 8.66 zł | +186% |
| Marża zysku netto | 1.6% | 1.6% | 2.0% | 2.4% | 2.5% | +0.9 pp |
| Rentowność kapitału własnego (ROE) | 18.3% | 19.2% | 27.1% | 35.1% | 43.0% | +24.7 pp |

### PCO

(unavailable: ValueError: no results table with period columns on the page)

### GPW

Latest period: 2026-09, published 2026-11-16

| | 2025-09 | 2025-12 | 2026-03 | 2026-06 | 2026-09 | y/y |
|---|---|---|---|---|---|---|
| Przychody netto ze sprzedaży | 135.1 | 140.4 | 168.8 | 155.4 | 158.5 | +17% |
| Zysk (strata) z dział. operacyjnej (EBIT) | 44.3 | 36.6 | 70.3 | 54.1 | 63.7 | +44% |
| Zysk (strata) netto | 49.2 | 37.7 | 69.6 | 58.7 | 70.3 | +43% |
| EBITDA | 53.8 | 45.7 | 77.9 | 62.0 | 71.2 | +33% |
| Zysk na akcję TTM (zł) | 4.60 zł | 4.65 zł | 5.10 zł | 5.12 zł | 5.63 zł | +22% |
| Marża zysku netto | 37.0% | 35.8% | 37.0% | 36.5% | 38.6% | +1.6 pp |
| Rentowność kapitału własnego (ROE) | 18.0% | 18.0% | 19.3% | 19.4% | 20.7% | +2.7 pp |

### CMP

Latest period: 2026-09, published 2026-11-20

| | 2025-09 | 2025-12 | 2026-03 | 2026-06 | 2026-09 | y/y |
|---|---|---|---|---|---|---|
| Przychody netto ze sprzedaży | 190.0 | 301.0 | 213.9 | 252.0 | 198.5 | +4% |
| Zysk (strata) z dział. operacyjnej (EBIT) | 14.7 | 23.9 | 25.0 | 33.1 | 24.1 | +65% |
| Zysk (strata) netto | 14.4 | 22.9 | 17.6 | 23.5 | 17.2 | +19% |
| EBITDA | 26.9 | 37.2 | 37.7 | 45.9 | 36.6 | +36% |
| Zysk na akcję TTM (zł) | 2.99 zł | 3.58 zł | 3.80 zł | 3.85 zł | 3.00 zł | +0% |
| Marża zysku netto | 7.1% | 9.0% | 9.1% | 8.7% | 8.9% | +1.7 pp |
| Rentowność kapitału własnego (ROE) | 13.8% | 16.4% | 17.1% | 17.2% | 17.5% | +3.7 pp |

### BFT

Latest period: 2026-09, published 2026-11-19

| | 2025-09 | 2025-12 | 2026-03 | 2026-06 | 2026-09 | y/y |
|---|---|---|---|---|---|---|
| Przychody netto ze sprzedaży | 1,184.2 | 1,292.5 | 1,383.9 | 1,459.7 | 1,506.0 | +27% |
| Zysk (strata) z dział. operacyjnej (EBIT) | 239.8 | 167.5 | 232.1 | 265.7 | 337.4 | +41% |
| Zysk (strata) netto | 211.9 | 159.3 | 229.6 | 222.2 | 284.4 | +34% |
| EBITDA | 377.4 | 347.5 | 413.8 | 459.1 | 537.6 | +42% |
| Zysk na akcję TTM (zł) | 160.61 zł | 174.27 zł | 225.30 zł | 249.32 zł | 271.25 zł | +69% |
| Marża zysku netto | 12.7% | 12.7% | 15.1% | 15.6% | 16.0% | +3.2 pp |
| Rentowność kapitału własnego (ROE) | 34.2% | 31.6% | 35.4% | 34.9% | 35.6% | +1.4 pp |

### DIG

Latest period: 2026-09, published 2026-11-23

| | 2025-09 | 2025-12 | 2026-03 | 2026-06 | 2026-09 | y/y |
|---|---|---|---|---|---|---|
| Przychody netto ze sprzedaży | 20.9 | 56.2 | 42.9 | 60.8 | 53.0 | +154% |
| Zysk (strata) z dział. operacyjnej (EBIT) | 10.5 | 24.7 | 13.0 | 25.5 | 19.9 | +89% |
| Zysk (strata) netto | 8.3 | 17.2 | 6.7 | 13.0 | 12.9 | +56% |
| EBITDA | 13.5 | 31.9 | 22.6 | 38.2 | 33.0 | +144% |
| Zysk na akcję TTM (zł) | 7.25 zł | 8.87 zł | 9.35 zł | 9.90 zł | 10.92 zł | +51% |
| Marża zysku netto | 39.6% | 35.5% | 30.0% | 26.3% | 24.4% | -15.2 pp |
| Rentowność kapitału własnego (ROE) | 61.4% | 61.5% | 54.0% | 52.3% | 48.5% | -12.9 pp |

### ALE

Latest period: 2026-09, published 2026-11-12

| | 2025-09 | 2025-12 | 2026-03 | 2026-06 | 2026-09 | y/y |
|---|---|---|---|---|---|---|
| Przychody netto ze sprzedaży | 2,773.6 | 3,064.2 | 2,897.8 | 3,278.0 | 3,331.0 | +20% |
| Zysk (strata) z dział. operacyjnej (EBIT) | 606.7 | 656.7 | 631.1 | 716.8 | 789.7 | +30% |
| Zysk (strata) netto | 396.2 | 438.6 | 341.1 | 529.3 | 574.7 | +45% |
| EBITDA | 860.4 | 1,068.0 | 897.0 | 990.5 | 1,092.6 | +27% |
| Zysk na akcję TTM (zł) | 1.26 zł | 1.44 zł | 1.48 zł | 1.68 zł | 1.85 zł | +47% |
| Marża zysku netto | 12.4% | 13.5% | 13.3% | 14.1% | 14.7% | +2.2 pp |
| Rentowność kapitału własnego (ROE) | 13.1% | 14.8% | 15.1% | 16.2% | 17.9% | +4.9 pp |

### PGE

Latest period: 2026-09, published 2026-11-24

| | 2025-09 | 2025-12 | 2026-03 | 2026-06 | 2026-09 | y/y |
|---|---|---|---|---|---|---|
| Przychody netto ze sprzedaży | 13,785.0 | 16,678.0 | 17,453.0 | 15,263.0 | 15,851.0 | +15% |
| Zysk (strata) z dział. operacyjnej (EBIT) | 1,378.0 | -436.0 | 3,032.0 | 2,654.0 | 3,465.0 | +151% |
| Zysk (strata) netto | 432.0 | 3,141.0 | 1,938.0 | 2,015.0 | 3,004.0 | +595% |
| EBITDA | 2,524.0 | 1,133.0 | 4,081.0 | 4,114.0 | 4,613.0 | +83% |
| Zysk na akcję TTM (zł) | -5.44 zł | -1.56 zł | -1.77 zł | 3.41 zł | 4.55 zł | n/a |
| Marża zysku netto | -19.4% | -5.5% | -6.2% | 12.3% | 15.8% | +35.3 pp |
| Rentowność kapitału własnego (ROE) | -27.3% | -7.9% | -8.9% | 18.0% | 22.5% | +49.8 pp |


---

_Educational material, not investment advice. Requires human review before any action._