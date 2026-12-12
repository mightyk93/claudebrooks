"""User's 'MFFU 50K Pro MNQ Playbook' (15m ORB + VWAP/21EMA pullback). Exploratory; not rules.
IN-SAMPLE by default (2021-2024). Fixed 3 MNQ, New York time, fills on 1-min bars.

ORB  : range = 09:30-09:45 high/low; skip day if range > 65 pts. Signal = first 5m close beyond the range
       (fresh cross) on bars closing 09:50-11:00.
       A: enter next 1m open (market, +1 tick).
       B: after the breakout, within 6 bars, a 5m bar whose low touches the broken line and closes back
          beyond it (rejection) -> enter next open. Cancelled if a bar closes back inside first.
VWAP : entries 10:00-14:00. 15m bias = last closed 15m close above session VWAP and 15m EMA21 rising
       (ema[k] > ema[k-2]). 5m bar low <= top of [EMA21_5m, VWAP] zone, low >= zone bottom - 5,
       close > zone top, close > open -> enter next open.
Stop : distance = max(S, distance to signal-bar extreme + 1 tick) ("beyond the candle");
       skip if > 20 pts. 'fixed' variant uses S only. Target = fixed T pts.
Day  : 1 win and done; stop after 2 losses; no overlap; flat 15:50; FOMC/minutes days: flat 13:58, no
       entries after 13:30. 10:00 news (ISM mfg = 1st business day, ISM services = 3rd business day;
       rule-based approximation): no entry on 5m signals closing 10:00 or 10:05.
Costs: market entry and stop exits +1 tick slip; $1.20 RT per micro.
"""
import sys, datetime as dt
import numpy as np
import pandas as pd
from brooks.data.loader import load_ohlcv

ET, TICK, PV, COMM, QTY = "America/New_York", 0.25, 2.0, 1.20, 3
MAXSTOP, ORB_MAX = 20.0, 65.0


def ism_days(dates):
    out = set()
    bd = pd.bdate_range(min(dates), max(dates) + dt.timedelta(days=40))
    bd = bd[~((bd.month == 1) & (bd.day == 1))]
    for (y, mth), g in pd.Series(bd, index=bd).groupby([bd.year, bd.month]):
        if len(g) >= 3: out.add(g.iloc[0].date()); out.add(g.iloc[2].date())
    return out


