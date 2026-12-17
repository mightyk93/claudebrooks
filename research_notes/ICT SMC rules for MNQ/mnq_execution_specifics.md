# MNQ execution specifics for an ICT/SMC 5m-entry / 15m+1h-map strategy under MFFU Pro 50K constraints

Research date: 2026-12-17. Times are America/New_York. Network note: tradingview.com, traderssecondbrain.com and holdouttrading.com could not be reached from this session, so claims from those sites come from search-result snippets only and were not read in full. help.myfundedfutures.com could be fetched directly. Unless a finding says it rests on data, treat practitioner and vendor claims as **unverified**.

## 1. MNQ contract facts, volatility, sessions, liquidity and news behaviour

### Takeaway
The MNQ specs are fixed and confirmed: $2 × Nasdaq-100, 0.25-point tick = $0.50, nearly 24-hour trading. I found no primary source for NQ volatility. Blog estimates for the daily range cluster at 150–400 NQ points in 2025–26, rising to 450–700 when VIX is 20–30, and I found no published 5m/15m/1h ATR. The strategy should compute ATR itself from bar data instead of hard-coding point values.

### Cited Findings
- MNQ = $2 × Nasdaq-100 index, minimum tick 0.25 index points ($0.50/tick), 1/10th the size of the E-mini NQ (NQ = $20/pt) — [CME contract specs](https://cmegroup.com/trading/equity-index/us-index/micro-e-mini-nasdaq-100_contractSpecs_futures.html); [CME Micro E-mini FAQ](https://www.cmegroup.com/education/frequently-asked-questions-micro-e-mini-equity-index-futures.html); [NinjaTrader MNQ explainer](https://ninjatrader.com/futures/blogs/what-are-micro-e-mini-nasdaq-100-futures-mnq/)
- Trading hours: Sunday 5 p.m. CT to Friday 4 p.m. CT (= Sun 18:00 ET to Fri 17:00 ET), with a daily maintenance halt from 17:00 to 18:00 ET (stated in CME's options FAQ; confirm it applies to futures) — [CME Micro E-mini FAQ](https://www.cmegroup.com/education/frequently-asked-questions-micro-e-mini-equity-index-futures.html); [CME FAQ: options on Micro E-mini](https://www.cmegroup.com/education/articles-and-reports/faq-options-on-micro-e-mini-s-p-500-and-nasdaq-100-futures.html)
- Quarterly H/M/U/Z cycle. Expiring contracts stop trading at 8:30 a.m. CT on the 3rd Friday of the contract month. The roll matters for continuous-contract backtests — [CME Micro E-mini FAQ](https://www.cmegroup.com/education/frequently-asked-questions-micro-e-mini-equity-index-futures.html)
- NQ daily range estimates (all blogs, **unverified**): "150–300 points" / "250–400" / "200–450"; one comparison table gives "~200–400 points" for 2025 — [TradeDisciple](https://tradedisciple.com/blog/nq-futures-day-trading-strategy-today); [mrtrader.io](https://mrtrader.io/blog/nq-futures-trading-guide); [LS Trades Academy](https://www.lstradesacademy.com/blog/nq-futures-vs-es-futures-day-traders)
- Range by volatility regime (**unverified** rule of thumb): 200–300 points at VIX 12–15, 300–450 at VIX 15–20, 450–700 at VIX 20–30. Expected daily move ≈ (VXN/√252) × NQ price — [volatilitybox](https://volatilitybox.com/research/nq-futures-volatility/) (snippet only)
- Daily ATR "commonly 250–400 points" when NQ is near 23,000 — [algoindex](https://algoindex.com/market-outlook/what-are-nq-futures-nasdaq-100-trading-guide) (**unverified**, no averaging window given)
- Typical intraday NQ move "often 100–300 NQ points", compared with 10–40 for ES — [CrossTrade](https://crosstrade.io/learn/futures-trading/nq-futures-explained) (**unverified**)
- 5-minute NQ candles "can cover 30–50 points in a single bar during high-volatility sessions" — [TradeDisciple](https://tradedisciple.com/blog/nq-futures-day-trading-strategy-today) (**unverified**, the only 5m-scale figure found)
- Snapshot 1-day options-implied expected move of ±414.2 pts (one point in time, not an average) — [FlashAlpha NQ](https://flashalpha.com/futures/nq)
- Edgeful cites an NQ overnight-session ATR of "393.89" over the last six months (the units on the page are ambiguous: it is written as "$" but may be points) — [edgeful NQ guide](https://www.edgeful.com/blog/posts/nq-futures-trading) (snippet only)
- Liquidity by time of day: CME's 2025 liquidity article measures top-of-book depth once per second in 15-minute intervals. It shows depth falling before the April 2025 tariff volatility (for ES, not NQ) and argues that fill quality fell less than depth alone suggests — [CME: Reassessing Liquidity](https://www.cmegroup.com/articles/2025/reassessing-liquidity-beyond-order-book-depth.html)
- 08:00–09:30 ET: "8:30 data can move NQ violently" and spreads are "still thinner than regular-session" — [test-max blog](https://test-max.com/blog/best-time-to-trade-futures/) (**unverified**, no data)
- A TradingView "Volatility Time Windows" script scores time slots relative to an average hour (1.00 = average, 1.50 = 50% more), which confirms a strong hour-of-day volatility shape — [TradingView script](https://www.tradingview.com/script/JBdw9O9S-Volatility-Time-Windows/) (snippet only)

### Inferences
- With NQ's daily range at roughly 200–400 points, a 5m ATR during RTH is plausibly in the low tens of points and a 1h ATR around 50–100+. These are guesses, not sourced, and the backtest should measure them. Stops sized as a multiple of ATR(14) on the entry timeframe will carry across the 2021–2026 regimes better than fixed points. NQ roughly doubled in price over the period (about 11k at the 2022 low to about 23k+), so fixed point stops shrink in percentage terms.
- MNQ economics: 1 point = $2/contract. Round-trip cost per contract ≈ $1.20 commission + 1 tick of slippage ($0.50), about $1.70 total. If slippage hits both entry and exit, it is about $2.20. At 3 MNQ, a 15-point stop risks $90 plus about $5–7 in costs.
- Session structure for the backtest: Globex open 18:00, Asia ~18:00/20:00–00:00, London ~02:00/03:00–05:00, NY AM killzone ~07:00/08:30–11:00, RTH 09:30–16:00, NY lunch ~12:00–13:30, PM session 13:30–16:00. The session boundaries are ICT convention, not exchange facts.
- 08:30 releases (CPI, NFP, PPI, claims) and 10:00 releases (ISM, JOLTS, consumer sentiment) should be treated as volatility shocks. Options: (a) block entries from ~5 min before to ~5–15 min after Tier-1 prints, or (b) use them as the "manipulation" leg that a post-release sweep-and-MSS setup reacts to. Practitioners do both.

### Gaps
- No primary-data (CME or exchange) figures for NQ/MNQ ADR or 5m/15m/1h ATR by year for 2021–2026. They need to be computed from our own bar data. The CME files "NQ-2020-to-2024" and "NQ-2024-to-present" showed up in search but were not opened. They look like clearing/margin history, not volatility statistics.
- No NQ-specific bid/ask, depth or slippage data by time of day or around 08:30/10:00. The CME research covers ES only.
- No MNQ-vs-NQ book-depth comparison found. MNQ is assumed to be liquid enough for 3 contracts, which is reasonable but unverified here.

## 2. Named ICT NQ models: mechanics, stops, R targets, claimed win rates

### Takeaway
All the named ICT models are variations of one sequence: a liquidity sweep or Judas swing, then a market structure shift with displacement, then entry in the FVG (or order block, breaker or inverse FVG) the displacement leaves, inside a killzone, targeting opposing liquidity at a minimum of about 2R. ICT publishes no audited statistics, and the independent backtests I found are mixed or negative after costs.

### Cited Findings
- 2022 Mentorship model: liquidity sweep → market structure shift with displacement → entry on the FVG left behind, inside the London/NY killzones. The FVG is the final step, not the trigger — [ictkillzone.com](https://www.ictkillzone.com/ict-2022-model); [AlgoKings](https://www.algokings.net/learn/ict-2022-model/); [TradingFinder](https://tradingfinder.com/education/forex/ict-mentorship-2022-model/)
- The 2022 mentorship combines these components into named models such as the Silver Bullet and Unicorn. The array left by displacement "is usually an FVG, but sometimes an order block, inverse FVG, or breaker" — [ictkillzone.com](https://www.ictkillzone.com/ict-2022-model); [crypoptionhub](https://crypoptionhub.com/ict-mentorship-2022/)
- Judas swing: an initial false move that runs prior highs/lows against the intended direction (for a long, price first sweeps a low). Community notes say the 09:30 open move is often a Judas swing — [ictkillzone.com](https://www.ictkillzone.com/ict-2022-model); [TanjaTrades notes via ForexFactory](https://www.forexfactory.com/attachment/file/4435106?d=1681044827)
- One illustrative NQ 2022-model example puts the stop beyond the Judas-swing wick, a 79-point stop. It is a single example, not a standard — [ictkillzone.com](https://www.ictkillzone.com/ict-2022-model)
- Silver Bullet: NY AM window 10:00–11:00 ET (also cited: London 03:00–04:00 and PM 14:00–15:00, i.e. three one-hour windows). It needs a prior sweep of an obvious level, then entry on an FVG. Stop goes beyond the sweep extreme, target is the opposing liquidity, and the trade is skipped if it doesn't offer at least 2:1 — [theinnercircletraders.com](https://www.theinnercircletraders.com/ict-silver-bullet-strategy/); [eltraderfinanciado](https://www.eltraderfinanciado.com/en/blog/ict-killzones); [chartinglens](https://chartinglens.com/blog/ict-silver-bullet-strategy)
- Alternative stop convention: "beyond the swing that created the FVG" (tighter than the sweep extreme) — [vizdumb](https://vizdumb.com/ict-scalping-strategy-nq-es/)
- Some guides give a minimum target of "10 points in indices" for the Silver Bullet — [TMGM](https://www.tmgm.com/en/academy/trading-academy/silver-bullet-strategy)
- A Silver Bullet backtest on micro futures reported a **median stop of 14 index points on MNQ** (3.5 on MES), and the strategy "lost money in all 10 tests, after trading costs" — [BacktestingMax](https://www.backtestingmax.com/backtests/ict-silver-bullet) (vendor test, method not reviewed)
- GBB's Silver Bullet study on NQ/ES/YM/GC found the Silver Bullet hours were no better than other hours on ES, NQ or YM — [TradingView GBB script](https://www.tradingview.com/script/teL2dDvS-Silver-Bullet-GBB/) (snippet only, page blocked)
- Trader's Second Brain replayed one YouTube video's NQ Silver Bullet rules on 3 years of real prices and **lost money**. The "first FVG after 10:00" variant on Nasdaq-100 **made money** — [TSB first-FVG-after-10am](https://traderssecondbrain.com/strategies/ict-silver-bullet-first-fvg-after-10am); [TSB previous-hour-sweep](https://traderssecondbrain.com/strategies/ict-silver-bullet-previous-hour-sweep) (snippets only, pages blocked; exact trade counts and win rates not retrieved)
- "ICT models have no audited statistics", including the Silver Bullet — summary of review sources in search results ([chartinglens](https://chartinglens.com/blog/ict-silver-bullet-strategy) / [TMGM](https://www.tmgm.com/en/academy/trading-academy/silver-bullet-strategy))
- One MNQ Silver Bullet indicator uses fixed-dollar risk, with a default stop of about 100 MNQ points. That is a tool default, not a convention — [TradingView Silver Bullet Indicator](https://in.tradingview.com/script/KlVoZqPC-Silver-Bullet-Indicator/) (snippet only)
- Frequency guidance: one NQ scalping guide caps the day at "2 maximum — Silver Bullet OR Judas, not an all-day hunt" — [vizdumb](https://vizdumb.com/ict-scalping-strategy-nq-es/)

### Inferences
- A backtestable common core: (1) a 1h/15m draw-on-liquidity map (PDH/PDL, overnight/London H/L, unfilled 1h/15m FVGs); (2) a sweep of a mapped level inside a killzone; (3) a 5m MSS with displacement (body close beyond the most recent swing, with an FVG created); (4) a limit entry at the FVG (edge or 50% "consequent encroachment"); (5) stop beyond the sweep extreme or beyond the FVG-creating swing; (6) target = next opposing liquidity, with the trade skipped if that is under 2R.
- Unicorn = breaker block overlapping an FVG; NY open reversal = Judas swing at 09:30–10:00 that reverses after sweeping a pre-market level; London H/L sweep = NY session runs the London high or low and then MSSes. I found no independent stats on any of these.
- The independent evidence points to the specific mechanical definition and the costs deciding outcomes. A 14-point median MNQ stop means costs (~$1.70–2.20 per contract RT ≈ 0.85–1.1 pt) take about 6–8% of 1R, which is a real drag on a 2R system with a ~40% win rate.

### Gaps
- No reliable source for claimed win rates by named model on NQ. Marketing figures exist but aren't citable.
- No precise published mechanics for the Unicorn, NY open reversal or London sweep models on NQ beyond the general description.
- The TSB and GBB result tables couldn't be read because the hosts are blocked in this session. tradingview.com, traderssecondbrain.com and holdouttrading.com would need to be allowed to verify them.

## 3. Practitioner reports on NQ/MNQ: stop distance, volatility scaling, setups per week, filters

### Takeaway
The only quantitative NQ stop figure I found is a 14-point median MNQ stop from one Silver Bullet backtest. Practitioner guidance places stops structurally (beyond the sweep wick or the FVG swing) rather than at a fixed size, limits trading to one or two setups a day in killzones, and avoids high-impact news. I found no sourced setups-per-week figure.

### Cited Findings
- Median MNQ Silver Bullet stop: 14 points — [BacktestingMax](https://www.backtestingmax.com/backtests/ict-silver-bullet)
- Structural stop placement (sweep extreme vs. FVG-creating swing) — [theinnercircletraders.com](https://www.theinnercircletraders.com/ict-silver-bullet-strategy/); [vizdumb](https://vizdumb.com/ict-scalping-strategy-nq-es/)
- One worked 2022-model NQ example had a 79-point stop, which shows how wide sweep-extreme stops get on volatile days — [ictkillzone.com](https://www.ictkillzone.com/ict-2022-model)
- Max 2 scalps per day, Silver Bullet or Judas only — [vizdumb](https://vizdumb.com/ict-scalping-strategy-nq-es/)
- With a 10-point MNQ stop, 1 contract ≈ $20 (~1% of a $2,000 drawdown) and 3 contracts ≈ $60 (~3%); "1–2 MES or MNQ, not 5, on a 50K" — [comborb NQ prop guide](https://comborb.com/how-to-pass-prop-firm-nq) / prop-guide search summary (**unverified**; one source in the same search wrongly said $200 per MNQ for 10 points)
- Edgeful finds that NQ prior-day statistics vary by day of week — [edgeful prev-day range](https://www.edgeful.com/blog/posts/previous-days-range-trading-mistake) (snippet only)

### Inferences
- Volatility scaling: because the daily range roughly doubles from a VIX-12 to a VIX-25 regime (Section 1), a fixed 14-point stop will be too tight in 2022-style conditions and loose in 2023–24 low-vol regimes. A rule such as stop = max(structural, 0.5–1.0 × ATR14 on 5m), with a hard cap (e.g., 25–40 MNQ points) beyond which the trade is skipped, keeps per-trade dollar risk bounded under the prop drawdown.
- Common filters worth testing: no entries ±5–15 min around Tier-1 08:30/10:00/14:00-FOMC releases (MFFU funded accounts ban T1 news trading anyway, see Section 4); skip 12:00–13:30 lunch; optionally skip Monday Asia/pre-London and Friday afternoons. These are commonly repeated practitioner filters, but I found no sourced data on their value.
- With 1–2 killzone attempts per day, expect roughly 3–8 qualifying setups a week. This is an inference, not sourced, and should be measured in the backtest.

### Gaps
- r/InnerCircleTraders, r/FuturesTrading and Futures.io threads weren't retrievable through search here. I have no direct practitioner quotes on stop sizes or setups per week.
- No data on how filters (news, Monday/Friday, lunch) affect NQ ICT-model expectancy.

## 4. Prop-firm fit: MFFU Pro 50K rules, risk per trade, contract counts, why traders fail

### Takeaway
MFFU Pro 50K evaluation (redesigned, effective for evaluations from 2026-11-23): $3,000 target, $2,000 EOD max loss limit, no daily loss limit, 50% consistency (largest day ≤ $1,500 against the target), 2 trading days minimum, 3 minis / 30 micros, T1 news allowed in evaluation but **not** in sim-funded. Risk-management guidance converges on roughly ≤10% of the drawdown per trade (≤ $200). Trailing-drawdown mechanics and oversizing are the most cited reasons traders fail.

### Cited Findings
- Pro 50K evaluation: $3,000 profit target; $2,000 "Maximum Loss Limit (EOD)"; no daily loss limit; 3 mini / 30 micro max; 50% consistency; 2-day minimum (1 for the One Day variant); T1 news trading **Yes** — [MFFU: Redesigned Pro Plan](https://help.myfundedfutures.com/en/articles/17573707-comprehensive-look-into-redesigned-pro-plan) ("updated this week", effective Nov 23, 2026)
- Pro 50K sim-funded: 80/20 split; $2,000 EOD MLL, which moves to $50,100 and stays static after the first payout; no DLL; no consistency; T1 news trading **not allowed**; $2,100 payout buffer; payouts 14 calendar days after the first trade; $1,000 minimum request. The page lists max contracts as "3 mini / 3 micro", which looks like a typo, so check it. Live: 2 contracts max, −$2,000 EOD trailing — [MFFU: Redesigned Pro Plan](https://help.myfundedfutures.com/en/articles/17573707-comprehensive-look-into-redesigned-pro-plan)
- One Day add-on: $4,000 target, no consistency rule — [MFFU: Pro Plan 1Day Addon](https://help.myfundedfutures.com/en/articles/12879226-pro-plan-1day-addon); [MFFU Redesigned Pro](https://help.myfundedfutures.com/en/articles/17573707-comprehensive-look-into-redesigned-pro-plan)
- Consistency rule: the best single day is capped relative to total evaluation profit. 50K example: $3,000 target → max $1,500 in one day. Going over the cap **does not breach** the account; the trader just keeps trading more days until the ratio is satisfied. Pro = 50%, Rapid EOD = 30%, Rapid Intraday = 50% — [MFFU: Consistency Rule](https://help.myfundedfutures.com/en/articles/11994562-consistency-rule-at-my-fundedfutures) (dated Sep 25, 2026; it doesn't say whether the denominator is the target or actual profit once profit exceeds the target)
- For comparison, Rapid EOD 50K: $3,000 target, $2,000 EOD MLL, 30% consistency, 4-day minimum. Sim-funded trailing MLL locks at $100 above the starting balance (i.e., $50,100) — [MFFU: Rapid EOD 50k](https://help.myfundedfutures.com/en/articles/16158363-rapid-eod-50k-a-comprehensive-look) (Aug 24, 2026)
- Third-party summaries agree on Pro = EOD trailing in eval and funded, 4% ($2,000) trailing, 6% target, 50% eval consistency — [phidiaspropfirm](https://phidiaspropfirm.com/education/myfundedfutures-pro-plan); [thetrustedprop](https://thetrustedprop.com/blogs/my-funded-futures-pro-challenge-explained) (affiliate sites; MFFU help centre takes precedence)
- Risk per trade: on a 50K with a $2,000 trailing drawdown, risking more than $200 per trade (10% of the drawdown) is "aggressive" — [zen-trader Apex guide](https://www.zen-trader.com/blog/how-to-pass-apex-trader-funding) (**practitioner opinion**)
- Why traders fail: the trailing drawdown ratchets up with profits, so a normal pullback breaches it. Intraday trailing (unrealized gains move the floor) is harsher than EOD. Oversizing/sizing inconsistency is the most cited behavioural cause, followed by overtrading and revenge trading — [listofpropfirms](https://listofpropfirms.com/why-traders-fail/); [emergeprofit](https://emergeprofit.com/en/why-traders-fail-prop-firms/); [zen-trader](https://www.zen-trader.com/blog/how-to-pass-apex-trader-funding)
- The "90–95% fail" industry figure comes from marketing-style blogs and is **not independently verified** — [fortraders](https://fortraders.com/blog/the-truth-about-prop-trading-firms-what-no-one-tells-you)

### Inferences
- Sizing at max 3 MNQ: the risk per trade is 3 × $2 × stop_pts + costs. A 10-point stop ≈ $60 (3% of the $2,000 MLL), 15 points ≈ $90 (4.5%), 25 points ≈ $150 (7.5%), 33 points ≈ $200 (the 10% "aggressive" line). At this size the strategy cannot breach the MLL in one trade and needs about 22 consecutive 15-point losers to fail. It is **profit-target-limited, not drawdown-limited**. At +2R = $180/trade, reaching $3,000 needs about 17 net winning-trade equivalents, i.e., likely several weeks.
- That makes the 3-MNQ cap the binding constraint on speed. The firm allows up to 30 micros in evaluation, so the strategy's own sizing policy, not MFFU, sets the 3-MNQ cap. The project's own rule (CLAUDE.md: all-in risk ≤ min($150, distance-to-floor ÷ 12), max 3 MNQ) sits inside the ≤ $200 practitioner line. At 3 MNQ, $150 all-in allows a stop of about 24 MNQ points (3 × $2 × 24 = $144 + about $5–7 in costs). Stops wider than that force 2 or 1 contracts (≤ about 36 or ≤ about 73 points). So the ATR-based stop cap directly determines size, and the backtest should report the distribution of contracts per trade.
- The 50% consistency rule binds only if one day exceeds $1,500. At 3 MNQ that needs about 250 points of net favourable movement in a day, which is unlikely. So consistency is effectively non-binding at this size, but the backtest should still enforce it.
- EOD trailing means intraday open-profit swings don't raise the floor. Only the closing balance does. The backtest should trail the MLL on end-of-day balance (eval), with a lock at $50,100 after the first payout (funded).
- Sim-funded bans T1 news trading. To keep one rule set for eval and funded, apply a news blackout (CPI, NFP, FOMC, PCE etc.) in both. MFFU's exact blackout window wasn't retrieved.

### Gaps
- MFFU's exact definition of "T1 news" and the minute-window restriction for funded accounts weren't retrieved.
- Whether the eval MLL trails from the start or locks at some level wasn't stated in the Pro article. The Rapid EOD article states a $50,100 lock for funded only.
- No sourced data on what risk per trade successful MFFU/Apex 50K traders actually use; only opinion pieces.

## 5. Most-watched NQ liquidity levels: PDH/PDL, overnight/Asia/London ranges, weekly open, NDOG/NWOG, round numbers

### Takeaway
Prior-day high/low (RTH and 24h variants), overnight/London/Asia session extremes and the NDOG/NWOG opening gaps are the standard ICT reference levels on NQ. The limited quantitative evidence I found supports PDH/PDL as relevant (breaks bias the close; sweep-and-reclaim at RTH PDH/PDL showed a small positive edge in 2023–26), while other sweep types tested negative in one backtest. I found no NQ statistics for the London/Asia range or round numbers.

### Cited Findings
- NQ (1 year, via edgeful, secondhand): the day closed green 71% of the time when the previous day high broke, and red 67% when the previous day low broke — [Trader Diego on X](https://x.com/TraderDiegoX/status/1877749565040013352) (**unverified**, about 2 years old)
- Edgeful on YM: green close 67% on a PDH break, red 62% on a PDL break, with "previous day" = the previous NY session (RTH) range. Statistics vary by day of week — [edgeful](https://www.edgeful.com/blog/posts/previous-days-range-trading-mistake)
- NQ: opening above the prior-day midpoint → prior high touched 67% of the time; opening below → prior low touched 58% — [edgeful inside-day study](https://www.edgeful.com/blog/posts/inside-day-in-trading-breakout-data)
- NQ, 2,515 daily sessions: when the PDH was swept (taken and closed back inside), the next close was lower 46.9% of the time, against a 43.6% base rate. That is a weak edge — [getalphacharts NQ previous-session sweep](https://getalphacharts.com/nq-previous-session-sweep)
- NQ backtest: sweep-and-reclaim at the prior day's **RTH** high/low was positive in 2023–2026 (about **+0.07R per trade**); **other sweep types lost money** — [Holdout Trading: Liquidity Sweeps & ERL→IRL on NQ](https://holdouttrading.com/learn/liquidity-sweep-backtest/) (snippet only, page blocked)
- Probability tables for NQ/ES taking out the PDH/PDL exist — [pitmate](https://pitmate.io/odds/prior-day-high-low); [tradingstats.net PDH/PDL probability](https://tradingstats.net/pdh-pdl-sweep-probability/) (not read)
- NDOG = gap between the 17:00 ET close and the 18:00 ET reopen; NWOG = gap between Friday's 17:00 ET close and Sunday's 18:00 ET open. They are reference/support-resistance zones and context, **not standalone signals**, and do not always fill. Some tools split ETH and RTH versions. Definitions of "consequent encroachment" for these gaps conflict between sources — [Equiti NDOG/NWOG](https://www.equiti.com/uae-en/news/trading-ideas/ndog-nwog-ict-trading-new-day-new-week-opening-gaps/); [LuxAlgo NWOG](https://www.luxalgo.com/library/concept/new-week-opening-gap.md); [MQL5 blog](https://www.mql5.com/en/blogs/post/783807)

### Inferences
- Priority for the 1h/15m map: (1) PDH/PDL on RTH (the only level with a positive sweep-reclaim result found); (2) overnight (18:00–09:30) high/low and London (02:00/03:00–05:00) high/low; (3) Asia range high/low; (4) the week's opening price and NWOG; (5) NDOG and the 00:00 ET midnight open (ICT "true day open") as premium/discount references; (6) unfilled 1h/15m FVGs as draws on liquidity. Round numbers (every 100 NQ points) are widely watched, but I have no data on them.
- Because the one sourced edge is small (+0.07R) and other sweep types were negative, the backtest should treat each level type as a separate, toggleable feature and measure expectancy per level type after costs before combining them.
- The RTH-versus-24h definition of "previous day" materially changes the statistics, so the strategy must fix one definition (RTH 09:30–16:00 PDH/PDL recommended, given the Holdout result) and use it consistently.

### Gaps
- No NQ statistics on London/Asia high/low sweeps during the NY session, midnight-open behaviour, NWOG/NDOG fill rates or round-number reactions.
- The Holdout Trading and getalphacharts methodologies (stops, targets, costs) couldn't be verified because of blocked hosts or because they weren't fetched.
