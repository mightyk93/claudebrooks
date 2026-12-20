# rulebook.md — MNQ Intraday Rules v0.16 — FROZEN 2026-12-20

Instrument: **MNQ** · Chart: **5-min**, context **15-min** · Session traded: **09:30–11:30 ET** · Account: **MFFU Pro 50K**

Source tags: **[B]** Brooks-stated · **[C]** community proxy · **[G]** my guess, to be tuned · **[U]** user rule · **[MFFU]** prop-firm rule (help centre, checked 2026-12-16)

---

## 1. Context

| Item | Definition | Tag |
|---|---|---|
| EMA | EMA20 on 5-min close | [B] |
| HTF trend filter | 15-min close vs 15-min EMA20: above = long bias, below = short bias | [C] |
| ATR | ATR(14) on 5-min | [C] |
| Trend vs range | **Trend** if, over last 20 bars: ≤2 EMA crosses AND bar overlap ratio < 60%. **Range** if ≥4 EMA crosses OR overlap ≥ 66%. Otherwise **unclear**. Overlap ratio = mean over the 20 bars of (overlap of bar with prior bar ÷ bar range) | [G] |
| Always-in (proxy) | Long if last strong breakout was up AND price above EMA20; short if the reverse; else none | [C] |
| Key levels | Prior RTH high/low, Globex high/low, Asia high/low, London high/low, open of day | [B]/[C] |
| Overnight shape | Tight channel on 15-min overnight → expect range at open (lower trade score) | [B] |

## 2. Bar quality

| Measure | Formula | Strong bull bar | Tag |
|---|---|---|---|
| Close location | (C − L) / (H − L) | ≥ 0.67 | [C] |
| Body ratio | abs(C − O) / (H − L) | ≥ 0.50 | [C] |
| Size | (H − L) / ATR | 0.8 – 2.5 (above 2.5 = possible climax) | [G] |
| Signal bar | Trend bar in trade direction meeting close-location rule; not a doji (body ratio ≥ 0.50) | [B] |

Mirror for bear bars.

## 3. Strategies — none active (v0.13 clean slate)

No trading strategy is active. A new strategy is added as a detector + a params block, then goes through §8.

| Item | Rule | Tag |
|---|---|---|
| Random baseline (`random_baseline`) | TEST strategy, never a candidate: each closed 5m bar is a signal with probability 0.04 (seeded, bar order), random side, stop entry 1 tick beyond the signal bar, stop 1 tick beyond the other end. Proves the pipeline and sets the no-edge Monte Carlo pass rate the gates compare against | [U] |
| **Candidate (disabled) — v0.17** ORB30 combo (`orb30_combo`) | ORB30 rules above plus: trade the day only if the 09:30–10:00 range is 0.2–0.6× the 14-day daily ATR; target 2R (per-setup override). Optional failed-breakout fade leg (`fade_mode` reclaim/mid: after the first close beyond the range, a close back inside / past the midpoint by fade_end_et → market entry against the breakout, stop 2 ticks beyond the breakout extreme, 1.5R) — off: negative on validation. Holdout not run | [U]/[G] |
| **History — partial pass** ORB30 1:3 (`orb30`, v0.13.3; disabled v0.14). Kept as a Pine indicator for possible plays; the user manages entry and exit and may combine it with other strategies. Not an automated strategy | Range 09:30–10:00 high/low (DHH/DLL). First 5m close beyond it on bars closing 10:05–11:30 (first breakout only, max 1 setup/day); long only above / short only below the 15m SMA(14) of (open+close)/2. (Opening-volume filter tested in v0.13.6, reverted in v0.13.7.) Stop entry at the signal close; stop at the range midpoint; skip if 1 MNQ risks > $150 incl. costs; target 3R (§4); after 60 min in the trade, exit at entry + round-turn cost (stop if in profit, resting exit if under water; v0.13.5); no ATR stop cap, regime filter exempt. Runs only to be backtested through the validation gate | [U]/[G] |
| Removed in v0.13 | S1 H2/L2, S2 wedge, S3 failed breakout, OR1, OR2, S4 EMA trap, ORB fade (`orb_atr`), midday box. Results: cockpit **History** tab, `rules/CHANGELOG.md`, `docs/evidence_log.md`; code: branch `claude/rules-v0.12`. ORB fade + midday paper CLI archived in `src/brooks/archive/` (deep research only) | [U] |

