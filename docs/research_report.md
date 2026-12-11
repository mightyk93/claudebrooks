# Code Brooks setups, keep Claude advisory

Brooks price action can go into an MNQ/MES advisor, but only partly. A deterministic engine can detect the bar-relative setups: H2/L2 second entries, 20-gap-bar EMA tests, ii/ioi breakouts, one-tick failed breakouts and measured-move targets. Context still needs a human (or Claude, under strict limits) to judge it: trend vs. range, always-in direction, MTR quality. **No public Brooks implementation has a credible backtest.** Brooks's own probabilities (about 60% for good scalps, about 40% for swings) are discretionary estimates, and Brooks himself says retail automation loses. Build it as **rule engine → Claude critique → alert → you click**. Claude never sizes positions or places orders. Your 1:1 and 1:3 framework maps cleanly onto Brooks's "trader's equation." On MFFU Pro 50K ($2,000 EOD drawdown), a simulated **$100–$200 risk per trade** is the zone where a real edge passes most often. The 1:3 trades need the lower end, because 10+ losers in a row are likely. Spend money on evaluations only after an out-of-sample, cost-loaded backtest shows positive expectancy.

> **Correction to an earlier answer in this conversation.** I said MFFU requires "human oversight" and caps automation at "200 trades/day." Those are **not MFFU rules**. MFFU's official Fair Play page (dated Oct 30, 2026) **allows automated strategies** as long as they don't try to exploit favourable sim fills, and it states neither requirement ([MFFU Fair Play](https://help.myfundedfutures.com/en/articles/8444599-fair-play-and-prohibited-trading-practices)). Both phrases come from a third-party vendor blog ([TradersPost](https://blog.traderspost.io/article/automate-my-funded-futures-with-traderspost)). Human-in-the-loop is still the recommended design, but as a safety and robustness choice, not an MFFU mandate.

## About half of Brooks codes cleanly; context stays human

Brooks's glossary defines most setups by geometry relative to prior bars: prior-bar highs and lows, EMA touches and counts of consecutive bars ([BTC glossary](https://www.brookstradingcourse.com/?p=7869)). That makes a first pass codable. The hard part is that "leg," "pullback," "strong bar" and "trend" have no numeric thresholds. Brooks says patterns must be "stretched" because the market behaves like melted plastic ([BTC Q&A 2015](https://www.brookstradingcourse.com/?p=39881)). Even course members argue over H1/H2 labels on the forum ([BTC forum](https://www.brookstradingcourse.com/es/support-forum/09-pullbacks-and-bar-counting/definition-of-h1-confusing/)).

| Tier | Concepts | Proxy to code | Suggested R:R |
|---|---|---|---|
| **Mechanical** | Bar types (trend, doji, inside, outside, ii, ioi); stop entry 1 tick beyond signal bar, stop 1 tick beyond opposite extreme; 20 gap bar (≥20 bars not touching EMA20, then first touch) | Close location (C−L)/(H−L); body/range; bar size vs ATR; consecutive-bar counts | — |
| **Mechanical, needs a pullback definition** | H1/H2, L1/L2 second entries | Trend filter: EMA20 side plus 15-min EMA filter. H2 signal bar closes in top 33%. Reset on a wrong-side EMA cross or new 20-bar extreme ([TradingView H2/L2 MTF Pro Engine](https://pl.tradingview.com/script/W75pyN7b-Al-Brooks-H2-L2-MTF-Pro-Engine/)) | **1:1** (high-probability, with-trend) |
| **Semi-mechanical** | Micro channel, wedge/three pushes, failed breakout, measured move, trend vs. range | ZigZag with ATR threshold for pivots; three converging pivots; efficiency ratio; % of bars overlapping; EMA-cross count | **1:3** on wedge or failed-breakout reversals; measured-move target |
| **Discretionary** | Always-in direction, MTR validity, breakout vs. climax, broad channel vs. range | Human or Claude checklist review only | Usually **1:3** (MTR is about a 40% swing) |

The trader's equation is simple: take a trade only when p × reward > (1 − p) × risk. In an unclear market, assume 40–50% and go for at least 2× risk ([BTC glossary](https://www.brookstradingcourse.com/?p=7869)). Brooks frames most trades as **60% (reward ≈ risk OK) or 40% (need ≥2R)** ([BTC Trade probabilities](https://www.brookstradingcourse.com/?p=57617)). Your **1:1 breaks even at 50%** win rate and **1:3 at 25%**, before costs. So reserve 1:1 for strong with-trend H2/L2 and second entries, and use 1:3 for reversals. Brooks's point targets ("scalp under 4 points") come from a 10–15 point daily-range era, and the E-mini now trades near 7,000+ ([BTC blog](https://www.brookstradingcourse.com/blog/)). Express every target and stop in ATR units, not points.

## No public Brooks bot has a credible backtest

TradingView's "albrooks" tag lists only about 11 open-source scripts. They do bar counting, H1/H2 and opening-range tools, none publishes performance, and none detects wedges or MTRs ([TradingView](https://www.tradingview.com/scripts/albrooks/)). The most rule-complete reference is the **H2/L2 MTF Pro Engine**, which uses a 1:2 target but includes no backtest ([TradingView](https://pl.tradingview.com/script/W75pyN7b-Al-Brooks-H2-L2-MTF-Pro-Engine/)). Searches found no Brooks-specific GitHub, NinjaTrader or MQL code, and no academic test of H2/L2 on ES/NQ. A Brooks forum moderator called backtesting price action "impossible" and said Al's statistics come from "experience" ([BTC forum](https://www.brookstradingcourse.com/support-forum/general-trading-discussion/backtesting-software/)). Brooks says he spent **10,000+ hours building systems**, overrode them constantly, and knows almost no one profiting from automation outside HFT and quant firms ([BTC Q&A 2015](https://www.brookstradingcourse.com/?p=39881)).

| Evidence | Finding | Source |
|---|---|---|
| Brazil mini-index day traders (≥300 days) | **97% lost money**; 0.4% beat a bank teller's wage | [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3423101) |
| Taiwan day traders, 1992–2006 | About 13–15% profitable in a given year; **<1% predictably profitable** | [Barber et al.](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf) |
| Topstep 2025 (self-reported) | 16.8% of Combines passed; 33.3% of funded traders got any payout | [Topstep](https://www.topstep.com/blog/does-topstep-payout) |
| Industry-wide, about 300K accounts (mostly FX/CFD) | 14% passed; **7% paid** | [Finance Magnates](https://financemagnates.com/forex/analysis/exclusive-only-7-of-300000-prop-trading-accounts-achieved-payouts) |
| LLMs on technical analysis (arXiv, Jul 2026) | Some simulated outperformance, but **numerical hallucination and poor sideways-market performance** | [arXiv 2607.15414](https://arxiv.org/abs/2607.15414) |
| MFFU | **No published pass or payout rates** | — |

The takeaway: a skilled minority exists, but the base rates are brutal. LLMs struggle most in sideways markets, which are the same trading-range conditions where Brooks context is hardest to judge. Keep Claude out of the arithmetic.

## Rule engine decides, Claude reviews, you click

| Layer | Recommendation | Notes |
|---|---|---|
| **Live data** | TradingView or NinjaTrader feed (bar-close signals) | The Tradovate API needs a CME sub-vendor licence costing hundreds of dollars a month ([CrossTrade](https://crosstrade.io/blog/tradovate-api-add-on-fee-cme-license-webhook/)) |
| **Historical data** | Databento CME historical, usage-based; live Standard plan **$179/mo** (Apr 2025, unconfirmed for Dec 2026) | [Databento](https://databento.com/blog/introducing-new-cme-pricing-plans); 1-min and 5-min OHLCV is enough for Brooks |
| **Rule engine** | Python or Pine; closed-bar signals only; computes entry, stop, target and contracts | Also hard-codes all MFFU limits (see compliance table) |
| **Claude (LLM)** | Pre-session context (trend/range day, always-in, key levels, news); per-setup checklist critique; journal and post-session review; writing and refactoring code via Claude Code | Sonnet 5.5 costs $2/$10 per MTok ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)). About 5K tokens in and 500 out ≈ $0.015 per review (my arithmetic) |
| **Claude must NOT** | Size positions, override risk limits, generate stops in the latency path, or place orders | Nondeterminism breaks backtest reproducibility. Log inputs and outputs, and pin the model version and temperature |
| **Alerts** | Telegram/Discord/Pushover card: setup, entry, stop, target, contracts, $ risk, **distance to MFFU floor**, plus Claude's critique | You confirm |
| **Execution** | Manual in Tradovate, NinjaTrader or Hyperprop. Optional semi-auto later: TradingView alert → TradersPost → Tradovate behind a manual "arm" switch | MFFU supports NinjaTrader, Hyperprop, Tradovate, TradingView, Quantower and others ([MFFU platforms](https://help.myfundedfutures.com/en/articles/8528335)). **Tradovate's own API is not available to prop accounts** ([CrossTrade](https://crosstrade.io/blog/tradovate-api-add-on-fee-cme-license-webhook/)). TradersPost costs from $49/mo ([TradersPost](https://traderspost.io/pricing)) |

**Build order (revised):** (1) write the rulebook v0.1 and code three swing detectors (H2/L2 after a breakout, wedge reversal, failed breakout) with an ATR-based trend/range filter; (2) run the labeling and refinement loop on in-sample data only; (3) freeze the rules; (4) backtest on the untouched holdout with costs and the MFFU prop simulator; (5) run alerts-only on a sim for 4–6 weeks; (6) add Claude's critique and measure whether it improves results; (7) buy the evaluation. Project files: `CLAUDE.md`, `skeleton.md`, `rulebook.md`.

## Overnight and pre-NY: Globex is context, not a separate method

Brooks has no separate Asia or London method. He trades the US day-session 5-minute chart and uses the overnight (Globex) session as context. His Reversals book has a chapter on Globex, pre-market and overnight trading; this report did not review it.

- **Globex high and low:** a Brooks forum answer says one or both are tested in the day session on about 90% of days ([BTC forum](https://www.brookstradingcourse.com/support-forum/encyclopedia-of-charts-patterns/what-is-globex-range/)). That is a forum figure, not Brooks's own; treat it as a hypothesis to measure.
- **Overnight shape predicts the open:** in one 2024 report he noted that a tight bull channel on the 15-minute chart overnight means the open will likely have a lot of trading range price action rather than a trend from the open ([BTC, Sep 9 2024](https://brookstradingcourse.com/?p=217063)).
- **Big overnight legs:** big bars and legs overnight raise the odds of at least one swing in the day session ([Investing.com / Brooks](https://www.investing.com/analysis/emini-has-potential-for-big-move-up-or-down-200543478)).

**Applying his rules to MNQ overnight (my adaptation, untested):**

| Use | How |
|---|---|
| Levels | Mark the Asia high/low, London high/low, Globex high/low and the prior RTH high/low; log which get tested after 9:30 ET |
| Scalps (1:1) | Overnight is usually a trading range (about 40–50% odds), so buy low and sell high in the range, fade failed breakouts, or hold out for ≥2:1 |
| Swings (1:3) | Only after a strong breakout with follow-through (London open or news); enter on the first H2/L2 pullback; measured-move target |
| Cautions | Thin volume means worse slippage and wider stops. MFFU bans exploiting stale or unrealistic sim fills in illiquid hours |

Recommended default: **log Globex features but trade only 9:30–11:30 ET at first.** Add overnight trading only if a separate backtest supports it.

## Intraday swings: the 40% side of the trader's equation

Brooks treats swings as lower-probability trades (about 40%) that need at least 2:1 reward to risk ([BTC Trade probabilities](https://www.brookstradingcourse.com/?p=57617)). Your 1:3 clears that: at 40% and 1:3, expectancy is about +0.6R before costs. The entry mechanics are the same as for scalps (stop order 1 tick past the signal bar, stop beyond its other end); only the setup and target differ. His daily reports often say the odds favour a swing up or down in the first hour or two ([BTC](https://www.brookstradingcourse.com/?p=46124)).

| Setup that tends to become a swing | Entry | Target |
|---|---|---|
| Strong breakout with follow-through | First one- or two-leg pullback (H2/L2) | Measured move or 3R |
| Trend from the open / tight channel | Shallow pullbacks to the EMA20 | Trail or 3R |
| Wedge / three pushes, failed breakout, MTR | Second entry after the reversal signal | 3R; about 40% odds, so never 1:1 |

**Scale-out option:** exit half at 1R, move the stop to breakeven, leave the rest for 3R or the measured move. Outcomes per trade become −1R, +0.5R (breakeven runner) or +2R, which smooths streaks on a trailing-drawdown account. Backtest both the full 1:3 and the scale-out; the 40% figure is Brooks's estimate and must be measured.

## Self-learning loop before backtesting

Claude does not learn by itself between sessions. The workable version is a supervised refinement loop with versioned rules:

1. **Baseline v0.1:** `rulebook.md` with every threshold tagged *Brooks-stated*, *community proxy* or *my guess*.
2. **Label:** detectors mark setups on in-sample history; you and Claude grade each A / B / bad and log them.
3. **Refine:** Claude studies disagreements and proposes threshold changes; you approve; the version is bumped and logged.
4. **Optional ML scorer:** train a simple classifier (e.g. LightGBM) on bar features to score setup quality, on in-sample data only.
5. **Freeze, then backtest** on a holdout (e.g. the last 6 months) that was never used for labeling or refining.

**Weak labels:** Brooks's free daily reports could be compared against your detector's output to measure agreement, subject to the site's terms of use. **Main risk:** refining on the data you backtest on. Never let the holdout touch the loop.

**Claude tools that fit:** a custom skill holding the rulebook (consistent judgment across sessions); Claude Code for the Python project; a scheduled daily task to run detectors and log disagreements; a Sheets artifact as the label log; a Dashboard artifact for per-setup win rate, average R and agreement.

## Size at $100–$200 risk on Pro 50K

**Pro 50K (official, rules effective Nov 23, 2026)** ([MFFU Pro plan](https://help.myfundedfutures.com/en/articles/17573707-comprehensive-look-into-redesigned-pro-plan))

| Rule | Value |
|---|---|
| Target / max loss | $3,000 / **$2,000 EOD** (EOD trailing on Live); locks at $50,100 after first payout |
| Daily loss limit | None |
| Consistency / minimum days | 50% (evaluation only) / 2 days |
| Contracts | Eval: 3 minis / 30 micros. Live: 2. Sim Funded: page reads "3 mini/3 micro" (**likely a typo; verify**) |
| Payouts | 80/20 split; after 14 days once the $2,100 buffer is cleared; $100K lifetime cap |
| Price | **Not on the official page; verify** |

**Studio $5K/$10K (third-party only; the official page would not load):** $200/$400 **static intraday** max loss, no target, 80% split ([PipBack](https://pipback.com/firms/myfundedfutures/accounts/studio)). The "Studio Instant 004/005" naming and the **4/8 micro limits are unverified**.

Contract maths: MNQ is $2/point ($0.50/tick) and MES is $5/point ($1.25/tick) (standard CME specs; confirm with CME). Contracts = floor(risk $ ÷ (stop points × $/point)), with 1–2 ticks of slippage added to the stop. Budget about **$1.00 round-turn commission per micro** plus 1 tick of slippage per side ([DamnPropFirms](https://damnpropfirms.com/trading-guides/futures-commissions-explained-what-you-actually-pay/)). On MNQ that is about $2 per contract, which eats roughly 10% of R on a 10-point stop. A 60% 1:1 scalp at +0.20R gross drops to about +0.10R net.

**Monte Carlo against Pro 50K** (researcher's own simulation, not sourced data: 20,000 paths, 2 trades/day, 60 days, $8 friction per trade, consistency rule not modelled):

| System | $100 risk | $200 risk | $300 risk | Losing streak to expect (100 trades) |
|---|---|---|---|---|
| 1:1 @ 60% | — | **73% pass** | 78% pass | ≥6 losses: 21% |
| 1:1 @ 55% | — | 33% pass | 48% pass | ≥6 losses: 37% |
| 1:3 @ 35% | **73% pass** | 76% pass | — | ≥10 losses: 37% |
| 1:3 @ 30% | 31% pass | 50% pass | 44% pass | ≥10 losses: 58% |
| 1:1 @ 50% (no edge) | — | — | 19% pass | — |

Use **$150–$200 per trade for 1:1** and **$100–$150 for 1:3**. Ten straight losses at $200 equals the whole $2,000 drawdown. Cut size after 3–4 consecutive losses, and size against the *current* distance to the floor, because intraday equity can breach it. On Studio $5K, risk about **$40–50 per trade**: 1 MNQ on a 20-point stop, or 1–2 MES on a 4–5 point stop. At marginal edges (1:1 at 55%, 1:3 at 30%), no risk size gets you much past a coin flip.

## Backtest with costs and prop rules simulated

These practices are standard, not sourced from the notes. Use bar-based Python (e.g. [backtesting.py](https://kernc.github.io/backtesting.py/)) for rule discovery, and TradingView Strategy Tester or NinjaTrader for alert parity. Signal only on closed bars. Split in-sample and out-of-sample by time, and walk forward. Charge 1 tick per side on stops (stress test at 2 ticks) plus $1.00–$1.40 round-turn. Brooks warns that markets change regime and that backtests can hinge on one or two huge wins ([BTC Q&A 2015](https://www.brookstradingcourse.com/?p=39881)), so **re-run each test without the top 1–2 trades** and report results by regime. Measure p for each setup and each regime, then require p·R > (1−p) after costs. Finally, bootstrap the *actual* R-multiples through a prop simulator that includes the EOD trailing floor, intraday breach, 4:10 PM flat, news blackout and the 50% consistency rule. Report pass/fail/timeout odds rather than Sharpe. Brooks's free daily Emini reports (about 3,000 annotated posts) could serve as weak labels for checking detector accuracy, but check the terms of use first ([BTC blog](https://www.brookstradingcourse.com/blog/)).

## Automation is allowed; sim exploitation and hedging are not

| Rule (official unless noted) | Hard-code as |
|---|---|
| Automation allowed if it doesn't exploit sim fills; HFT banned ([Fair Play](https://help.myfundedfutures.com/en/articles/8444599-fair-play-and-prohibited-trading-practices)) | Cap at about 5 trades/day. No stacked same-price limits, no tight-bracket scalps that rely on zero sim slippage, no thin hours or back months |
| No hedging, including NQ vs. MNQ ([Fair Play](https://help.myfundedfutures.com/en/articles/8444599-fair-play-and-prohibited-trading-practices)) | Block opposite positions across all linked accounts |
| No copying *other traders*, no shared devices; copying your own accounts is allowed ([Copy trading](https://help.myfundedfutures.com/en/articles/10771500)) | Single-user, single-device setup |
| Tier-1 news (FOMC, minutes, NFP, CPI) **banned on Pro Sim Funded**, allowed in evaluation; no positions *or working orders* from T−2 to T+2 minutes ([News policy](https://help.myfundedfutures.com/en/articles/8230009)) | Calendar-driven blackout that cancels orders at T−2 |
| Auto-flatten at 4:10 PM EST; **no auto-flatten on holiday half-days** ([Trading hours](https://help.myfundedfutures.com/en/articles/9558251-permitted-times-to-trade)) | Flatten by 4:00 PM ET; holiday calendar |
| Breach means termination and confiscated profits; passed evaluations are reviewed ([Fair Play](https://help.myfundedfutures.com/en/articles/8444599-fair-play-and-prohibited-trading-practices)) | Keep a full audit log of signals and orders |
| *Third-party only:* "human oversight required," "200+ trades/day = HFT" ([TradersPost](https://blog.traderspost.io/article/automate-my-funded-futures-with-traderspost)) | Not MFFU text, but human-confirm execution satisfies even this stricter reading |

Still unverified: the official Pro 50K price, Studio Instant naming and micro limits, the Sim Funded contract cap, whether consistency rules apply on Studio, and whether NinjaTrader licensing costs extra on MFFU.

## Conclusion

The best use of Brooks here is as a **vocabulary for a narrow, testable rule set**, not an attempt to automate Al Brooks. Two or three mechanical setups, with ATR-scaled targets and measured hit rates, are worth more than a full "Brooks AI." Claude adds the most value where Brooks says the edge lives and where code fails: context review and disciplined journaling. That value has to be shown in a logged, replayable filter test, not assumed.

The biggest risk is not MFFU compliance, which human-confirmed, bar-close trading already clears. It is spending evaluation fees on an edge that dies after costs, or one that only exists because the rules were tuned on the same data they were tested on. Focus the first version on **NY-session intraday swings at 1:3 (or scaled out)**, use Globex only as context, refine through the versioned labeling loop, and freeze before testing. Treat a positive, holdout, cost-loaded expectancy as the gate for buying the Pro 50K. Move to Studio only once the system's worst realistic losing streak fits inside $200.
