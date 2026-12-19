# Sentiment edges for Bitcoin and MNQ: tools and evidence

*Deep research, 2026-12-19. 6 search angles, 26 sources, 25 claims, each checked by 3 independent reviewers (24 kept, 1 rejected). Raw output: workflow wf_36b80ecb-2a2.*

> **Read this first.** Every claim that survived checking is about **software** (existing tools and how to build them). **None** is about whether a sentiment signal predicts Bitcoin or MNQ returns after costs. All academic sources (SSRN, arXiv, RePEc, Cambridge, BIS) were rated unreliable, mostly because this environment's network blocks those sites. Treat every signal below as **unproven** until it passes our own walk-forward test against the random baseline.

## Summary

The verified evidence covers only half the question. It shows how to build sentiment tools for Claude Code, not whether any sentiment signal makes money on Bitcoin or MNQ. Four open-source Python MCP servers are already available, and all of them install with a single command: crypto-feargreed-mcp for the alternative.me Crypto Fear & Greed index, market-data-mcp for CNN Fear & Greed with a VIX-based fallback, financial-mcp-server for CFTC COT positioning, VIX percentile, put/call ratios and Google Trends without API keys, and finbrain-mcp for paid stock-level news sentiment, put/call ratios and Reddit mention counts. None of them provides point-in-time (as-first-published) history, any evidence that its signals predict returns, crypto derivatives data (funding rates, open interest, liquidations), or anything specific to MNQ. Several are small projects with a single maintainer, or dormant, and some depend on unofficial endpoints. So the practical route is to build your own data fetchers with point-in-time storage, borrowing the code layout and transport patterns from these projects, and to treat every signal as unproven until it passes your own walk-forward test against a random baseline. None of the 24 claims that survived verification addresses academic or out-of-sample evidence of an edge after costs, so that part of the research question is still unanswered.

## Findings

### 1. (high confidence)

A Crypto Fear & Greed MCP server for Bitcoin already exists, but it is best vendored or re-implemented rather than used as a dependency. crypto-feargreed-mcp (Python, MIT license) wraps the alternative.me Fear & Greed API, which needs no key. It offers three tools: get_current_fng_tool, get_historical_fng_tool(days), and analyze_fng_trend(days), which returns the latest value, the average, a rising/falling/stable direction and the number of points. Each data source is also offered as a tool, so clients that only call tools (as Claude Code mostly does) can use it. It saves nothing: every call fetches live data, so there is no point-in-time store. It runs no backtest or predictive test. Its output is formatted text rather than JSON. It has 8 commits between March and May 2025, 53 stars and no releases, so it looks dormant.

Sources: https://github.com/kukapay/crypto-feargreed-mcp

*Checking notes:* Merges claims 0, 8, 9 and 19, each verified 3-0 against the primary repo, including main.py and the commit feed. A verifier noted that the alternative.me API is trivial to call directly, so forking saves little work. The trend logic only compares the first and last values. A related claim about installing via Smithery/uv and the Python 3.10 requirement was refuted 0-3.

### 2. (high confidence)

The only verified CNN Fear & Greed (equities) tool for MNQ is market-data-mcp, and it does not support backtesting. It scrapes an undocumented CNN endpoint (production.dataviz.cnn.io/index/fearandgreed/graphdata) using a spoofed browser User-Agent. It returns the score plus only four fixed comparison points: previous close, 1 week, 1 month and 1 year ago. On a network or HTTP error it substitutes a crude linear VIX proxy, clamp(100 - (VIX - 12) * 100/23), which has not been validated. If CNN changes its data format, the tool returns null instead of falling back. Package details: v1.0.0, released 2026-02-14, MIT license, 11 tools, no API keys needed, data from yfinance, the CoinGecko free tier, tvscreener and CNN, registered with `claude mcp add market-data -- python /path/server.py`. It has one maintainer, no provenance attestations and no Trusted Publishing. It has no crypto Fear & Greed index, no funding rates and no historical storage.