## 4. Orders and exits

| Item | Rule | Tag |
|---|---|---|
| Entry | Stop order 1 tick beyond the signal bar, placed at the open of bar t+1 (closed bars only); cancel if not filled within 2 bars | [B]/[G] |
| Gap fill | Entry fills at the worse of the stop price and the bar open, plus 1 tick slippage | [G] |
| Stop | 1 tick beyond the other end of the signal bar; skip the trade if stop > 1.5 × ATR | [B]/[G] |
| Exit mode | `orders.exit_mode`: **fixed** (all at 3R, default) or **scale** (half at 1R, stop to breakeven + cost buffer, rest at 3R or measured move). Reports always show both | [B] |
| Breakeven cost buffer | After the 1R scale-out the stop moves to fill + round-turn cost (commission $1.20 = 0.6 pt, plus 1 tick stop slippage = 0.85 pt, rounded up to **1.00 pt**), so a breakeven exit nets about zero | [U] |
| Same-bar stop and target | If one 5m bar touches the stop and the target (or 1R), or it is the entry bar, its 1-minute bars are replayed in order. Same 1m bar, or no 1m data: stop first | [U] |
| Targets | Need a trade through the price (high > target for longs) | [G] |
| Time stop | Close at 15:45 ET if neither stop nor target was hit; flat by 15:55 ET (early-close days: same gap before the early close) | [G] |

## 5. Sizing — normal (deterministic, `src/brooks/risk/sizing.py`)
- All-in loss per contract = (stop pts + 0.5 pt slippage) × $2 + $1.20 commission.
- Risk budget = min(**$150**, distance to floor ÷ **12**), so 12 straight losses never breach the floor (12 × $150 = $1,800 < $2,000). [U]
- After 3 consecutive losses: halve the budget until a winner. A setup skipped at 0 contracts counts with its 1-contract result, so a would-be winner ends the halving (v0.13.4). [G]/[U]
- Contracts = floor(budget ÷ all-in loss per contract), **1–3 MNQ** (MFFU sim-funded cap = 3 micros); skip if 1 contract exceeds the budget. [U]/[MFFU]

## 5b. Recovery martingale — evaluation backtest only (`martingale` in params.yaml)
- Never used live, in the cockpit ticket, or on a sim-funded account (3-micro cap). Reported beside normal sizing in the Monte Carlo. [U]
- Next size = smallest n whose win at target repays the open deficit plus one 1-contract win. The deficit grows with each loss, shrinks with each win, and resets once repaid. [U]
- Cap 30 MNQ (MFFU evaluation cap) and never a size whose full stop-out would leave less than $50 above the floor; skip if 0. No halving and no $150 cap. [U]
- With real costs at a 3R target the ladder runs 1, 2, 3, 4, 5, 7, 9, 13, 17, 23, 30 (20-pt stop). Without the floor cap, 9 straight losses at 20 pts (7 at 40 pts) would breach $2,000. [calc]

## 6. Filters
- Trade window: signal bar closes in (09:30, 11:30] ET; max 2 trades/day, stop after 2 losses. [G]
- News blackout: no position or working order from T−2 to T+2 min around FOMC, FOMC minutes, NFP, CPI (positions flattened at the bar open inside the window); skip the 09:30 bar on CPI/NFP days. [MFFU]/[G]
- No trade if context = unclear. [G]
- Flat by 15:55 ET (MFFU auto-closes at 16:10 ET; on holiday half-days there is no auto-close, flatten before the early close). [MFFU]/[G]

