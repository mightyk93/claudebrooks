# MNQ Weekly Bias Confidence Guideline

A repeatable workflow for computing **weekly directional bias and confidence (`0–100%`)** for Micro E-mini Nasdaq-100 (**MNQ**) futures using US macro catalysts, rate expectations, and tech-weighted news sentiment—without relying on Finviz.

> **Status in this repo (rules v0.13.2): advisory only.** The tool prints bias, confidence and a risk multiplier, but `params.yaml → bias.use_in_sizing: false`: sizing (`src/brooks/risk/`) and the filters ignore it until a rule change is approved and the filter is backtested on the strategy's own trades. The multiplier can only reduce size (1.0x / 0.5x / 0x), never increase it. Code: `src/brooks/advisor/weekly_bias.py`. Weights: `rules/params.yaml → bias`.

---

## 1. Purpose & Scope

- **What this does:** Sets a weekly/pre-session directional tilt (`BULLISH`, `BEARISH`, or `NEUTRAL`) and a risk multiplier (`0.0x`, `0.5x`, or `1.0x`) to govern execution of **FVG / Order Block / liquidity-sweep** setups.
- **What this does not do:** It does not replace price action, liquidity sweeps, invalidation stops, or session timing. High confidence never justifies overriding a hard stop-loss.

---

## 2. Core Data Sources (No Finviz Required)

1. **Macro Calendar (Tier-1 & Tier-2 USD events):** CPI, Core PCE, NFP, FOMC, ISM PMI, Initial Jobless Claims. In this repo `--from-calendar` pulls the week's USD events from the same public calendar the cockpit uses (`brooks.data.calendar_fetch`, ShowMyTrades) and writes `catalysts.json`.
2. **Rate Expectations:** weekly shifts in FedWatch cut/hike probabilities and the US 10-Year yield impulse (`rate_bias` in `[-1.0, +1.0]`), set by hand. FRED (`DGS10`) is reachable from this environment if you want the 10Y series.
3. **Mega-Cap / Index News Sentiment:** optional, Alpha Vantage `NEWS_SENTIMENT` for `QQQ,NVDA,MSFT,AAPL,META,AMZN,GOOGL`, **one request per ticker** (a comma list only returns articles that mention all of them). Free tier ≈ 25 requests/day, so run it once per prep. Without a key, or with `--offline`, the news component is **left out** (this repo does not use sample headlines: fake data would move the score).

---

## 3. Scoring Logic & Risk Bands

### Directional Bias Score (`-1.0` to `+1.0`)
Weighted average of these components (score × weight):
- **Macro catalysts:** Tier-1 (`3.2`), Tier-2 (`1.5`), Tier-3 (`0.6`); printed events (`actual` and `forecast` known) get a `1.15x` boost.
  - Score = `direction_override` if set; else `polarity × (actual − forecast) / max(|forecast|, 0.1) × 2.0`, clipped to `[-1, 1]`.
  - Polarity is `−1` (hot print = bearish) when the name contains `cpi`, `pce`, `inflation`, `ppi`, `claims` or `price index`; otherwise `+1` (beat = bullish).
  - An unprinted event with no override has no direction: it only adds event risk.
- **Rate regime:** `rate_bias` (`+1.0` dovish tailwind … `−1.0` hawkish headwind), weight `2.0`.
- **News sentiment:** each headline's Alpha Vantage score ÷ 0.35 (clipped), decayed with a **48-hour half-life**; weight `1.5 × min(1, decayed count ÷ 10)`. Headlines after the evaluation time are never used.
- **Labels:** `>= +0.20` = `BULLISH`, `<= -0.20` = `BEARISH`, otherwise `NEUTRAL`.

### Confidence Score (`0%` to `100%`)
`100 × clip(0.45 × magnitude + 0.30 × agreement + 0.25 × catalyst strength − 0.35 × max event risk, 0, 1)`
- magnitude = `min(1, |bias| ÷ 0.5)`
- agreement = share of total weight whose score has the same sign as the bias
- catalyst strength = `min(1, catalyst weight with a view ÷ 6.4)` (two Tier-1 views = full)
- max event risk = largest `event_risk_window`; after the release time (or once printed) it keeps 25%

| Confidence Band | Risk Multiplier | FVG / OB Execution Rule |
| :--- | :--- | :--- |
| **70–100% (`HIGH`)** | `1.0x` | Full planned risk; favor with-bias FVG/OB continuations after liquidity sweeps. |
| **40–69% (`MODERATE`)** | `0.5x` | Half size; require a clean structure shift + sweep and take earlier partials. |
| **0–39% (`LOW`)** | `0.0x` | Stand aside or minimal probe size; avoid forcing trend setups in chop or pre-event risk. |

Values marked *U* (yours) or *G* (my guess) in `params.yaml`. Hard rules still apply: max 3 MNQ, $150 / distance÷12 risk cap, news blackout T−2 to T+2 min, flat by 15:55 ET.

---

## 4. Quick Start Commands

Run from the repo root (`pip install -e .` once). `python mnq_weekly_bias.py …` and `python -m brooks.advisor.weekly_bias …` are the same.

