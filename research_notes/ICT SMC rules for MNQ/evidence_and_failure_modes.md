# Independent Evidence on ICT / SMC Edge After Costs (Index Futures Focus) and Documented Failure Modes

_Research date: 2026-12-17. Method note: Web search worked, but this session could not fetch full pages from papers.ssrn.com, tradeify.co, statoasis.com and thortradecopier.com (blocked by the network allowlist). Several figures below therefore come from search-result excerpts of those pages, not from full-text reading. Each such item is marked **[excerpt]**. Treat them as needing confirmation against the original before they are quoted as final._

---

## 1. Academic papers, theses and preprints testing ICT/SMC concepts

### Takeaway
No peer-reviewed journal article tests ICT/SMC rules on index futures. The most rigorous direct test, an unreviewed 2026 SSRN preprint on four FX pairs, finds **no evidence that ICT/SMC concepts work as literally taught**. It reports that at least one canonical reversal pattern (CHoCH + FVG retrace) performs better faded, and a secondary source says it finds sweeps signal continuation, not reversal. The other academic items describe feature definitions or metrics and are not after-cost trading tests.

### Cited Findings
- **Mahadzva, "Smart Money or Costly Folklore? A Systematic Evaluation of ICT/Smart-Money-Concepts Trading Rules in G10 FX" (SSRN abstract 7430998, ~July 2026, independent researcher, unreviewed preprint).** It tests six "mechanically well-defined, independently designed" ICT/SMC rules on EURUSD, GBPUSD, AUDUSD and USDJPY across intraday timeframes, using walk-forward, bootstrap, permutation and holdout tests. Abstract: "We find no evidence that ICT/SMC concepts work as literally taught." A search summary says a Change of Character confirmed by an FVG retracement works in reverse (i.e. should be faded) **[excerpt]** — [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7430998)
- A secondary review describes that preprint as "the most systematic test we found, an unreviewed 2026 preprint," and says it reports "liquidity sweeps signal continuation, the opposite of the textbook reversal" **[excerpt; not verified against the PDF]** — [Thor Trade Copier](https://thortradecopier.com/blog/does-ict-smart-money-concepts-work)
- Some secondary sources call the Mahadzva paper peer-reviewed. The SSRN listing shows it as a preprint, so treat it as **unreviewed** — [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7430998)
- Per-rule statistics (Sharpe, hit rate, p-values) and the cost assumptions of the Mahadzva paper could **not** be retrieved (SSRN blocked) — see Gaps.
- The same secondary review reports a Crossref search in late September 2026 that found **no peer-reviewed journal article** testing ICT/SMC concepts, only the two SSRN preprints **[excerpt]** — [Thor Trade Copier](https://thortradecopier.com/blog/does-ict-smart-money-concepts-work)
- **Kondapally, "Quantifying Fair Value Gaps: A Novel Metric for Price Reaction Prediction in Financial Markets" (SSRN 6032676, ~Aug 2025).** It proposes a "Degree of FVG" (gap slope in price units/second) over 32,202 FVG events in 4 asset classes. Claim: "FVGs with degrees ≤ 0.00015 price units/second generate 3.2× stronger reactions than steeper FVGs (p < 0.001)." This measures price reaction and is not an after-cost trading test **[excerpt]** — [SSRN PDF](https://papers.ssrn.com/sol3/Delivery.cfm/6032676.pdf?abstractid=6032676&mirid=1)
- **Informatica 50 (2026) 167–180, doi:10.31449/inf.v50i13.12899.** A pipeline derives rule-based SMC/ICT features (liquidity sweeps, BOS/CHoCH, FVGs, order blocks) from **hourly XAUUSD** bars and trains classifiers to estimate how likely a setup is to succeed. The abstract says these concepts "are typically presented in an informal manner and lack rigorous statistical validation, standardized definitions, or reproducible evaluation protocols." The excerpt gives predictive accuracy only as "comparable", with no numbers **[excerpt]** — [Informatica](https://www.informatica.si/index.php/informatica/article/download/12899/6712)
- A student/academy-style "Smart Money Concept" paper exists on Academia.edu and in IJNRD. These are descriptive and contain no statistical testing that I could see — [Academia.edu](https://www.academia.edu/127427373/SMART_MONEY_CONCEPT); [IJNRD](https://www.ijnrd.org/papers/IJNRD2411009.pdf)

### Inferences
- The academic base is thin, recent and unreviewed. The one rigorous preprint is negative and covers FX, not NQ/ES. Because it is FX-only, it cannot be read as proof that ICT/SMC fails on MNQ. But nothing positive and rigorous exists to set against it.
- If the "sweeps → continuation" result holds, it matches the Osler stop-cascade literature (Section 3). That reverses the core ICT sweep-reversal trade.

### Gaps
- Mahadzva's full per-rule results, cost model, timeframe list and sample period (SSRN full text could not be fetched).
- Kondapally's asset classes, data period and whether results survive costs.
- Informatica paper's accuracy/backtest figures.
- No academic test specific to killzones / Silver Bullet / Power of Three / OTE was found.
- No thesis from a university repository directly testing ICT on NQ/ES was found.

---

## 2. Public backtests of FVG / OB / sweep strategies (NQ/ES and other liquid markets)

### Takeaway
The public backtests that are most transparent (mechanical rules, random baselines, holdouts) mostly find **no robust after-cost edge**. Order blocks show the most promising daily-bar signal, but it is modest. FVG performance is roughly at baseline. "Sweep before FVG" filters add nothing measurable. Prop-firm and course-seller pages report high win rates (65–75%), but with tiny or undisclosed samples and no published methodology.

### Cited Findings
**StatOasis, "I Backtested ICT / Smart Money Concepts — What Survives" (blog, 2026), daily bars**
- Four ICT entry families (order blocks, FVGs, liquidity sweeps, Optimal Trade Entry) were codified and tested on daily bars **[excerpt]** — [StatOasis](https://statoasis.com/overfit/research/ict-backtest-what-survives)
- "Order blocks were the strongest family on SPY — best variant $110,039.85 net, with 81.5% of its variants beating the random baseline." The FVG row shows 44.4% vs baseline, and FVG "managed a majority on two of four" instruments **[excerpt]** — [StatOasis](https://statoasis.com/overfit/research/ict-backtest-what-survives)
- The author concludes that if ICT's value exists, "it lives in the discretion, which can't be backtested" **[excerpt]** — [StatOasis](https://statoasis.com/overfit/research/ict-backtest-what-survives)
- A third-party account says the study ran 648 ICT-style variants on daily SPY, QQQ, DIA and IWM with **no commissions or slippage**, and that "none of the 648 beat buy-and-hold on net profit." **Unverified** against StatOasis's own page — [search excerpt via StatOasis/third-party](https://statoasis.com/overfit/research/ict-backtest-what-survives)

**Indicatoredge (blog)**
- An FVG rule set backtested across 738 assets: median Sharpe 0.32, beat buy-and-hold in only 13% of cases **[excerpt]** — [Indicatoredge](https://indicatoredge.io/smart-money)

**Tradeify base-rate studies (prop firm education pages, ES/NQ)**
- Two-year ES/NQ test: "three of the four swept-level cells came in under the ordinary baseline." The one cell that beat baseline rested on only **53 events**, too few to separate from noise **[excerpt]** — [Tradeify](https://tradeify.co/education/ict-trading-concepts-explained)
- "Swept swing levels reversed no more often than any break of the prior day's high or low" **[excerpt]** — [Tradeify](https://tradeify.co/education/ict-trading-concepts-explained)
- In the same two-year daily sample, ~80–93% of FVGs were **revisited** within 10 sessions. Tradeify notes that the full-fill rate, not the revisit rate, is the ceiling for how often an FVG target gets reached **[excerpt]** — [Tradeify](https://tradeify.co/education/ict-trading-concepts-explained)
- Separate 49-session ES/NQ tape study: FVGs revisited 75.6% of the time, "but most revisits filled instead of holding" (i.e. the gap did not act as support/resistance) **[excerpt]** — [Tradeify SMC guide](https://tradeify.co/education/smart-money-concepts-smc-complete-guide)

**Open-source code / repo measurements (non-peer-reviewed)**
- A trading-bot repo tested requiring a prior liquidity sweep before FVG setups and found no statistically significant difference at 1R: "Nothing is significant and nothing supports the gate" — [GitHub PR, apexvoid-trading-bot](https://github.com/st-mich43l/apexvoid-trading-bot/pull/831)
- Another research repo (BTCUSDT, XAUUSD) reported "a sweep before the FVG adds nothing over any FVG." Its only positive chain (cBOS→FVG on 1h) had a wide confidence interval **[excerpt]** — [GitHub PR, trading-copilot-workspace](https://github.com/AlexWebUa/trading-copilot-workspace/pull/8)

**Closely related NQ intraday-breakout tests (not ICT, but the same instrument, session-timing logic and failure modes)**
- **Zarattini & Aziz, "Can Day Trading Really Be Profitable?" (SSRN 4416622, 2023, rev. Sept 2025).** 5-minute opening range breakout on QQQ/TQQQ, 2016–2023. Reports 1,484% (TQQQ) vs QQQ buy-and-hold. The backtest states "We assumed no slippage in fills." Sources conflict on the unleveraged QQQ strategy figure (676% per QuantInsti; 169% appears to be buy-and-hold QQQ) — [SSRN](https://papers.ssrn.com/abstract=4416622); [QuantInsti](https://www.quantinsti.com/articles/opening-range-breakout-strategy/)
- **Pre-registered NQ futures ORB replication (QuantConnect forum, 2026, self-reported).** In development the rule beat 99.8% of random-direction runs, but its deflated Sharpe was 0.83 vs a registered hurdle of 0.95. On the untouched test sample it failed all three registered conditions: Sharpe −0.18, mean −0.005 R/trade, better than only 30% of random runs. It was also run with real orders on NQ and MNQ. Measured slippage was **0.16 R/trade with minute data and 0.04 R with second data** — [QuantConnect forum](https://www.quantconnect.com/forum/discussion/21814/opening-range-breakout-on-nasdaq-100-futures-pre-registered-replicated-with-real-orders-failed-out-of-sample)
- A replication of the ORB paper on five index CFDs: "gross reproduced, net zero" after costs — [MQL5 blog](https://www.mql5.com/en/blogs/post/776235)
- A third-party 5-min ORB replication on NQ futures found profits rested on ~10 trend days, and the same trades with **random directions also made money**. Verdict: "not proven on NQ futures" **[excerpt]** — [ripbacktest](https://ripbacktest.com/posts/opening-range-breakout-nq-futures/); see also [Lumen Futures](https://lumenfutures.com/blog/opening-range-breakout)
- Vendor claim (16 yrs Nasdaq futures): plain breakout in-sample Sharpe −0.27, refined 5-min version out-of-sample Sharpe 0.84. Methods are vendor-reported **[excerpt]** — [EdgeLab](https://edgelabtrading.com/blog/opening-range-breakout-nasdaq/)

**Unverified high-win-rate claims (anecdote tier)**
- "65–75% win rates" for ICT strategies, with no method shown — [Lunefi](https://lunefi.com/blog/ict-trading-strategy-2026-65-75-win-rates-prop-firm)
- "71% win rate across 22 setups this quarter" for sweep-and-reverse from an OB. The sample is far too small to establish an edge **[excerpt]** — cited in [Thor Trade Copier review](https://thortradecopier.com/blog/does-ict-smart-money-concepts-work)

### Inferences
- No public backtest found meets all of these: mechanical ICT rules + NQ/ES intraday + realistic costs + out-of-sample/holdout + code available + positive result. The closest rigorous NQ intraday work (the pre-registered ORB) failed out of sample.
- At MNQ scale, slippage of 0.04–0.16 R per trade is enough on its own to erase a thin edge. Strategies with high trade counts and tight stops (typical ICT 5m entries) are the most exposed.
- "Random direction also profits" points to a volatility/trend-day effect, not a directional signal. Any MNQ ICT backtest should be benchmarked against random-direction entries on the same days.
- Order blocks may deserve priority testing, given the 81.5%-of-variants-beat-random result. But that result is on daily SPY, without costs, and does not carry over to 5m MNQ automatically.

### Gaps
- No public, code-available, cost-inclusive, out-of-sample backtest of a 5m FVG/OB/sweep strategy on NQ/MNQ was found. Expectancy, profit factor, drawdown and trade counts for such a strategy are therefore unknown from independent sources.
- No independent backtest of the ICT "Silver Bullet" (10:00–11:00 ET) model with costs was found.
- Full StatOasis tables (cost assumptions, per-instrument trade counts) could not be fetched.

---

## 3. Statistical studies of the building blocks and related microstructure literature

### Takeaway
The underlying phenomena are real: stop clustering beyond round numbers and swing points, intraday momentum into the close, and front-loaded daily range. But the evidence often points **against** the ICT reading. Stop runs tend to **accelerate** price (continuation) rather than reverse it. FVG "fills" occur at roughly the rate a random walk would produce. Time-of-day regularities in NQ are moderate tendencies, not rules.

### Cited Findings
**Stop-loss clustering / liquidity (Osler)**
- Osler (2003), "Currency Orders and Exchange Rate Dynamics: An Explanation for the Predictive Success of Technical Analysis," *Journal of Finance* 58(5):1791–1819. Using ~9,700 stop-loss and take-profit orders at a large dealing bank (1 Sep 1999 – 11 Apr 2000): "Take-profit orders cluster particularly strongly at round numbers… Stop-loss orders cluster strongly just beyond round numbers" — [NY Fed SR125](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr125.pdf); [IDEAS/RePEc](https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html)
- Osler (2003/2005), "Stop-Loss Orders and Price Cascades in Currency Markets": "exchange rate trends are unusually rapid when rates reach … levels at which stop-loss orders have been documented to cluster." Stop-loss orders at one level "sometimes propels rates to new levels, thereby triggering more stop-loss orders." Caveat from the author: "Statistical analysis cannot prove that the connection is causal" — [NY Fed SR150](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr150.pdf); [working paper](https://icmaif.soc.uoc.gr/Year/8conf/docs/Osler-Price%20Cascades-03-03.doc)

**Intraday momentum / time-of-day**
- Gao, Han, Li & Zhou (2018), "Market Intraday Momentum," *JFE* 129(2):394–414. SPY 1993–2013: the first half-hour return predicts the last half-hour return with in-sample R² 1.6% and out-of-sample R² 1.2%. The effect is stronger with high first-half-hour volatility/volume and when the first half-hour is positive. A timing strategy outperforms always-long/buy-and-hold — [RePEc](https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414); [Alpha Architect summary](https://alphaarchitect.com/2014/08/attention-prop-traders-the-first-half-hour-of-trading-predicts-the-last-half-hour/)
- Baltussen, Da, Lammers & Martens (2021), "Hedging Demand and Market Intraday Momentum," *JFE* 142(1):377–403. Over 60 futures (equity, bond, commodity, FX), 1974–2020: the last-30-minute return is positively predicted by the rest-of-day return, "economically and statistically highly significant, and reverts over the next days." This is linked to short-gamma hedging by options market makers and leveraged-ETF issuers. Momentum is much stronger on negative net-gamma days and not significant on positive net-gamma days — [RePEc](https://econpapers.repec.org/RePEc:eee:jfinec:v:142:y:2021:i:1:p:377-403); [working paper](https://www3.nd.edu/~zda/intramom.pdf); [Alpha Architect](https://alphaarchitect.com/2021/02/01/hot-topic-does-gamma-hedging-actually-affect-stock-prices/)
- Replications extend intraday momentum to 16 developed markets and Chinese commodity futures — [Springer RQFA](https://link.springer.com/article/10.1007/s11156-024-01319-8)

**NQ time-of-day base rates (vendor/blog, not peer-reviewed; windows differ)**
- Power hour (15:00–16:00 ET), June 2020 – June 2025: new high of day 22.82%, new low of day 16.63% of sessions — [Scribd NQ Power Hour report](https://www.scribd.com/document/933084516/NQ-Power-Hour-Breakout-Report-Final-1-1). Edgeful 122-day sample: 21.31% highs / 13.11% lows — [Edgeful](https://www.edgeful.com/blog/posts/nq-futures-trading)
- Pitmate: high of day set in the first 30 min on 30% of days and in the last two hours on 31%. Low of day set 09:30–10:00 on 35% of days. If price is above the open at noon, the morning low held as the day's low 81% of the time — [Pitmate](https://pitmate.io/odds/high-low-of-day)
- Jusell (2026): low of day set in the first hour 52% of the time, high 38% — [Jusell Trading Academy](https://juselltradingacademy.com/nq-futures-statistics-2026)
- 38-session Rithmic study: by 10:00 ET, NQ had covered 58.2% of the full-session range on a typical day (small sample) — [MyTradeEdge](https://mytradeedge.com/nq-opening-range-study/)
- 2015–2025 vendor study: NQ RTH broke the overnight high or low on 94% of days **[excerpt]** — [Way of the Trader](https://wayofthetrader.com/education/futures/nq-overnight-session)

**FVG / gap fill rates vs random baselines**
- A simulated random-walk test: 83.4% of bullish FVGs revisited within 20 bars vs **83.5%** of random levels at the same distance **[excerpt]** — [Thor Trade Copier, gaps](https://thortradecopier.com/blog/do-gaps-always-fill)
- BTC, 4,827 FVGs: gaps revisited 75.6% within 24h vs 72.4% for random levels at the same distance, read as ordinary price revisiting — [MarketTrace](https://markettrace.ai/blog/fair-value-gap)
- NQ opening-gap fill rates sit 1.3–3.5 percentage points **below** a driftless random walk for small and mid-size gaps **[excerpt]** — [Thor Trade Copier, gaps](https://thortradecopier.com/blog/do-gaps-always-fill)
- NQ opening gaps by size (2015–2025, 2,791 days): tiny 77.8%, small 42.0%, medium 25.6%, large 8.2% fill. ES ~58.4% overall over 3,290 sessions **[excerpt; vendor; bucket definitions differ across sources]** — [TradingStats](https://tradingstats.net/gap-fill-strategy/); [Steady Turtle](https://steady-turtle.com/statistics/gap-fill-probability)

**Sweeps of swing / equal highs-lows**
- Tradeify (ES/NQ, 2 yrs): swept swing levels reversed no more often than any break of the prior-day high/low. 3 of 4 swept-level cells were below baseline **[excerpt]** — [Tradeify](https://tradeify.co/education/ict-trading-concepts-explained)

### Inferences
- Osler's evidence supports the ICT premise that liquidity rests beyond obvious levels (swing highs/lows, round numbers). The tested consequence, though, is **acceleration through** those levels, not reversal. A sweep-reversal rule needs extra confirmation, and its base rate should be checked against the continuation alternative.
- FVG "magnetism" is largely what any price level at that distance would show. FVG targets/entries therefore carry no evidence of special pull beyond distance and volatility.
- Time-of-day effects are among the better-documented intraday regularities (academic intraday momentum; vendor high/low timing). Session filters (avoid lunch, respect the first hour and the last 30 min) are more defensible than any specific ICT pattern. Intraday momentum is gamma-regime dependent.
- For MNQ, the 1h/15m "map" role (locating prior swing highs/lows, prior-day high/low, overnight high/low, round numbers) is well grounded as describing where liquidity sits. The directional implication is not.

### Gaps
- No peer-reviewed study of NQ/ES intraday "10:00 reversal" or "lunch chop" was retrieved (vendor stats only).
- No direct futures-market (CME) study of stop clustering at equal highs/lows was found. Osler's data are FX dealer orders.
- Heston, Korajczyk & Sadka (2010) intraday periodicity and other intraday-reversal papers were not retrieved in this pass.

---

## 4. Known failure modes

### Takeaway
The documented failure modes are serious and well specified. Pattern definitions are subjective and discretionary, so they can't be backtested. Swing detection carries look-ahead / repainting bias. Overfitting across many variants and regime dependence are common. Slippage costs fall hardest on tight-stop, high-frequency intraday trades. Survivorship bias runs through testimonials, where the relevant base rates are 7–17% pass / single-digit payout rates in prop evaluations and 80–97% of retail day traders losing.

### Cited Findings
**Subjectivity / non-testability**
- The Informatica authors say SMC/ICT concepts "lack rigorous statistical validation, standardized definitions, or reproducible evaluation protocols" — [Informatica](https://www.informatica.si/index.php/informatica/article/download/12899/6712)
- StatOasis concludes that any ICT edge "lives in the discretion, which can't be backtested" **[excerpt]** — [StatOasis](https://statoasis.com/overfit/research/ict-backtest-what-survives)

**Look-ahead / repainting in swing detection**
- A swing pivot of length N is only knowable N bars after it forms, but charts draw it at the pivot bar. On BTCUSDT 15m with length 5, 2,834 swings showed an average 0.36% move between formation and confirmation. That move is the error a naive backtest absorbs — [TradingView "Hindsight Gap"](https://in.tradingview.com/script/ohmCeQvb-hindsight-gap-swing-levels/)
- A script quantifies "Displayed vs Tradeable Win Rate" for repainting signals. Filling trades at the exact swing price inflates results — [TradingView Repainting Statistics](https://th.tradingview.com/script/NkmqfEAK-Repainting-Statistics-Displayed-vs-Tradeable-Win-Rate/)
- Build Alpha publishes a guide on coding FVG/SMC rules without look-ahead (vendor) — [Build Alpha](https://www.buildalpha.com/backtest-ict-and-smc/)

**Overfitting / data snooping / regime dependence**
- NQ ORB: beat 99.8% of random runs in development but failed out of sample (Sharpe −0.18). The author blames regime/day-selection differences between futures and QQQ volume — [QuantConnect](https://www.quantconnect.com/forum/discussion/21814/opening-range-breakout-on-nasdaq-100-futures-pre-registered-replicated-with-real-orders-failed-out-of-sample)
- A pre-registered working paper (Chuk, 2026) on regime-dependent ORB returns in Nasdaq-100 futures has a "complete negative-result registry" (citation only; findings not seen) — [search result via GitHub/Substack](https://github.com/giovannibrusco/nq-intraday-breakout/blob/main/README.md)
- Intraday momentum is present on negative-gamma days and absent on positive-gamma days. Intraday edges can be regime-switched — [Alpha Architect on Baltussen et al.](https://alphaarchitect.com/2021/02/01/hot-topic-does-gamma-hedging-actually-affect-stock-prices/)
- ORB profits concentrated in ~10 trend days, and random directions also profited — [ripbacktest](https://ripbacktest.com/posts/opening-range-breakout-nq-futures/)

**Costs / slippage at stops**
- Real-order NQ/MNQ slippage: 0.16 R/trade (minute data) vs 0.04 R (second data) — [QuantConnect](https://www.quantconnect.com/forum/discussion/21814/opening-range-breakout-on-nasdaq-100-futures-pre-registered-replicated-with-real-orders-failed-out-of-sample)
- Zarattini & Aziz assumed "no slippage in fills." A CFD replication went from gross-positive to net zero — [SSRN](https://papers.ssrn.com/abstract=4416622); [MQL5](https://www.mql5.com/en/blogs/post/776235)
- A suggested robustness check: compare against random entries on the same days with costs doubled — [TradingView Hindsight Gap](https://in.tradingview.com/script/ohmCeQvb-hindsight-gap-swing-levels/)

**Survivorship bias, prop-firm and retail base rates**
- Topstep: 16.8% of 2025 Trading Combines passed (per account), 51.8% of individual traders passed at least one, and 33.3% of Funded-level individuals received a payout in 2025 — [QuantVPS compilation](https://www.quantvps.com/blog/prop-firm-statistics); [Traders Second Brain](https://traderssecondbrain.com/guides/prop-firm-pass-rate)
- Earn2Trade: 8.89% of new evaluation subscriptions passed in 2025. Take Profit Trader: 36.22% of tests passed in 2025. MyFundedFutures: 39.2% of funded-stage participants got ≥1 payout (self-reported) — [QuantVPS](https://www.quantvps.com/blog/prop-firm-statistics); [FundedSim](https://fundedsim.com/en/guides/prop-firm-pass-rates)
- FPFX Tech dataset (>300,000 accounts, ~100,000 traders, 10 firms; Finance Magnates, Sept 2024): **14% passed an evaluation, 7% received a payout** — [Traders Second Brain](https://traderssecondbrain.com/guides/prop-firm-statistics)
- No audited industry-wide figure exists, and denominators (per account vs per person) change results dramatically — [Thor Trade Copier](https://thortradecopier.com/blog/prop-firm-challenge-pass-rate); [FunderPro](https://funderpro.com/blog/prop-trading-pass-rates-in-2025-what-the-data-really-shows/)
- Barber, Lee, Liu & Odean (Taiwan, 1992–2006, ~360,000 day traders/yr): aggregate day-trader performance net of fees was negative in every one of 15 years. More than 8 in 10 lose money in a typical semiannual period. A small group shows persistent skill — [Odean (Berkeley)](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)
- Brazil (Chague, De-Losso, Giovannetti): of ~1,600 day traders tracked for a year, only ~3% made money (secondary report; original paper not retrieved) — [CNBC](https://www.cnbc.com/2020/11/20/attention-robinhood-power-users-most-day-traders-lose-money.html)
- ICT's own performance claims are not independently audited, and documented live trades are scarce **[secondary commentary]** — [Backtrex](https://backtrex.com/en/blog/ict-real-name-michael-huddleston); [Quantum Algo](https://www.quantum-algo.com/blog/guides/who-is-ict-michael-huddleston/)

### Inferences
- "Funded trader" testimonials come from the 7–17% who pass (or the ~3–7% paid), so they are uninformative about any method's edge without the full denominator.
- For a 5m MNQ system: fixed fees plus stop slippage are a meaningful share of a typical 20–40 point stop. This is my own reasoning from the project's own conventions (tick 0.25 pt = $0.50, $2/pt; $1.20 round-turn + 1 tick of stop slippage per side, stress-tested at 2 ticks, per `/home/user/claudebrooks/CLAUDE.md`). Those conventions fit the 0.04–0.16 R real-order slippage measured above. For tight 5m stops of ≈10–20 pts ($20–$40 risk per MNQ), baseline costs of $1.70–$2.20 per trade come to ≈0.04–0.11 R per trade, before any extra slippage around news. A strategy averaging +0.1 R gross per trade can therefore be roughly break-even net.
- Any swing/sweep/BOS detector built for the terminal must confirm pivots with a lag of N bars and must not reference a level before its confirmation bar. Otherwise backtests will overstate results.

### Gaps
- No published MNQ-specific stop-slippage distribution, by time of day or around news, was found.
- No firm-level data linking prop pass rates to strategy style (ICT vs other) exists publicly.

---

## 5. Critiques of ICT and evidence for the classical concepts it draws on

### Takeaway
Critics, all secondary commentary, argue that ICT renames older ideas: Wyckoff springs/upthrusts and accumulation/distribution, Steidlmayer/Dalton market/auction profile, and supply/demand zones. ICT's original contribution is mostly the packaging and time templates (killzones, Silver Bullet, Power of Three, OTE). No rigorous independent evidence was found for Wyckoff springs/upthrusts or volume/market profile either. The best-grounded classical pieces are stop clustering (Osler) and generic chart-pattern informativeness (Lo, Mamaysky & Wang 2000), which is modest.

### Cited Findings
- Critique: "most (if not all) of ICT's concepts come from other authors such as Wyckoff, Dalton, Steidlmayer… All he has done is put them into a unified whole and give things new names" (an unnamed trader, quoted on a forum) — [BabyPips forum](https://forums.babypips.com/t/ict-and-order-blocks-anybody-use-this-for-trading/700783/15)
- Critique: ICT is a "rebranded version of traditional trading principles, overcomplicating basic supply and demand dynamics with new terminologies" — [Kyle Janas blog](https://kyle-janas.squarespace.com/options-trading-blog/truth-about-ict-smart-money-concepts-rebranded-principles)
- Mapping: ICT introduced the killzone schedule, Power of Three, OTE, Silver Bullet and the 2022 Model. The underlying ideas (liquidity, imbalance, accumulation/distribution) come from Wyckoff, Market Profile and order flow. Power of Three is described as a session-sized Wyckoff cycle — [Quantum Algo](https://www.quantum-algo.com/blog/guides/who-is-ict-michael-huddleston/)
- Defenders' framing: the concepts predate ICT, but Huddleston "formalized, named, and made them accessible to a retail audience" — [Trading Strategy Guides](https://tradingstrategyguides.com/ict-vs-smc-origin-story-birth-of-two-trading-methodologies/)
- Wyckoff spring/upthrust blog test: 324 strict-rule variants on XAUUSD 2010–2026. On H1/H4 the median variant lost money, median −0.07R/trade on 2018–2026, and volume filters did not help (non-peer-reviewed) — [MQL5 blog](https://www.mql5.com/en/blogs/post/782618)
- "Independent evidence that the Wyckoff method as a whole beats chance is lacking" (secondary) — [Medium/ArapovTrade](https://medium.com/@arapov.trade/wyckoff-upthrust-with-arapovtrade-return-test-and-competing-evidence-9d7168b6ff34)
- Stop-order clustering beyond round numbers and the resulting price cascades are the most rigorously documented "liquidity" concept, in a peer-reviewed JF paper plus an NY Fed staff report — [NY Fed SR125](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr125.pdf); [NY Fed SR150](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr150.pdf)

### Inferences
- An honest framing for the MNQ build: use the ICT vocabulary as a **labeling scheme** for auction/liquidity locations (where stops likely sit, where price moved inefficiently). The labels give no evidence of directional edge. Any edge has to be shown in our own out-of-sample testing with costs.
- Session-timing filters have better support than any individual ICT pattern, both academic (intraday momentum, gamma hedging) and vendor time-of-day stats.

### Gaps
- Lo, Mamaysky & Wang (2000, *JF*, "Foundations of Technical Analysis") was not retrieved in this pass. That it found modest incremental information in chart patterns is from background knowledge and needs verification before citing.
- No peer-reviewed empirical test of volume profile / market profile (value area, POC) trading rules was found in this pass.
- No primary-source comparison of ICT material to Wyckoff/Steidlmayer texts was found. The "rebrand" claim rests on commentary.