Sources: https://pypi.org/project/market-data-mcp/

*Checking notes:* Merges claims 5, 15, 16, 21 and 22, all 3-0. A verifier read server.py lines 689-770 to confirm the fallback logic. The source was labeled 'blog' but is the package's own PyPI page and wheel, which is primary for describing what it does. The CNN endpoint may break or raise terms-of-service problems.

### 3. (high confidence)

financial-mcp-server covers the equity-side positioning signals relevant to MNQ without API keys, but it makes no claim that they predict returns and has nothing for crypto. Its 42 tools include get_futures_positioning (CFTC COT for any commodity or index), get_smart_money_signal (a bullish/bearish call based on commercial hedgers), get_vix_analysis (VIX level, percentile and fear signal), get_options_snapshot (put/call ratio, ATM implied volatility, max pain) and Google Trends tools. Its news tool, get_ticker_news, returns raw yfinance headlines with no sentiment scoring. It has no NLP tools and nothing for crypto (no funding, open interest or Fear & Greed). The README contains no backtest, accuracy or out-of-sample evidence. It installs with `claude mcp add financial-mcp -- uvx financial-mcp-server` (Python 3.10+). It runs over stdio or SSE, keeps paper-trade state in SQLite, and has optional FRED tools (free key). Status: v0.1.12, released 2026-06-10, one developer.

Sources: https://pypi.org/project/financial-mcp-server/, https://github.com/arnavbhatia1/FinancialMCP

*Checking notes:* Merges claims 3, 4, 13, 14 and 20, all 3-0. Verifiers checked the README through the PyPI JSON API and grepped the v0.1.12 wheel; company.py parse_news_item only copies title, publisher, date, url and summary. 'No keys' relies on yfinance and Google Trends scraping, which are unofficial and rate-limited.

### 4. (high confidence)

finbrain-mcp is the only verified server that gives scored news sentiment, but the data is paid and covers individual stocks only, not BTC or MNQ. It is an MIT-licensed local FastMCP server wrapping the finbrain-python v2 SDK, and it needs a FinBrain key in FINBRAIN_API_KEY. Its tools cover per-ticker news, daily aggregated sentiment over a date range (news_sentiment_by_ticker), a sentiment screener across tracked stocks such as the S&P 500, put/call ratios, and Reddit mention counts collected every 4 hours. Time-series endpoints return the latest N points unless a larger limit is given. The documentation does not say whether history is point-in-time or revised, or how far back it goes. For MNQ it could only serve as an aggregate of Nasdaq-100 constituents.

Sources: https://pypi.org/project/finbrain-mcp/

*Checking notes:* Merges claims 1, 2, 10 and 11, all 3-0; claim 11 had medium verifier confidence. Package v0.3.2 was uploaded 2026-11-28. A README search found no crypto, bitcoin, futures or ETF coverage. Pricing could not be checked because finbrain.tech was unreachable from the research session.

### 5. (high confidence)

These projects provide a reusable design for building your own sentiment and positioning MCP servers in Claude Code:
- Code layout: a FastMCP registry; a client adapter that caches the data-source client; per-endpoint normalizers that return consistent, model-friendly shapes; tool functions that can be tested; and a pytest suite that runs against a fake SDK, so no network calls are needed.
- Registration: an mcpServers entry giving the command and environment variables, or `claude mcp add <name> -- <command>`.
- Transport: stdio when one local client starts the server itself, or Streamable HTTP (for example localhost:8003/mcp, no trailing slash, bound to 127.0.0.1) when several clients share one long-running process. A shared process suits a single fetcher feeding both the MNQ and BTC workflows.
- Offer each data source as a tool as well, because Claude Code mostly calls tools.
- Keep servers local: maverick-mcp, for example, has no authentication.

Sources: https://pypi.org/project/finbrain-mcp/, https://github.com/wshobson/maverick-mcp, https://github.com/kukapay/crypto-feargreed-mcp, https://pypi.org/project/financial-mcp-server/