def build(raw):
    et = raw.index.tz_convert(ET)
    df = raw.copy(); df["et"] = et
    df["td"] = (et + pd.Timedelta(hours=6)).date
    m5 = raw.resample("5min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    m15 = raw.resample("15min", label="left", closed="left").agg({"close": "last"}).dropna()
    m5["ema21"] = m5.close.ewm(span=21, adjust=False).mean()
    m15["ema21"] = m15.close.ewm(span=21, adjust=False).mean()
    m15["rising"] = m15.ema21 > m15.ema21.shift(2)
    return df, m5, m15


def run_path(o, h, l, c, k0, direction, entry_px, stop_d, tgt_d, k_flat):
    """1m path from index k0 (entry bar). Prices already oriented (direction applied outside)."""
    fill = entry_px + TICK
    stop, tgt = fill - stop_d, fill + tgt_d
    mae = 0.0
    for k in range(k0, k_flat + 1):
        mae = max(mae, fill - l[k])
        if l[k] <= stop:
            return min(stop, o[k]) - TICK - fill, min(mae, fill - (min(stop, o[k]) - TICK)), k
        if h[k] > tgt:
            return tgt - fill, mae, k
    return c[k_flat] - fill, mae, k_flat


def day_signals(day1, d5, m15, vwap_5, fomc, ism, cfg):
    """Return candidate signals [(sig_close_ts, setup, dir, stop_d, tgt_d)] for one day, oriented both sides."""
    sigs = []
    t5 = d5.index.tz_convert(ET)
    close_t = t5 + pd.Timedelta(minutes=5)
    hm = np.array([x.hour * 60 + x.minute for x in close_t])
    news_bad = lambda i: ism and hm[i] in (600, 605)
    late_ok = lambda i: not (fomc and hm[i] > 810)
    o5, h5, l5, c5 = (d5[k].to_numpy() for k in ("open", "high", "low", "close"))
    first3 = (hm >= 575) & (hm <= 585)
    if first3.sum() == 3:
        orh, orl = h5[first3].max(), l5[first3].min()
        if orh - orl <= ORB_MAX:
            for side in (1, -1):
                lvl = orh if side > 0 else -orl
                O, H, L, C = (o5, h5, l5, c5) if side > 0 else (-o5, -l5, -h5, -c5)
                for i in range(1, len(C)):
                    if not (590 <= hm[i] <= 660): continue
                    if C[i] > lvl and C[i-1] <= lvl:
                        # option A
                        if cfg["setup"] == "orbA" and not news_bad(i) and late_ok(i):
                            sigs.append((close_t[i], side, C[i] - L[i] + TICK))
                        if cfg["setup"] == "orbB":
                            for j in range(i + 1, min(i + 7, len(C))):
                                if C[j] <= lvl: break
                                if L[j] <= lvl and not news_bad(j) and late_ok(j) and hm[j] <= 690:
                                    sigs.append((close_t[j], side, C[j] - L[j] + TICK)); break
                        break   # first breakout per side only
    if cfg["setup"] == "vwap":
        e5 = d5.ema21.to_numpy(); vw = vwap_5
        b_close = m15.reindex(m15.index[m15.index + pd.Timedelta(minutes=15) <= close_t[-1]])
        for side in (1, -1):
            O, H, L, C = (o5, h5, l5, c5) if side > 0 else (-o5, -l5, -h5, -c5)
            E, V = (e5, vw) if side > 0 else (-e5, -vw)
            for i in range(len(C)):
                if not (600 <= hm[i] <= 840) or news_bad(i) or not late_ok(i) or np.isnan(V[i]): continue
                # last closed 15m bar at close_t[i]
                k = m15.index.searchsorted(close_t[i] - pd.Timedelta(minutes=15), side="right") - 1
                if k < 2: continue
                c15, rising = m15.close.iloc[k], m15.ema21.iloc[k] > m15.ema21.iloc[k-2]
                ts15_close = m15.index[k] + pd.Timedelta(minutes=15)
                j = np.searchsorted(close_t, ts15_close) if ts15_close >= close_t[0] else -1
                if j < 0 or j >= len(V) or close_t[j] != ts15_close: continue
                v15 = vw[j]
                bias = (c15 > v15 and rising) if side > 0 else (c15 < v15 and not rising and m15.ema21.iloc[k] < m15.ema21.iloc[k-2])
                if not bias: continue
                top, bot = max(E[i], V[i]), min(E[i], V[i])
                if L[i] <= top and L[i] >= bot - 5 and C[i] > top and C[i] > O[i]:
                    sigs.append((close_t[i], side, C[i] - L[i] + TICK))
    return sigs


def backtest(raw, cfgs, lo, hi, fomc_days):
    df, m5, m15 = build(raw)
    ism = ism_days([lo, hi])
    rows, days = [], []
    for td, g in df.groupby("td"):
        if not (lo <= td <= hi): continue
        et = g.et
        mins = et.dt.hour.to_numpy() * 60 + et.dt.minute.to_numpy()
        rth = g[(mins >= 570) & (mins < 960)]
        if len(rth) < 300: continue
        days.append(td)
        rm = mins[(mins >= 570) & (mins < 960)]
        tp = (rth.high + rth.low + rth.close) / 3
        vwap1 = ((tp * rth.volume).cumsum() / rth.volume.cumsum().replace(0, np.nan)).to_numpy()
        d5 = m5.loc[rth.index[0]:rth.index[-1]]
        # vwap at each 5m close = vwap1 at last 1m bar of that 5m bar
        pos = np.searchsorted(rth.index, d5.index + pd.Timedelta(minutes=4))
        vwap_5 = np.where(pos < len(vwap1), vwap1[np.minimum(pos, len(vwap1) - 1)], np.nan)
        fomc = td in fomc_days
        o, h, l, c = (rth[k].to_numpy() for k in ("open", "high", "low", "close"))
        k_flat = int(np.searchsorted(rm, 13 * 60 + 57 if fomc else 15 * 60 + 49, side="right") - 1)
        cands = []
        for cfg in cfgs:
            for ts, side, cdl in day_signals(rth, d5, m15, vwap_5, fomc, td in ism, cfg):
                cands.append((ts, cfg, side, cdl))
        cands.sort(key=lambda x: x[0])
        busy_until, wins, losses = -1, 0, 0
        for ts, cfg, side, cdl in cands:
            if wins >= 1 or losses >= 2: break
            k0 = int(np.searchsorted(rth.index, ts))
            if k0 >= k_flat or k0 <= busy_until: continue
            S, T = cfg["S"], cfg["T"]
            stop_d = S if cfg.get("fixed") else max(S, cdl)
            if stop_d > MAXSTOP: rows.append(dict(td=td, setup=cfg["name"], skipped=True)); continue
            O, H, L, C = (o, h, l, c) if side > 0 else (-o, -l, -h, -c)
            pnl, mae, kx = run_path(O, H, L, C, k0, side, O[k0], stop_d, T, k_flat)
            usd = QTY * (pnl * PV - COMM)
            rows.append(dict(td=td, setup=cfg["name"], skipped=False, side=side, pnl=pnl, mae=mae,
                             usd=usd, stop=stop_d, hm=rm[k0]))
            busy_until = kx; wins += usd > 0; losses += usd <= 0
    return pd.DataFrame(rows), days


def mffu_mc(daily, trough, n=5000, max_days=60, seed=0):
    """Bootstrap whole days (incl. no-trade days). EOD trailing $2,000, lock 50,100, +3,000, 50% consistency."""
    rng = np.random.default_rng(seed); res = {"pass": 0, "fail": 0, "timeout": 0}; dpass = []
    D, Tr = np.asarray(daily), np.asarray(trough)
    for _ in range(n):
        bal = peak = 50000.0; floor = 48000.0; best = 0.0; traded = 0; out = "timeout"
        for d in range(max_days):
            x = rng.integers(len(D))
            if bal + Tr[x] <= floor: out = "fail"; break
            bal += D[x]; traded += D[x] != 0; best = max(best, D[x])
            if bal <= floor: out = "fail"; break
            peak = max(peak, bal); floor = min(peak - 2000, 50100)
            prof = bal - 50000
            if prof >= 3000 and traded >= 2 and best <= 0.5 * prof: out = "pass"; dpass.append(d + 1); break
        res[out] += 1
    r = {k: v / n for k, v in res.items()}; r["med_days"] = float(np.median(dpass)) if dpass else np.nan
    return r


def report(name, t, days):
    sk = int(t.skipped.sum()) if len(t) else 0
    t = t[~t.skipped] if len(t) else t
    daily = t.groupby("td").usd.sum().reindex(days, fill_value=0.0)
    # intraday trough per day: cum before trade - mae
    tro = {}
    for td, g in t.groupby("td"):
        cum, lo_ = 0.0, 0.0
        for r in g.itertuples():
            lo_ = min(lo_, cum - QTY * r.mae * PV); cum += r.usd
        tro[td] = lo_
    trough = pd.Series(tro).reindex(days, fill_value=0.0)
    eq = daily.cumsum(); mdd = (eq - eq.cummax()).min()
    mc = mffu_mc(daily.to_numpy(), trough.to_numpy())
    print(f"{name}: trades={len(t)} skipped(stop>20)={sk} days_traded={int((daily!=0).sum())}/{len(days)} "
          f"win={np.mean(t.usd>0):.1%} avg$={t.usd.mean():+.1f} $/day={daily.mean():+.2f} total=${daily.sum():,.0f} "
          f"green={np.mean(daily>0):.1%} >=150={np.mean(daily>=150):.1%} red={np.mean(daily<0):.1%} maxDD=${mdd:,.0f} "
          f"| MFFU60d pass={mc['pass']:.0%} fail={mc['fail']:.0%} timeout={mc['timeout']:.0%} med_days={mc['med_days']}")
    sys.stdout.flush()
    return t


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "in_sample"
    assert which in ("in_sample", "validation")
    raw = load_ohlcv(f"data/{which}/mnq_1m.parquet")
    if which == "validation":   # warm up EMAs with in-sample tail
        raw = pd.concat([load_ohlcv("data/in_sample/mnq_1m.parquet").iloc[-20000:], raw]).sort_index()
    lo, hi = ((dt.date(2021, 1, 1), dt.date(2024, 12, 31)) if which == "in_sample"
              else (dt.date(2025, 1, 1), dt.date(2026, 6, 30)))
    news = pd.read_csv("config/news_calendar.csv", parse_dates=["ts"])
    fomc = {pd.Timestamp(x).tz_convert(ET).date() for x, e in zip(news.ts, news.event) if e.startswith("FOMC")}
    grid = []
    for st in ("orbA", "orbB"):
        for S, T in ((15, 30), (20, 40), (15, 25)):
            for fx in (False, True):
                grid.append(dict(name=f"{st} {S}/{T}{' fixed' if fx else ''}", setup=st, S=S, T=T, fixed=fx))
    for S, T in ((15, 25), (15, 30)):
        for fx in (False, True):
            grid.append(dict(name=f"vwap {S}/{T}{' fixed' if fx else ''}", setup="vwap", S=S, T=T, fixed=fx))
    for cfg in grid:
        t, days = backtest(raw, [cfg], lo, hi, fomc)
        report(f"[{which}] {cfg['name']}", t, days)
    combo = [dict(name="orbA", setup="orbA", S=20, T=40), dict(name="vwap", setup="vwap", S=15, T=30)]
    t, days = backtest(raw, combo, lo, hi, fomc)
    report(f"[{which}] COMBINED orbA 20/40 + vwap 15/30 (playbook)", t, days)
