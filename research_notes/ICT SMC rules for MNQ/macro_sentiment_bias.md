# Weekly Macro / Sentiment Bias as a Higher-Timeframe Filter for Intraday MNQ/NQ — Evidence and Critique of the Proposed Scoring Scheme

Research note, compiled 2026-12-17. Several primary sources (newyorkfed.org, Liberty Street Economics, alphavantage.co, cambridge.org, skidmore.edu, ideas.repec.org, columbia.edu) could not be fetched from this session because of network restrictions. Where a finding rests only on a search-result summary rather than the full document, it is marked **[snippet-level]**. The two Federal Reserve FEDS papers were read in full text.

---

## Q1. Equity index returns around FOMC, CPI, NFP and PCE: direction vs volatility, surprise sign effects, decay speed

### Takeaway
The best-documented *directional* calendar effects come from the Fed: the pre-FOMC drift and the FOMC-cycle "even-week" pattern. Both are large in-sample, but both are unstable. The pre-FOMC drift shrank or disappeared after about 2015, and the FOMC cycle **reversed sign** in 2017–2021. Data releases (CPI, NFP) mostly produce **volatility and fast repricing**, within minutes, with a surprise-sign effect that runs through rates. Neither produces a reliable pre-release directional edge. So events are better used as **risk/volatility flags** than as directional votes.

### Cited Findings
**Pre-FOMC drift**
- Lucca & Moench (2015): from Sept 1994 to Mar 2011, the S&P 500 average excess return in the 24h window from 2:00 PM to 2:00 PM before the 2:15 PM FOMC announcement was **49 bps**. That is about **4%/yr** across 8 meetings, roughly **80% of annual realized excess stock returns** in their sample. They found about 20 bps for 1980–1993 and none for 1960–1979. — [Knox & Vissing-Jorgensen 2026, FEDS 2026-023](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- Volatility in the pre-FOMC window is abnormally *low*, which is one reason risk-based models struggle to explain the drift. Fed funds futures and Treasury yields show little or no pre-FOMC decline. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- From April 2011 to December 2023, the remaining effect is mainly a "substantial average overnight return of about **20 bps** the night before" FOMC. During the GFC the drift averaged about **180 bps per meeting** (15 meetings, Mar 2008–Dec 2009). This shows the average is dominated by a few crisis episodes. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- Boguth, Grégoire & Martineau (2019): from April 2011 to September 2017, the pre-FOMC return was elevated **only for meetings with press conferences**. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf). The Lucca–Moench 2018 Liberty Street update reportedly put the press-conference-meeting drift at about 40 bps **[snippet-level]** — [Liberty Street Economics, Nov 2018](https://libertystreeteconomics.newyorkfed.org/2018/11/the-pre-fomc-announcement-drift-more-recent-evidence.html)
- Kurov, Wolfe & Gilbert, "The Disappearing Pre-FOMC Announcement Drift" (Finance Research Letters, vol. 40, 2021): the drift "essentially disappeared after 2015", both with and without press conferences. Reduced uncertainty is a possible explanation. **[snippet-level]** — [Kurov, Wolfe & Gilbert (working paper PDF)](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf); [RePEc record](https://ideas.repec.org/a/eee/finlet/v40y2021ics1544612320315956.html)
- VIX falls significantly around FOMC announcements in both the 1996–2011 and 2011–2023 periods. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- Option-implied equity premia from August 2016 to December 2023 are only about **1–2 bps** higher for 1–2-day windows that include FOMC announcements. So most of the historical pre-FOMC drift was not a compensated risk premium you can expect to keep earning. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)

**FOMC announcement surprise (direction)**
- Bernanke & Kuttner (2005) multiplier: **b = −4.68** (t = 3.03). A **20 bp surprise hike leads to about a 1% equity market loss**, measured in a 1-day window. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- Surprises in a narrow half-hour window are small: the average absolute value is **2 bps** (Kuttner shock, 1995–2023) and **4 bps** (mps, 1994–2023). The average absolute change in the fed funds target *between* meetings is **13 bps**, and **20–29 bps** for the first four quarters of eurodollar futures. In other words, most rate-expectation change happens *outside* announcement windows. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- The R² of the narrow-window regression is modest. For stocks, "reaction function news" matters more than "Fed information effects". "Communication flows outside announcement windows are important." — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)