*Checking notes:* Merges claims 7, 9, 12, 16, 20 and 23, all 3-0, from project READMEs. The claims show that these patterns are documented, not that the code is high quality. Calling the layout 'reusable' is the synthesizer's reading.

### 6. (high confidence)

MaverickMCP (v1.2.1, last commit December 2026) is worth borrowing from for its validation tooling, not for its data. It works only with equities: Yahoo Finance daily history on exchange calendars built for stocks. Its portfolio code rejects symbols such as BTC-USD or MNQ=F. Its only sentiment tool is an optional research_analyze_sentiment, which uses an LLM plus Exa or SearXNG web search. It has 12 optional backtesting tools, including backtesting_walk_forward_analysis (rolling optimize/test windows) and backtesting_monte_carlo_simulation (bootstrap of trades), installed with `uv sync --extra backtesting --extra research`. It places no orders and says outright that backtests and indicators do not predict future returns.

Sources: https://github.com/wshobson/maverick-mcp

*Checking notes:* Merges claims 6, 17, 18 and 23, all 3-0. A verifier cloned the repo and grepped it for crypto, BTC, futures, NQ= and =F with no matches. Tool counts are as stated in the README.

### 7. (medium confidence)

No verified off-the-shelf tool covers the core needs of an intraday or short-horizon BTC/MNQ sentiment strategy:
(a) Point-in-time storage of signals as first published, for backtests without look-ahead bias.
(b) BTC derivatives positioning data: funding rates, open interest, long/short ratios, liquidations.
(c) Free scored news sentiment for crypto or index futures. Free tools return raw headlines only; scored sentiment is paid and stock-level.
(d) Any out-of-sample evidence of edge.
You would have to build these yourself.

Sources: https://github.com/kukapay/crypto-feargreed-mcp, https://pypi.org/project/market-data-mcp/, https://pypi.org/project/financial-mcp-server/, https://pypi.org/project/finbrain-mcp/, https://github.com/wshobson/maverick-mcp

*Checking notes:* Inferred by combining claims 8, 11, 13, 14, 17, 21 and 23. Each underlying 'absence' was verified against READMEs and code, but the overall conclusion that nothing exists is limited to the five projects examined. Other servers, such as exchange-specific ones, were not surveyed.

### 8. (low confidence)

Recommended implementation plan, inferred from the verified gaps and patterns and not itself verified:
- Data fetchers: write thin Python fetchers for alternative.me Fear & Greed (daily), the CNN Fear & Greed endpoint (treat as fragile), VIX and VIX futures term structure, CFTC COT (weekly; key it by release date, not report date), put/call ratios, exchange funding/open interest/liquidations for BTC, and RSS/news headlines scored locally with FinBERT or an LLM.
- Point-in-time storage: write every observation into a local SQLite or Parquet store that records both the event time and the time you received it. Build all features only from what you had received as of each decision time.
- Serving: expose the store through one FastMCP server, using the registry/adapter/normalizer/fake-SDK test layout, as tools that return JSON. Run it over Streamable HTTP on localhost so the MNQ and BTC sessions share one process.
- Validation: split the data in time order into in-sample, validation and an untouched holdout. Use walk-forward retraining and include realistic costs: MNQ ticks and commission, crypto fees and funding. Compare every signal against a random-entry baseline and a shuffled-signal baseline, with a Monte Carlo bootstrap. Fix the prop firm's daily-loss and trailing-drawdown rules in advance.
- Execution: keep the servers read-only, with no order routing, until the holdout is passed.

Sources: https://pypi.org/project/finbrain-mcp/, https://github.com/wshobson/maverick-mcp, https://pypi.org/project/financial-mcp-server/, https://github.com/kukapay/crypto-feargreed-mcp

*Checking notes:* This plan combines the verified architecture (claims 7, 12 and 20), the validation tooling (claim 18) and the verified absence of point-in-time storage (claims 5, 8, 11 and 21). Signal choice and cost assumptions come from the original question, not from verified evidence of edge.