## 6b. Weekly bias — advisory only (`bias` in params.yaml, `docs/mnq_weekly_bias.md`)
- `python mnq_weekly_bias.py` prints bias (−1…+1; ≥ +0.20 BULLISH, ≤ −0.20 BEARISH), confidence 0–100% and a risk multiplier (≥ 70: 1.0x, 40–69: 0.5x, < 40: 0x). [U]
- Inputs: catalysts.json (Tier-1/2/3 weights 3.2/1.5/0.6, printed ×1.15), rate_bias (weight 2.0), optional Alpha Vantage news (48 h half-life). Surprise scaling, news scaling and confidence normalisers are [G].
- VIX confirmation (`bias.vix`): prior ALFRED VIX close vs 20-day MA → RISK_OFF (≥ 25 or ≥ MA×1.15) / RISK_ON (< 20 and ≤ MA×0.95) / NEUTRAL; bias label CONFIRMED / CONFLICT / UNCONFIRMED; CONFLICT caps the multiplier at 0.5x. [U]/[G]
- **Not used by sizing or filters** (`use_in_sizing: false`). Wiring it in needs its own rule change and a walk-forward test on the strategy's own trades. It can only reduce size. [U]/[G]

## 7. MFFU Pro 50K (help centre, checked 2026-12-16 — verify before going live)
| Rule | Evaluation | Sim-funded |
|---|---|---|
| Profit target | $3,000 | — |
| Max loss | $2,000 EOD trailing; open losses during the day count | same; locks at $50,100 only after the first payout |
| Daily loss limit | none | none |
| Consistency | 50% (no day > half of total profit; not a breach, needs more days) | none |
| Min days | 2 | — |
| Max contracts | 3 mini / 30 micro | 3 mini / 3 micro |
| Tier-1 news | allowed (we still black out) | not allowed: flat by T−2 min, re-enter after T+2 |
| Also banned | hedging (incl. NQ vs MNQ), several limit orders at one price, trading within 2% of the CME price limit (funded) | |

Backtest model: EOD trailing floor without the lock (stricter), intraday breach via MAE, stop for the day at +$1,450, 60-trading-day timeout.

## 8. Validation → freeze → holdout (`docs/backtest.md`)
1. **Validation phase** (`python -m brooks.run validate`): in-sample 2021–2024 and validation 2025-01 → 2026-06. Gate per candidate (exit mode in params):

| Check | Threshold |
|---|---|
| Validation trades | ≥ **75** |
| Validation net expectancy (base costs) | > 0R |
| In-sample net expectancy | > 0R |
| At 2-tick slippage | ≥ −0.05R |
| MC pass rate at `gates.validation.mc_size` (normal, or a fixed N MNQ the user picks from the report's top 3) | ≥ random baseline at the same sizing + 5 points; can be waived only with user approval (`mc_check_waived`, v0.13.9). **v0.13.10: judged at 5 MNQ fixed; waived for the validation gate by the user (holdout MC check at 5 MNQ still applies)** |

2. **Freeze — user-triggered** (`python -m brooks.freeze`, or the user says "freeze"): allowed only when the gate passed for the current rules. Sets `frozen: true`, tags this file FROZEN, logs CHANGELOG.
3. **Holdout — automatic, once**: 2026-07-01 → last date in `data/holdout`; monthly summary. Gate (v0.13.11, H3 v0.13.12): trades ≥ 5 if target > 2R, ≥ 12 if 1–2R, ≥ 20 if ≤ 1R; median net R per trade without the best 2 and worst 2 > 0; share of trades that hit the full target ≥ 1 ÷ (1 + target R), e.g. 25% at 3R (v0.13.12); max drawdown < $2,000 at normal sizing. MC pass rate reported, not a check. **Pass → start the MFFU Pro 50K evaluation** (a human places every order).

## 9. Implementation notes (code in `src/brooks/`)
- Timestamps are bar **open** times (UTC); a bar is usable only after it closes. 15-min HTF bias uses the last *closed* 15-min bar.
- Every strategy must pass the look-ahead tests in `tests/test_lookahead.py`.
- Every run writes rule version + config hash (+ split) into `reports/` (JSON + HTML with charts).
- The holdout loader refuses unless the rules are frozen and the call comes from `brooks.freeze`; one holdout run per rule hash.

## 10. Open questions
- 60-day timeout is our assumption (MFFU's help centre shows no evaluation time limit; the cost is the monthly fee).
- At current MNQ volatility the $150 all-in budget skips 1-contract trades with stops wider than ~73 pts; a new strategy should keep stops inside that.