```bash
# 1a. Starter template (one-time)
python mnq_weekly_bias.py --write-template journal/bias/catalysts.json
# 1b. Or build this week's catalysts.json from the live USD calendar
python mnq_weekly_bias.py --from-calendar journal/bias/catalysts.json

# 2. Run (default file: journal/bias/catalysts.json; live news only if ALPHAVANTAGE_API_KEY is set)
python mnq_weekly_bias.py --catalysts-file journal/bias/catalysts.json

# 3. Offline (skips live news)
python mnq_weekly_bias.py --offline

# 4. JSON for logs/agents; --log appends to journal/bias/log.csv; --now evaluates at a past time
python mnq_weekly_bias.py --json --log
python mnq_weekly_bias.py --now 2026-12-14T13:00:00Z
```

### Live News Setup (Optional)
```bash
export ALPHAVANTAGE_API_KEY="your_api_key_here"   # or one line ALPHAVANTAGE_API_KEY=... in the gitignored .env; never commit it (the repo is public)
```
In a Claude cloud session the host `www.alphavantage.co` must also be allowed by the environment's network.

---

## 5. `catalysts.json` Schema Reference

```json
{
  "rate_regime": { "rate_bias": -0.25, "weight": 2.0 },
  "catalysts": [
    {
      "name": "US CPI / Inflation Release",
      "tier": 1,
      "scheduled_utc": "2026-12-18T13:30:00Z",
      "actual": null,
      "forecast": null,
      "direction_override": -0.35,
      "event_risk_window": 0.25
    }
  ]
}
```

| Field | Type | Description |
| :--- | :--- | :--- |
| `rate_bias` | float (`-1.0` to `+1.0`) | Positive = dovish/easing tailwind for MNQ; negative = hawkish/yield headwind. |
| `name` | string | Event name (keywords like `cpi`, `pce`, `inflation`, `ppi`, `claims` control surprise polarity). |
| `tier` | int (`1`, `2`, `3`) | `1` = major macro (CPI, Core PCE, NFP, FOMC), `2` = secondary, `3` = minor. |
| `scheduled_utc` | ISO-8601 string | Release timestamp in UTC. Once passed, `event_risk_window` decays to 25% of its value. |
| `actual` / `forecast` | float or `null` | Fill in after release to compute normalized surprise polarity automatically. |
| `direction_override` | float or `null` | Manual directional bias (`-1.0` to `+1.0`) for qualitative or pre-release views. |
| `event_risk_window` | float (`0.0` to `1.0`) | Confidence penalty applied ahead of binary releases. |

---

## 6. Weekly Operational Checklist

- **Sunday Prep:**
  - [ ] `--from-calendar` (or edit by hand) to load the week's USD Tier-1 and Tier-2 events into `catalysts.json`.
  - [ ] Update `rate_regime.rate_bias` based on FedWatch pricing and 10Y yield trend.
  - [ ] Set `event_risk_window` (`0.2–0.5`) on major unprinted binary events (CPI, NFP, FOMC).
  - [ ] Run with `--log` and record the baseline bias, confidence band, and risk multiplier.
- **Post-Release Update:**
  - [ ] Enter `actual` and `forecast` (or clear `direction_override` if using auto surprise mapping).
  - [ ] Re-run (`--log`) before the next prime liquidity window (London open, US pre-market, or NY cash open).
- **End-of-Week Review:**
  - [ ] Compare actual trade expectancy and drawdown against the logged confidence band (`HIGH` vs. `MODERATE` vs. `LOW`).

---

## 7. Research caveats (deep research 2026-12-17, `docs/research_ict_smc_mnq.md`)

- Evidence supports macro data mainly as an **event-risk / stand-aside** input. Direction from rates and news is mostly contemporaneous (already in price); index-level news sentiment predicts ~2 bps next day.
- A hot CPI can be counted three times (catalyst, rates, headlines), and the agreement term then rewards that overlap. Treat `HIGH` with care.
- Strong NFP can be bullish or bearish depending on the rate regime; keyword polarity is a simplification.
- To use it as a filter it must be logged **before** each week/session (`--log`) and tested walk-forward on the strategy's own trades: no filter vs blackout only vs blackout + direction.

---

## 8. VIX confirmation (rules v0.13.2, `src/brooks/advisor/vix.py`)

Printed on every run (`VIX … -> CONFIRMED / CONFLICT / UNCONFIRMED / NO_DATA`). Not a weighted component, so it does not double-count the rates and news inputs.

- **Data:** daily VIX close (`VIXCLS`) from ALFRED (alfred.stlouisfed.org), the archive of values as published. Only closes dated **before** today's New York date are used. Cached in `data/raw/vixcls_alfred.csv` (gitignored); `--offline` uses the cache.
- **State** (`params.yaml → bias.vix`, all *G*):
  - `RISK_OFF`: close ≥ 25, or close ≥ 20-day average × 1.15
  - `RISK_ON`: close < 20 and close ≤ 20-day average × 0.95
  - `NEUTRAL`: otherwise
- **Confirmation:** BULLISH + RISK_ON or BEARISH + RISK_OFF = `CONFIRMED`; BULLISH + RISK_OFF or BEARISH + RISK_ON = `CONFLICT`; otherwise `UNCONFIRMED`.
- **Effect (advisory):** `CONFLICT` caps the risk multiplier at 0.5x. Nothing raises it. Sizing still ignores the multiplier (`use_in_sizing: false`).
- Untested: the thresholds are guesses until a walk-forward test on the strategy's own trades.