**FOMC cycle (even weeks)**
- Cieslak, Morse & Vissing-Jorgensen (J. Finance 2019): from 1994 to 2016, the equity premium is earned entirely in weeks 0, 2, 4 and 6 of FOMC cycle time. Even-week days earn about **12 bps/day more** than odd-week days. The effect is about **3× stronger** after a bottom-quintile prior week, which is consistent with a "Fed put". — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf). An even-week-only strategy had a Sharpe ratio of **0.92**, about 2× buy-and-hold **[snippet-level]**. — [CFA Institute digest](https://rpc.cfainstitute.org/research/cfa-digest/2020/05/dig-v50-n5-2)
- **2017–2021: a statistically significant *opposite* cycle**, with lower returns in even weeks. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)

**Macro-announcement days (CPI/PPI, NFP, FOMC)**
- Savor & Wilson (2013), 1958–2009: excess returns averaged **11.4 bps** on announcement days vs **1.1 bps** on other days. **More than 60%** of realized excess returns came on announcement days, which are 13% of days. Daily realized volatility is only about **4% higher** on announcement days. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- Ernst, Gilbert & Hrdlicka (2019): the effect may be biased by ex-post selection and day-of-month effects, but FOMC announcements consistently show significant excess returns. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- About **44 trading days per year** carry significant macro announcements (1961–2023 survey). Option-implied premia rank **FOMC, NFP and CPI** as the most important, with premia elevated in **2022–2023**. **[snippet-level]** — [Samadi, event premia (UW)](https://foster.uw.edu/wp-content/uploads/2024/07/Samadi_eventpremia_UW.pdf); [NBER w31923](https://www.nber.org/system/files/working_papers/w31923/w31923.pdf)
- Important caveat for the proposed scheme: the announcement-day premium is **unconditionally positive**, a long bias *on the day*. It does not depend on the surprise sign, so it cannot be predicted from the forecast before the print.

**CPI / data-release surprise sign and speed**
- Andersen, Bollerslev, Diebold & Vega: macro news surprises produce **conditional mean jumps** in high-frequency futures. Most major US releases come out at 8:30 ET, when futures trade but cash equities are closed. **[snippet-level]** — [NBER w11312](https://www.nber.org/papers/w11312.pdf); [Fed IFDP 871](https://www.federalreserve.gov/pubs/ifdp/2006/871/ifdp871.htm)
- Kurov, Sancetta, Strasser & Wolfe (JFQA): across 30 US announcements, stock index and Treasury futures drift *before* the release, and this drift is **about 40% of the total price adjustment** (an earlier draft said about half). A pre-announcement window of **at least 30 minutes** is needed to capture it. **[snippet-level]** — [Cambridge/JFQA](https://resolve.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/price-drift-before-us-macroeconomic-news-private-information-about-public-announcements/E1AE41FB94D4F2CA5134410D5C82A0E2); [WP PDF](https://www.skidmore.edu/economics/documents/KSSW2017-PriceDriftBeforeUSMacroeconomicNews.pdf)
- LSEG tick-data study of **7** large CPI surprises (|actual − expected YoY| ≥ 0.3 pt, all in 2021–2022): larger surprises go with larger reactions in Treasuries and S&P futures. The sample is tiny and limited to one regime. **[snippet-level]** — [LSEG](https://www.lseg.com/content/dam/data-analytics/en_us/documents/ebooks/lseg-tick-history-research-paper-how-markets-react-to-cpi-surprises.pdf)
- Hot CPI does **not** reliably mean a lower Nasdaq close:
  - Feb 14 2024: hot CPI, Nasdaq Comp −1.8% ([Fortune](https://fortune.com/2024/02/14/why-did-markets-fall-stocks-inflation-cpi-interest-rates/)); CME's recap says −1.6% ([CME/Econoday](https://www.cmegroup.com/education/events/econoday/2024/02/feed607567.html)).
  - Oct 13 2022: hot CPI, Nasdaq down as much as 3.2% early, then reversed to about +2% by the afternoon ([Fortune](https://fortune.com/2022/10/13/why-stock-market-up-thursday-inflation-mystery-wall-street/)).
  - Feb 2025: hot CPI, Mag-7 and NDX posted small gains ([TheStreet Pro](https://pro.thestreet.com/market-commentary/market-withstands-hot-cpi-but-ppi-could-be-a-different-story)).

### Inferences
- The surprise sign of a released print explains part of the **first minutes to hours** of the move. The ABDV and KSSW evidence says much of the adjustment is immediate, and ~40% is even pre-release. By the time a weekly score is recomputed after the print, the effect is largely in the price. Treating a printed CPI as a strong *directional* vote for the rest of the week (Tier-1 weight 3.2 × 1.15 boost) is not supported.
- A pre-release `direction_override` (e.g. −0.35 before CPI) is a forecast of the surprise sign. No source shows retail forecasts of the surprise sign have skill.
- Calendar "drifts" (pre-FOMC, even weeks) are regime-dependent and have decayed or flipped. If used at all, they should be tested out-of-sample, not hard-coded.
- What is robust is that **FOMC/CPI/NFP days have concentrated event risk and higher realized intraday volatility in the release window.** That supports a time-window stand-aside or size-down rule rather than a directional vote.

### Gaps
- No peer-reviewed study was found that is specific to **NQ/MNQ** reactions to CPI/NFP/PCE surprises over 2023–2026. The sign mapping "hot CPI → lower Nasdaq" is supported anecdotally but has documented exceptions.
- PCE-specific evidence: none retrieved. Core PCE is largely pre-signalled by CPI and PPI components, so its surprise is typically small. That is an inference, not sourced.
- Precise post-release intraday volatility half-life for ES/NQ (e.g. minutes until volatility normalises) was not retrieved. The full ABDV papers could not be opened.

---

## Q2. Do interest-rate expectation changes (fed funds futures, 2y/10y) predict Nasdaq returns weekly, or only contemporaneously?

### Takeaway
The evidence found is overwhelmingly **contemporaneous**. Rate surprises move stocks in the same window: a 20 bp hawkish surprise is about −1% for equities. The sign of the daily Nasdaq–yield correlation has **flipped across regimes**. No source shows that last week's yield or FedWatch change predicts next week's Nasdaq return.

### Cited Findings
- The Bernanke–Kuttner multiplier of −4.68 is a same-day (1-day window) relationship. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- In the FOMC-cycle data, fed funds futures yields fell on average in even weeks. The covariance between daily changes in fed funds futures yields and daily excess stock returns is lower in even weeks. These are same-period co-movements. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- Yield declines account for **6.1 of the 11.5 bps** even-week effect (1994–2016). Nagel & Xu find yields explain **5.8 of 8.2 bps** over 1994–2023. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- The yield-curve component of the pre-FOMC drift has been **about zero since 2003**. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- The 40-day Nasdaq-100 vs 10y correlation flipped from negative to positive by Jan 2022. — [Bloomberg, 2022-01-26](https://www.bloomberg.com/news/articles/2022-01-26/big-tech-and-interest-rates-are-starting-to-move-in-unison-again)
- Another analysis puts the daily 10y vs NDX correlation at **+0.58** recently vs **−0.27** over the prior 12 months. This is the site's own calculation, not peer-reviewed. — [FourWeekMBA](https://fourweekmba.com/ai-treasury-yields-now-move-with-ai-stocks-0-58-from-0-27/)
- One commentary cites a 30-day NDX vs real-yield correlation of **−0.83** in 2022. — [TradingView idea](https://in.tradingview.com/chart/NDX/6IGDFzcg-Nasdaq-100-index-analysis-US-real-yields-dominate)
- Interactive Brokers argues the inverse tech–rates link is modest and sometimes absent over short windows. — [IBKR Campus](https://www.interactivebrokers.com/campus/?p=129905)

### Inferences
- `rate_bias` built from the **past week's** FedWatch/10y change is mostly a description of what already happened. Price has already discounted it. Using it as a weight-2.0 directional input risks counting the past week's equity move twice: the yield drop and the rally were the same event.
- Because the sign of the yield–NDX correlation is regime-dependent, a fixed convention that a higher 10y is bearish for MNQ will be wrong in "good-news-growth" regimes. In those regimes yields and tech rise together, as in the AI-capex rallies.
- A more defensible use of rates is a **regime/volatility state**, for example a large weekly 2y move or MOVE-index spike leading to reduced size. A directional vote is less defensible.

### Gaps
- No peer-reviewed study was retrieved on *weekly-horizon predictability* of Nasdaq-100 returns from lagged fed funds futures or 2y/10y changes. A targeted test on the user's own data is needed. Suggested FRED series: DGS2, DGS10, DFII10.
- CME FedWatch methodology, and whether its historical probabilities are freely downloadable for backtests, were not verified.

---

## Q3. Does news sentiment predict next-day index or mega-cap returns after costs? Decay and half-life

### Takeaway
Daily news sentiment predicts **individual-stock** returns for only **1–2 days**, and the next-day effect at index level is tiny: about **1.9 bps per 1-SD shock** for the S&P 500, halving in recent years. Market-level sentiment predictability tends to **reverse** (Tetlock 2007). Weekly-aggregated stock-level sentiment lasts longer, but that is a cross-sectional stock-picking result, not an index-direction signal. No source shows an MNQ-tradable edge after costs from vendor sentiment scores.

### Cited Findings
- Heston & Sinha (Fed FEDS 2016-048) used more than **900,000** Thomson Reuters news stories scored by a proprietary neural network. "Daily news predicts stock returns for only **1 to 2 days**." "Weekly news, however, predicts stock returns for **one quarter**" (13 weeks). Positive news is absorbed quickly; negative news has a long-delayed reaction, much of it around the next earnings announcement. — [Heston & Sinha, FEDS 2016-048](https://www.federalreserve.gov/econresdata/feds/2016/files/2016048pap.pdf)
- Same paper: "Early work by Tetlock (2007) finds that short-term return predictability is **quickly reversed at the market level**." Garcia (2013) and Jegadeesh & Wu (2013) also find different results for market returns vs individual stocks. — [Heston & Sinha](https://www.federalreserve.gov/econresdata/feds/2016/files/2016048pap.pdf)
- Same paper: firms in the largest size decile average **22.42 stories/week**. Mega-caps are saturated with news, which makes marginal headlines less informative (inference). — [Heston & Sinha](https://www.federalreserve.gov/econresdata/feds/2016/files/2016048pap.pdf)
- JFQA, "Time Variation in the News–Returns Relationship": a 1-SD news-sentiment shock on day t forecasts a **1.9 bp** abnormal return on day t+1 (S&P 500 data). Underreaction in **2015–2018 is about half** of 1996–2000. **[snippet-level]** — [JFQA (Cambridge)](https://www.cambridge.org:443/core/services/aop-cambridge-core/content/view/01300E364B37863AC469C6D3FA85FBC8/S0022109023001369a.pdf/time_variation_in_the_newsreturns_relationship.pdf); [Columbia copy](https://business.columbia.edu/sites/default/files-efs/citation_file_upload/time-variation-in-the-news-returns-relationship.pdf)
- A 2026 working paper using RavenPack (2023 only) reports a next-day long-short spread of about **0.15%**. Negatively-scored stocks earned **+0.17%** the next day, which suggests overreaction to bad news. It is not peer-reviewed and covers a single year. **[snippet-level]** — [RavenPack sentiment returns WP](https://agentic-sciences.github.io/assets/papers/ravenpack_sentiment_returns.pdf)

### Inferences
- A 48-hour half-life fits the 1–2-day decay of daily stock-level news, so the decay parameter itself is reasonable. But at the **index** level the predictive content is a few bps, small relative to MNQ's daily range, and may reverse. As a weekly directional input it is mostly noise plus contemporaneous description. Headlines are positive *because* prices rose.
- Using sentiment for **7 mega-caps** gives little diversification. These names jointly drive NDX, so their sentiment largely restates last week's NDX return. That is a momentum or contemporaneous signal, not independent information.
- If sentiment is kept, sensible uses are: (a) flagging **abnormal news volume or extreme negative sentiment** as a volatility/risk state; (b) testing contrarian use, given evidence of overreaction to bad news.

### Gaps
- No study was found that tests **Alpha Vantage NEWS_SENTIMENT** scores specifically for predictive power. Its methodology is not peer-reviewed, and its documentation could not be fetched here.
- No FinBERT-on-index-futures study with after-cost results was retrieved.
- To verify (from prior knowledge, not confirmed in this session because alphavantage.co was unreachable): Alpha Vantage's docs say that passing multiple symbols in `tickers=` returns articles that mention **all** listed tickers at once. If true, `tickers=QQQ,NVDA,MSFT,AAPL,META,AMZN,GOOGL` would return very few articles. Query each ticker separately, or use `topics=technology`. **Verify before implementing.**

---

## Q4. Practical free or cheap data sources and limits

### Takeaway
FRED/ALFRED (free API, about 120 req/min) covers yields and vintage macro data **with point-in-time vintages**, which is essential for look-ahead-free tests. Alpha Vantage's free tier is about **25 requests/day**, enough for a weekly run of a handful of calls but not for backfilling history. Calendars (Forex Factory, Trading Economics) are convenient but lack official point-in-time guarantees. Official BLS, BEA and Fed calendars should be the master schedule.

### Cited Findings
- Alpha Vantage: the free key covers "the majority of our datasets for up to **25 requests per day**". Third parties report **5 requests/minute**. The allowance has shrunk over time (reportedly 500/day, then 100/day, then 25/day). Premium is reportedly from **$49.99/month for 75 req/min**. Whether NEWS_SENTIMENT is in the free set is not confirmed. **[snippet-level]** — [Alpha Vantage support](https://www.alphavantage.co/support/api-key); [Macroption](https://www.macroption.com/alpha-vantage-api-limits/)
- FRED vs ALFRED: FRED gives "the most accurate currently available data about the past". ALFRED shows "what information was known on a specific past date", via the `realtime_start`/`realtime_end` parameters on the same endpoints. — [FRED API docs](https://fred.stlouisfed.org/docs/api/fred/fred_vs_alfred.html); [ALFRED](https://alfred.stlouisfed.org/)
- FRED API rate limit: **120 requests/minute per key**, with HTTP 429 when exceeded. This comes from third-party sources; a daily cap is disputed (one source says 6,000/day, another says none). — [apis.io](https://apis.io/rate-limits/fred/fred-rate-limits/); [DEV Community guide](https://dev.to/pickuma/fred-api-guide-using-federal-reserve-economic-data-in-your-python-projects-4e2m)
- There is a worked example of look-ahead bias in a macro regime backtest using real-time vs revised data (2011–2026). — [eco3min](https://eco3min.fr/en/look-ahead-bias-macro-regime-backtest/)
- FOMC announcement times have historically been **2:15 PM** (127 of 239 announcement days, 1994–2023) or 2:00 PM. These are in the Bauer & Swanson (2023a) dataset. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)

### Inferences
- Weekly budget: with 7 tickers queried separately, one weekly run is 7 Alpha Vantage calls, within 25/day. Historical backfill for a backtest is impractical on the free tier, and AV's archive depth is unverified. That makes the sentiment leg essentially **untestable** for free. That alone argues for dropping it or down-weighting it until it is validated.
- Calendar consensus forecasts (the `forecast` field) from Forex Factory or Trading Economics are not point-in-time archived in a documented way. Backtests of "surprise" need a consensus series you can trust to be pre-release.

### Gaps
- Could not verify Forex Factory or Trading Economics terms of use or API pricing. Could not verify whether CME FedWatch has a free historical download. Could not verify official BLS, BEA and Fed calendar URLs (federalreserve.gov's FOMC calendar is the canonical source; not fetched).
- Official FRED rate-limit documentation was not retrieved.

---

## Q5. How to combine a directional bias with intraday setups, and how to test it without look-ahead

### Takeaway
The evidence favours using macro information as (1) an **event-time stand-aside/size-down filter** around scheduled Tier-1 releases and (2) at most a weak tie-breaker on direction. It does not favour a confidence-weighted directional score. Any test must use only information timestamped **before the session open**: ALFRED vintages, pre-release consensus, sentiment cut at the session-start timestamp.

### Cited Findings
- Event days carry concentrated, often *unconditional* return premia, and the direction of FOMC-related drift has reversed across subperiods (2017–2021 FOMC cycle flipped negative). — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- About 40% of the price adjustment to macro news occurs **before** release. A ≥30-minute pre-announcement window is needed to capture it, so intraday entries in the 30 minutes before 8:30 or 2:00 PM carry informed-flow risk. **[snippet-level]** — [Kurov et al. JFQA](https://resolve.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/price-drift-before-us-macroeconomic-news-private-information-about-public-announcements/E1AE41FB94D4F2CA5134410D5C82A0E2)
- Pre-FOMC volatility is abnormally low and VIX falls significantly post-announcement. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- ALFRED `realtime_start`/`realtime_end` allow as-of-date queries. — [FRED API docs](https://fred.stlouisfed.org/docs/api/fred/fred_vs_alfred.html)

### Inferences (recommended protocol)
1. **Three uses, in order of evidence strength:**
   - (a) A **time-window blackout**: no new entries from about T−30 min to T+15 to 30 min around Tier-1 releases (CPI, NFP 8:30 ET; FOMC 2:00 PM ET plus the press conference at 2:30). Optionally half size for the rest of the day.
   - (b) **Size scaling by volatility state**: implied/realised vol, event density.
   - (c) **Direction filter** only as a tie-breaker. For example, skip counter-bias setups only when bias is strong *and* confirmed by HTF (1h/15m) structure.
2. **Look-ahead-free test design:**
   - Freeze the bias at a fixed timestamp, e.g. Sunday 18:00 ET or 09:00 ET for daily recompute.
   - Use only events whose `actual` was published before that timestamp.
   - Use ALFRED vintages for macro.
   - Use consensus snapshots captured before release.
   - Use news with `time_to` ≤ freeze time.
   - Never use the weekly close or post-hoc labels.
3. **Evaluation:** compare the ICT/SMC strategy's expectancy and drawdown under three variants: (i) no filter, (ii) event blackout only, (iii) blackout plus direction filter. Use walk-forward splits. A filter earns its place only if (iii) beats (ii) out-of-sample after accounting for the trades it removes. A filter that removes 40% of trades can improve win rate while lowering total expectancy.
4. Log the bias, band and multiplier **alongside every trade** (the guideline already suggests an end-of-week review). That builds the forward sample needed to calibrate the confidence bands.

### Gaps
- No published study evaluates a weekly macro-bias filter applied to ICT/SMC-style intraday futures setups. Validation must come from the user's own backtest or forward log.

---

## Q6. Weaknesses of the proposed scheme and suggested improvements

### Takeaway
The scheme is a reasonable **discretionary checklist**, but as a quantitative model it has arbitrary, un-fitted weights. It mixes contemporaneous with predictive inputs, double-counts the same rates/tech shock across three legs, and maps a "confidence" number to a 0x/0.5x/1.0x risk multiplier with no calibration. The most evidence-consistent redesign makes **event risk the primary output** (stand-aside/size) and **direction a weak, separately validated tilt**.

### Cited Findings (supporting the critique)
- Fed-related directional effects are unstable across regimes: the pre-FOMC drift disappeared after 2015, and the FOMC cycle reversed in 2017–2021. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf); [Kurov, Wolfe & Gilbert](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf) [snippet-level]
- Most rate-expectation change happens between meetings: 13 bps average absolute fed funds change between meetings vs a 2–4 bp narrow-window surprise. Rates, data and news are tightly linked. — [Knox & Vissing-Jorgensen 2026](https://www.federalreserve.gov/econres/feds/files/2026023pap.pdf)
- Index-level sentiment predictability is about 1.9 bps per SD next day and declining. — [JFQA](https://www.cambridge.org:443/core/services/aop-cambridge-core/content/view/01300E364B37863AC469C6D3FA85FBC8/S0022109023001369a.pdf/time_variation_in_the_newsreturns_relationship.pdf) [snippet-level]. Market-level sentiment effects reverse. — [Heston & Sinha](https://www.federalreserve.gov/econresdata/feds/2016/files/2016048pap.pdf)
- The hot-CPI to lower-Nasdaq mapping has prominent counterexamples (Oct 2022 reversal; Feb 2025 gains). — [Fortune](https://fortune.com/2022/10/13/why-stock-market-up-thursday-inflation-mystery-wall-street/); [TheStreet Pro](https://pro.thestreet.com/market-commentary/market-withstands-hot-cpi-but-ppi-could-be-a-different-story)
- The yield–NDX correlation sign flips between regimes. — [Bloomberg](https://www.bloomberg.com/news/articles/2022-01-26/big-tech-and-interest-rates-are-starting-to-move-in-unison-again); [FourWeekMBA](https://fourweekmba.com/ai-treasury-yields-now-move-with-ai-stocks-0-58-from-0-27/)

### Inferences — specific weaknesses
1. **Arbitrary weights.** The values 3.2, 1.5, 0.6, ×1.15, 2.0, 0.20 thresholds, and the 45/30/25/35% split are not estimated from data. With about 52 weeks per year, fitting even 5 parameters risks overfitting. The ±0.20 label thresholds have no calibration to hit rate.
2. **Contemporaneous vs predictive.** Printed surprises, last week's yield impulse and the last 48h of headlines all describe moves already in price. The literature says such information is absorbed within minutes to 1–2 days. The score then acts as a lagged momentum indicator dressed up as "macro".
3. **Double counting.** A hot CPI shows up three times: as a negative catalyst, as a hawkish `rate_bias` (FedWatch shift and 10y up), and as negative mega-cap headlines. This inflates both magnitude and "agreement" (the 30% agreement term rewards correlated inputs agreeing with each other). The result is overconfident HIGH bands exactly when information is least new.
4. **Manual overrides contaminate tests.** `direction_override` and hand-set `rate_bias` make the system non-reproducible and impossible to backtest honestly unless every weekly value is logged before the week starts.
5. **Sign polarity assumptions.** Keyword-based polarity (cpi/pce/claims means higher is bearish) is wrong for some releases and regimes. Strong NFP can be bullish (growth) or bearish (fewer cuts). The yield–tech sign flips.
6. **Confidence → size mapping.** The jump from 0x at 39% to 0.5x at 40% creates cliff effects. "Confidence" is not a calibrated probability. A LOW band of 0x could remove most trades in event-heavy weeks, without evidence that those trades were worse.
7. **Event-risk penalty only partially right.** It treats event risk as reducing *confidence in direction*. The evidence says event risk is a **time-localised volatility** issue, best handled with a time-window blackout rather than a week-long size cut. The post-print decay to 25% of `event_risk_window` is a reasonable idea but is not calibrated.
8. **Sentiment leg untestable cheaply.** The free tier allows 25 req/day and history depth is unknown. A possible multi-ticker AND-filter in the `tickers` parameter (to verify) may return near-empty results for the proposed 7-ticker query.

### Suggested improvements
- **Split outputs:**
  - (A) `event_risk_state`: a calendar-driven, objective blackout schedule and size multiplier per session and window. This is the primary output.
  - (B) `directional_tilt`: optional, small, used only as a tie-breaker with 1h/15m structure.
- **Orthogonalise:** use a single "rates/macro" factor, e.g. a weekly change in the 2y yield, *or* a FedWatch shift, *not* both plus catalysts. Drop either catalyst surprises or rate_bias to avoid double counting.
- **Replace hand weights with equal weights** (more robust under small samples) until enough logged weeks exist to estimate anything. Pre-register the thresholds.
- **Make sentiment a risk input, not a vote.** Use abnormal news volume or extreme negative tails to cut size. Or drop it until a backtest shows value.
- **Add simple, objective volatility-regime inputs** available from FRED, e.g. VIX (FRED series VIXCLS), as a size scaler.
- **Smooth the size mapping** (e.g. 0.5x–1.0x continuous) and reserve 0x for scheduled blackout windows rather than whole weeks.
- **Validate with walk-forward** on the ICT/SMC strategy's own trades: no filter vs blackout vs blackout + tilt. Keep only components that improve out-of-sample expectancy and drawdown.
- **Treat calendar anomalies as hypotheses only** (pre-FOMC overnight drift, FOMC even weeks). Do not hard-code them given the documented decay and reversal.

### Gaps
- No direct empirical test of this exact scoring scheme exists. All critique is inferred from the component literature.
- No source was found that quantifies how much an event blackout improves intraday futures strategy expectancy. This needs the user's own backtest.
