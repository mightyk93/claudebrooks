# MNQ Futures: Sharpe Ratio & Strategy Refinement Guideline

This document serves as a practical benchmark and validation framework for developing, evaluating, and refining trading strategies on **Micro E-mini Nasdaq-100 (MNQ)** futures.

---

## 1. MNQ Contract Specifications & Volatility Profile
Understanding the underlying contract mechanics is essential before interpreting risk-adjusted metrics:

* **Tick Size:** 0.25 index points
* **Tick Value:** $0.50 per contract ($2.00 per full point)
* **Contract Ratio:** 1/10th the size of standard E-mini Nasdaq-100 (NQ)
* **Volatility Regime:** High beta; frequently experiences sharp intraday expansions during US Regular Trading Hours (RTH: 9:30 AM – 4:00 PM ET) and major macro events (CPI, NFP, FOMC).

---

## 2. Annualized Sharpe Ratio Benchmarks for MNQ

| Environment / Tier | Annualized Sharpe Ratio | Interpretation |
| :--- | :--- | :--- |
| **Buy-and-Hold Benchmark** | `0.13 – 0.50` | Passive Nasdaq-100 exposure (varies heavily with volatility cycles). |
| **Acceptable / Viable (Live)** | `0.5 – 1.0` | Profitable above the risk-free rate, but requires tolerance for choppy drawdowns. |
| **Good (Live)** | `1.0 – 1.5` | Solid, consistent risk-adjusted edge after commissions and slippage. |
| **Very Strong (Live) / Baseline (Backtest)** | `1.5 – 2.0` | High-efficiency intraday or swing systems (e.g., ORB, VWAP pullback, mean-reversion). |
| **Suspicious / Overfit (Backtest)** | `> 3.0` | High risk of curve-fitting, data-mining bias, or insufficient sample size (unless ultra-high-frequency). |

---

## 3. Core Formula & Calculation Standards

To ensure apples-to-apples comparisons across backtests and live accounts, always standardize your calculation using daily portfolio returns:

$$\text{Annualized Sharpe Ratio} = \frac{\bar{R}_p - R_f}{\sigma_p} \times \sqrt{252}$$

* $\bar{R}_p$: Average daily strategy return
* $R_f$: Daily risk-free rate
* $\sigma_p$: Standard deviation of daily strategy returns
* $\sqrt{252}$: Annualization factor for trading days in a year

> **Important:** Do not compare trade-by-trade Sharpe ratios directly against annualized daily benchmarks. Always aggregate P&L into daily equity curve changes before annualizing.

---

## 4. MNQ-Specific Adjustments & Pitfalls

### A. The "Micro" Commission Drag
MNQ is 1/10th the notional value of NQ, but broker commissions and exchange fees per contract are rarely 1/10th of NQ's fees.
* **Requirement:** In all backtests, explicitly model round-turn commissions **plus** at least **1 to 2 ticks ($0.50–$1.00) of slippage per side** on market orders.
* **Rule of Thumb:** If your average gross win per trade is less than 8–10 points, commission drag will severely compress your live Sharpe ratio.

### B. Backtest-to-Live Degradation
Due to latency, partial fills, and execution variance in fast-moving Nasdaq order books:
* Expect your **live Sharpe ratio to drop by 20% to 40%** compared to your backtest.
* *Example:* A strategy showing a `1.6` Sharpe in backtesting should be projected at `0.96 – 1.28` in live execution.

### C. Time-of-Day & Event Filtering
Nasdaq-100 volatility is unevenly distributed. Strategies left running 23 hours a day often suffer Sharpe dilution during low-liquidity overnight hours or erratic news spikes.
* Evaluate performance separately for **RTH (9:30 AM – 4:00 PM ET)** vs. **Globex/Overnight**.
* Test excluding the first 5 minutes of the cash open (9:30–9:35 AM ET) and major economic releases to check if removing extreme whipsaws stabilizes $\sigma_p$.

---

## 5. Companion Metrics Matrix
Because the Sharpe ratio penalizes **both upside and downside volatility** (a massive winning day can paradoxically lower your Sharpe), always pair it with these companion metrics:

| Metric | Backtest Target | Live Target | Purpose |
| :--- | :--- | :--- | :--- |
| **Sortino Ratio** | `> 2.0` | `> 1.5` | Measures return strictly against *downside* volatility. |
| **Profit Factor** | `> 1.5` | `1.2 – 2.0` | Gross profits divided by gross losses (after fees). |
| **Calmar Ratio** | `> 2.0` | `> 1.0` | Annualized return divided by Maximum Drawdown. |
| **Sample Size** | `>= 100 trades` | Ongoing | Minimum threshold across at least 2 market regimes (trending & ranging). |

---

## 6. Strategy Refinement & Validation Checklist

Before deploying or scaling up capital on an MNQ strategy, run through this checklist:

- [ ] **Fee & Slippage Stress Test:** Does the strategy stay above a `1.0` Sharpe if slippage doubles during high-volatility sessions?
- [ ] **Out-of-Sample (OOS) Testing:** Was at least 20%–30% of historical data held out strictly for final validation?
- [ ] **Walk-Forward Analysis:** Does the parameter set hold up across rolling windows without constant re-optimization?
- [ ] **Regime Segmentation:** Have you verified how the strategy performs during both low-VIX/VXN grinding markets and high-VXN sell-offs?
- [ ] **Parameter Stability:** If you nudge your stop-loss or take-profit by $\pm 10\%$, does the Sharpe ratio stay smooth (robust) or collapse completely (curve-fit)?
- [ ] **Scaling Assessment (MNQ to NQ):** Once your live account size comfortably supports the risk per trade, calculate the Sharpe improvement from migrating execution from 10 MNQ contracts to 1 NQ contract to eliminate micro-fee drag.