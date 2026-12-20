# Robustness of the Momentum GPW backtest — 2026-10-05

Data: 116 stocks, 2013-06-03 – 2026-09-30. Engine: skrypt_a_backtest.py (frozen SPEC v10). Base: CAGR 30.3%, Sharpe 1.66, MaxDD daily -18.6%.

_Diagnostics only: no strategy parameter may be changed on the basis of this report (SPEC §13.4)._

## C1 — Deflated Sharpe ratio

Bar = Sharpe ratio expected from the best of N worthless trials; DSR = probability that the measured Sharpe exceeds it. Assumption: cross-trial Sharpe variance ≈ estimator variance.

| Trials N | measured Sharpe | bar (SR0) | Sharpe above bar | DSR |
|---|---|---|---|---|
| 20 | 1.66 | 0.50 | 1.16 | 100.0% |
| 40 | 1.66 | 0.57 | 1.09 | 100.0% |
| 80 | 1.66 | 0.64 | 1.02 | 100.0% |

Block bootstrap (6-month blocks, 2000 draws) Sharpe: median 1.60, 90% interval 1.19 – 2.05.

## C2 — Rebalance-day sensitivity (timing luck)

| Decision day | CAGR | Volatility | Sharpe | MaxDD monthly | MaxDD daily |
|---|---|---|---|---|---|
| month end (SPEC) | 30.3% | 16.9% | 1.66 | -11.9% | -18.6% |
| 1 sessions earlier | 27.9% | 15.8% | 1.65 | -10.8% | -28.9% |
| 2 sessions earlier | 25.9% | 17.6% | 1.40 | -13.2% | -35.6% |
| 3 sessions earlier | 28.8% | 19.0% | 1.44 | -15.0% | -36.7% |
| 4 sessions earlier | 30.0% | 18.2% | 1.55 | -14.8% | -33.9% |
| 5 sessions earlier | 31.1% | 20.1% | 1.46 | -16.8% | -33.9% |
| 7 sessions earlier | 28.4% | 20.5% | 1.33 | -23.7% | -35.9% |
| 10 sessions earlier | 28.7% | 19.8% | 1.39 | -16.6% | -27.2% |
| 12 sessions earlier | 26.2% | 20.3% | 1.26 | -29.2% | -33.8% |
| 15 sessions earlier | 29.9% | 18.3% | 1.53 | -12.0% | -18.0% |
| 18 sessions earlier | 28.3% | 17.3% | 1.54 | -12.1% | -33.2% |
| 20 sessions earlier | 26.5% | 17.6% | 1.44 | -14.7% | -33.0% |

Spread across offsets: CAGR 25.9% – 31.1%, Sharpe 1.26 – 1.66. The month-end result is one draw from this distribution.

Median across decision days: CAGR 28.6%, Sharpe 1.45, MaxDD daily -33.5% (worst -36.7%).

Deepest daily drawdown per decision day (peak → trough):

| Decision day | Peak | Trough | Depth |
|---|---|---|---|
| month end (SPEC) | 2020-07-28 | 2020-09-08 | -18.6% |
| 1 sessions earlier | 2020-02-24 | 2020-03-13 | -28.9% |
| 2 sessions earlier | 2020-02-25 | 2020-03-16 | -35.6% |
| 3 sessions earlier | 2020-02-26 | 2020-03-17 | -36.7% |
| 4 sessions earlier | 2020-02-27 | 2020-03-18 | -33.9% |
| 5 sessions earlier | 2020-02-28 | 2020-03-19 | -33.9% |
| 7 sessions earlier | 2020-03-03 | 2020-03-23 | -35.9% |
| 10 sessions earlier | 2020-03-06 | 2020-03-26 | -27.2% |
| 12 sessions earlier | 2020-03-10 | 2020-06-01 | -33.8% |
| 15 sessions earlier | 2020-08-17 | 2020-10-12 | -18.0% |
| 18 sessions earlier | 2020-03-18 | 2020-04-07 | -33.2% |
| 20 sessions earlier | 2020-03-20 | 2020-04-09 | -33.0% |

Troughs in Feb–Jun 2020 (COVID): 10 of 12 decision days.

## C5 — Dependence on the best positions

Removing the k best stock-month contributions from the strategy and, symmetrically, from the equal-weight universe (same survivorship bias on both sides).

| k removed | strategy CAGR | strategy Sharpe | universe CAGR | excess CAGR |
|---|---|---|---|---|
| 0 | 30.3% | 1.66 | 18.1% | +12.2% |
| 1 | 28.9% | 1.63 | 17.8% | +11.1% |
| 3 | 27.2% | 1.60 | 17.4% | +9.7% |
| 5 | 25.6% | 1.60 | 17.2% | +8.4% |
| 10 | 22.3% | 1.48 | 16.6% | +5.7% |

Top 10 contributions: ASB 2021-03 +13.5%, JSW 2016-08 +9.1%, XTB 2020-07 +8.4%, SNT 2024-02 +8.4%, SCW 2026-01 +8.2%, ASB 2026-09 +6.8%, ELT 2024-05 +6.7%, XTB 2020-06 +6.5%, 11B 2017-02 +6.1%, ASB 2021-02 +6.0%

---

_Educational material, not investment advice._