## Caveats

The main gap: none of the 24 surviving claims addresses whether any signal predicts returns. Unverified signals include news sentiment, the CNN and crypto Fear & Greed indices, VIX term structure, put/call ratios, COT, AAII, funding rates, open interest, liquidations, Google Trends and social media. Also unverified: the horizon of any effect, whether it survives costs, and whether it is predictive or only moves at the same time as price. Every claim describes software. Many sentiment gauges, Fear & Greed in particular, are partly built from recent price moves and volatility, so they may only reflect what price just did. Treat that as an untested hypothesis, not as an established finding.

The research did not verify the news APIs named in the question (GDELT, Finnhub, Marketaux, NewsAPI, CryptoPanic), their 2026 free-tier limits or terms, or AAII, StockTwits, Reddit or X API access. Do not rely on them until you have checked them directly.

Several sources were labeled 'blog' but are the packages' own PyPI or GitHub pages. Those are primary for describing what the software does, but they are self-reported and come from single-maintainer projects at early versions (0.1.x, 1.0.0), and one of them looks dormant.

Several of these tools depend on unofficial, scraped sources (the CNN endpoint, yfinance, Google Trends via pytrends, tvscreener) that can break, be rate-limited or raise terms-of-service problems. Package versions and repo state are as of December 2026 and may change.

One claim was refuted 0-3: the claim about crypto-feargreed-mcp's installation methods and Python requirement. FinBrain pricing could not be checked.

## Open questions

- What does rigorous out-of-sample evidence show, after realistic costs, for each candidate signal at intraday-to-multi-day horizons on BTC and Nasdaq-100 futures? Candidates: crypto funding rates, open-interest changes, liquidation clusters, VIX term-structure inversion, Fear & Greed extremes, and LLM-scored headlines. In particular, is the information predictive or only contemporaneous with price?
- Which free or cheap news and positioning APIs in 2026 (GDELT, Finnhub, Marketaux, CryptoPanic, exchange funding/OI endpoints, Coinglass-type aggregators) give enough timestamped history to backtest without look-ahead bias, and what do their terms allow for storing and reusing the data?
- Is FinBrain's sentiment history stored as first published or revised later, and how far back does it go? Would aggregating it across Nasdaq-100 constituents add anything for MNQ beyond index price and VIX?
- Does alternative.me's historical Fear & Greed series match what was actually published on each day, or has it been recomputed? The same question applies to the CNN index, which has no official historical API.

## Rejected claims

- (0-3) Installation into Claude can use Smithery, or uv running main.py. The project needs Python 3.10 or later (shown only by a README badge) and is MIT-licensed. — https://github.com/kukapay/crypto-feargreed-mcp

## What this means for this repo (my notes, not checked by the reviewers)

- **Evidence we already have** (`docs/research_ict_smc_mnq.md`, 2026-12-17): index-level news sentiment predicts ~1.9 bps the next day, and the effect has halved over time; the pre-FOMC drift has faded; rates and news mostly move at the same time as price instead of leading it. Macro data is most useful as an **event-risk blackout**.
- **Fear & Greed indexes are partly built from recent price and volatility**, so they may only restate what price just did. That is the first thing to test.
- **Hosts not allowed yet** (needed to build fetchers): api.alternative.me (Crypto Fear & Greed), production.dataviz.cnn.io (CNN Fear & Greed, unofficial), fapi.binance.com (funding rates and open interest), arxiv.org / papers.ssrn.com (evidence). FRED is already allowed (VIX: VIXCLS; VIX futures term structure needs CBOE).
- **Plan if you approve:** own fetchers → a point-in-time store (event time + time received) → features built only from what was known at each decision time → in-sample test against the random baseline → validation only for one pre-declared candidate. Bitcoin would need its own data, pipeline and account rules: none exist in this repo yet.
