"""Swing-sweep trend following on hourly candles: gold, silver, Brent crude and Bitcoin.

A variation on the Turtle test. The rules were fixed before testing:

    Swing      An hourly candle whose high is above the highs of the 5 candles on each side
               is a swing high (a swing low is the mirror). It only counts once those 5 later
               candles have closed, so nothing is known before it could be seen on a chart.
    Entry      Every time price trades through a swing high that has not been taken out yet,
               buy at that level (a buy-stop order); every time it trades through a swing low,
               sell. Each sweep is its own trade of one unit, so several can be open at once.
    Stop       Fixed stop 2 ATR from the entry. ATR = the Turtles' N (20-candle average true
               range, Wilder smoothing), measured when the trade opens.
    Trailing   2 ATR behind the best hourly high (longs) or low (shorts) since the entry,
               updated as each hour closes. It never moves back.
    Exit       No take profit: a trade ends only when price hits the nearer of the two stops.
    Versions   Intraday: closed at 23:55 server time (before the 00:00 swap), no entries
               from 23:00. Overnight: held until a stop is hit, swap charged.
    Fills      Executed on the 1-minute candles inside each hour. Orders fill at their level,
               or at the open if price gaps through. If the minute that filled the entry also
               reaches the fixed stop, the stop counts (worst case).
    Costs      Recorded spread + commission (IC Markets Raw charges $7 a lot on metals only)
               + swap in the overnight version.

It only READS price data from MT5. It never places a trade.

Run (MT5 open on your demo account):
    py strategies/sweep_trend.py            gold, silver, Brent, Bitcoin (downloads anything missing)
    py strategies/sweep_trend.py refresh    re-download first
"""

import sys

import numpy as np
import pandas as pd

import backtest as bt
import quant_lab as ql
import turtle as tu

OUT_DIR = bt.HERE / "results" / "test6_turtle"   # this test's reports and trade lists

SETTINGS = {
    "swing": 5,                 # candles each side
    "atr": 20,
    "stop_atr": 2.0,            # fixed stop
    "trail_atr": 2.0,           # trailing stop
    "flat_at": "23:55",
    "no_entry_from": "23:00",
    "zero_spread_fill": 0.05,
    "ltf_bars": 3000000,
    "h1_bars": 100000,
    "daily_bars": 20000,
    "markets": ["gold", "silver", "brent", "btc"],
}


# ======================================================================
# Preparation
# ======================================================================
def prepare(m1, s):
    h1 = tu.resample(m1, "1h")
    first = m1.index.searchsorted(h1.index)
    last = np.r_[first[1:], len(m1)]
    n = s["swing"]
    hs, ls = h1["high"], h1["low"]
    sh = (hs > hs.rolling(n).max().shift(1)) & (hs > hs.shift(-n).rolling(n).max())
    sl = (ls < ls.rolling(n).min().shift(1)) & (ls < ls.shift(-n).rolling(n).min())
    # intraday cut-off for every minute: close at the open of the first minute at or after
    # 23:55 that day, or at the close of the day's last minute if the market shuts earlier
    idx = m1.index
    mins = idx.hour * 60 + idx.minute
    hh, mm = map(int, s["flat_at"].split(":"))
    day = idx.normalize()
    pos = np.arange(len(idx))
    late = mins >= hh * 60 + mm
    df = pd.DataFrame({"day": day, "pos": pos, "late": late})
    first_late = df[df["late"]].groupby("day")["pos"].min()
    last_pos = df.groupby("day")["pos"].max()
    fl = first_late.reindex(day).to_numpy()
    lp = last_pos.reindex(day).to_numpy()
    cut = np.where(np.isnan(fl), lp, fl).astype(np.int64)            # minute index where the day ends
    cut_at_open = ~np.isnan(fl)                                       # True: exit at that minute's open
    hh, mm = map(int, s["no_entry_from"].split(":"))
    P = dict(h1=h1, first=first, last=last, H=hs.to_numpy(), L=ls.to_numpy(),
             N=tu.turtle_n(h1, s["atr"]).shift(1).to_numpy(),
             sh=np.flatnonzero(sh.to_numpy()), sl=np.flatnonzero(sl.to_numpy()),
             mo=m1["open"].to_numpy(), mh=m1["high"].to_numpy(), ml=m1["low"].to_numpy(),
             mc=m1["close"].to_numpy(), sp=m1["spread_usd"].to_numpy(), idx=idx,
             cut=cut, cut_at_open=cut_at_open, no_entry=(mins >= hh * 60 + mm))
    return P


def first_true(fn, start, end, chunk=256):
    """First index i in [start, end) where fn(a, b)[i - a] is True, searching in growing chunks."""
    a = start
    while a < end:
        b = min(end, a + chunk)
        hit = np.flatnonzero(fn(a, b))
        if hit.size:
            return a + int(hit[0])
        a, chunk = b, chunk * 2
    return -1


# ======================================================================
# One trade
# ======================================================================
def trade(P, d, level, j, s, intraday):
    """A sweep of `level` (d=1: a swing high, buy; d=-1: a swing low, sell) in hour j or later.
    Works on sign-flipped prices for shorts so the long logic serves both."""
    g = d
    H, L = (P["H"], P["L"]) if d == 1 else (-P["L"], -P["H"])
    mo = g * P["mo"]
    mh, ml = (P["mh"], P["ml"]) if d == 1 else (-P["ml"], -P["mh"])
    lv = g * level
    first, last = P["first"], P["last"]
    nh = len(H)
    # 1. the hour in which price first goes past the level
    jj = first_true(lambda a, b: H[a:b] > lv, j, nh)
    if jj < 0:
        return None
    seg = slice(first[jj], last[jj])
    k = first[jj] + int(np.flatnonzero(mh[seg] > lv)[0])
    N0 = P["N"][jj]
    if not N0 == N0 or N0 <= 0:
        return dict(skip=True, hour=jj)
    if intraday and P["no_entry"][k]:
        return dict(skip=True, hour=jj)
    fill = max(mo[k], lv)
    fixed = fill - s["stop_atr"] * N0
    kmax = P["cut"][k] if intraday else len(mo)      # last tradable minute bound (see cut_at_open)
    end_k = kmax if (not intraday or P["cut_at_open"][k]) else kmax + 1
    rec = dict(hour=jj, k_in=k, fill=fill, n=N0, d=d)

    def done(kx, px, why):
        rec.update(k_out=kx, exit=px, why=why)
        return rec

    # 2. worst case inside the entry minute
    if ml[k] <= fixed:
        return done(k, fixed, "stop (same minute)")
    # 3. rest of the entry hour: only the fixed stop
    a, b = k + 1, min(last[jj], end_k)
    if a < b:
        hit = np.flatnonzero(ml[a:b] <= fixed)
        if hit.size:
            kx = a + int(hit[0])
            return done(kx, min(mo[kx], fixed), "fixed stop")
    best = max(fill, mh[k:max(k + 1, b)].max())
    # 4. later hours: stop = max(fixed, best high so far - 2 ATR), updated at each hour close
    j_end = nh
    if intraday:
        j_end = int(np.searchsorted(first, end_k, side="left"))       # hours starting before the cut
    trail = s["trail_atr"] * N0
    pos = jj + 1
    chunk = 128
    while pos < j_end:
        e = min(j_end, pos + chunk)
        prevmax = np.maximum.accumulate(np.r_[best, H[pos:e - 1]]) if e - 1 > pos else np.array([best])
        prevmax = np.maximum(prevmax, best)
        stop = np.maximum(fixed, prevmax - trail)
        hit = np.flatnonzero(L[pos:e] <= stop)
        if hit.size:
            h_ = pos + int(hit[0])
            st = stop[hit[0]]
            a, b = first[h_], min(last[h_], end_k)
            mins_hit = np.flatnonzero(ml[a:b] <= st)
            if mins_hit.size:
                kx = a + int(mins_hit[0])
                return done(kx, min(mo[kx], st), "fixed stop" if st <= fixed else "trailing stop")
            break                                                    # low came after the cut-off
        best = max(best, H[pos:e].max())
        pos, chunk = e, chunk * 2
    if intraday:
        kx = kmax
        return done(kx, mo[kx] if P["cut_at_open"][k] else P["mc"][kx] * g, "end of day")
    kx = len(mo) - 1
    return done(kx, g * P["mc"][kx], "end of data")


# ======================================================================
# Every sweep
# ======================================================================
def simulate(P, s, intraday, comm, swap_info=None):
    n = s["swing"]
    rows = []
    for d, swings, arr in ((1, P["sh"], P["H"]), (-1, P["sl"], P["L"])):
        for i in swings:
            a = i + n + 1                 # first hour after the swing is confirmed
            if a >= len(arr):
                continue
            r = trade(P, d, arr[i], a, s, intraday)
            if r is None or r.get("skip"):
                continue
            rows.append(r)
    if not rows:
        return pd.DataFrame()
    t = pd.DataFrame(rows)
    g = t["d"].to_numpy()
    t["entry"] = g * t["fill"]                       # back to real prices
    t["exit"] = g * t["exit"]
    t["time"] = P["idx"][t["k_in"].to_numpy()]
    t["exit_time"] = P["idx"][t["k_out"].to_numpy()]
    t["direction"] = t["d"]
    t["gross"] = g * (t["exit"] - t["entry"])
    t["cost"] = P["sp"][t["k_in"].to_numpy()] + comm
    t["swap"] = 0.0
    if not intraday and swap_info is not None:
        t["swap"] = ql.swap_cost(t["time"], t["exit_time"], g, t["entry"].to_numpy(), swap_info)
    t["net"] = t["gross"] - t["cost"] + t["swap"]
    risk = s["stop_atr"] * t["n"]
    t["r_net"] = t["net"] / risk
    t["r_gross"] = t["gross"] / risk
    t["cost_r"] = t["cost"] / risk
    t["swap_r"] = t["swap"] / risk
    t["hours"] = (t["exit_time"] - t["time"]).dt.total_seconds() / 3600
    t = t.sort_values("time").reset_index(drop=True)
    return t[["time", "exit_time", "direction", "entry", "exit", "n", "why", "hours", "gross", "cost", "swap",
              "net", "r_gross", "r_net", "cost_r", "swap_r"]].rename(columns={"why": "exit_reason"})


def one_at_a_time(t):
    """Only the trades that start after the previous chosen one has closed."""
    keep, free = [], pd.Timestamp.min
    for i, r in t.iterrows():
        if r["time"] > free:
            keep.append(i)
            free = r["exit_time"]
    return t.loc[keep]


# ======================================================================
# Report
# ======================================================================
def tline(name, t, extra=True):
    if t is None or len(t) < 2:
        return f"  {name:<34}too few trades"
    x = t["r_net"]
    out = (f"  {name:<34}{len(t):>7}{(t['net'] > 0).mean():>6.0%}{x.mean():>+8.3f}"
           f"{x.mean() / x.std() * np.sqrt(len(x)):>+7.1f}{t['r_gross'].mean():>+8.3f}")
    if extra:
        lo, sh = t[t.direction == 1], t[t.direction == -1]
        out += (f"{lo['r_net'].mean():>+7.2f}{sh['r_net'].mean():>+7.2f}"
                f"{t.loc[t.net > 0, 'r_net'].mean():>+7.2f}{t['hours'].median():>7.1f}"
                f"{(t['exit_reason'] == 'trailing stop').mean():>7.0%}{(t['exit_reason'] == 'end of day').mean():>6.0%}"
                f"{t['cost_r'].median():>7.2f}{t['swap_r'].mean():>+7.2f}")
    return out


HEAD = (f"  {'':<34}{'trades':>7}{'win':>6}{'avg R':>8}{'t':>7}{'before':>8}{'longs':>7}{'shorts':>7}"
        f"{'win R':>7}{'hours':>7}{'trail':>7}{'eod':>6}{'cost R':>7}{'swap R':>7}")


def run(data, s):
    """data: {market: (1-minute candles, commission per unit, MT5 symbol info or None)}"""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    def say(x=""):
        print(x)
        out.append(x)

    say("\nSWING-SWEEP TREND FOLLOWING, hourly candles, executed on 1-minute data")
    say(f"Swing = {s['swing']} candles each side. Buy every sweep of a swing high, sell every sweep of a swing low "
        f"(each its own trade). Fixed stop {s['stop_atr']:g} ATR, trailing stop {s['trail_atr']:g} ATR behind the best")
    say("hourly high/low since entry. No take profit. ATR = 20-candle N at entry. R = profit / 2 ATR.")
    say("'before' = before costs; 'hours' = median time in the trade; 'trail' = share ended by the trailing stop;")
    say("'eod' = share closed at 23:55; 'swap R' = average swap per trade in R (overnight only).")
    results, all_t = {}, []
    prepared = {}
    for market, (m1, comm, info) in data.items():
        if m1 is None or len(m1) < 10000:
            continue
        prepared[market] = prepare(m1, s)
    for intraday in (True, False):
        say()
        say("INTRADAY (flat by 23:55, no swap)" if intraday else "OVERNIGHT (held until a stop, swap charged)")
        say(HEAD)
        for market, (m1, comm, info) in data.items():
            if market not in prepared:
                say(f"  {tu.NAMES[market]:<34}no data")
                continue
            t = simulate(prepared[market], s, intraday, comm, info)
            results[(intraday, market)] = t
            say(tline(f"{tu.NAMES[market]} {m1.index[0]:%b %Y}-{m1.index[-1]:%b %y}", t))
            if len(t):
                all_t.append(t.assign(market=market, version="intraday" if intraday else "overnight"))
        pooled = [results[(intraday, m)] for m in data if (intraday, m) in results and len(results[(intraday, m)])]
        if pooled:
            say(tline("All markets together", pd.concat(pooled), extra=False))
        say("  One trade at a time per market (a check: the first sweep wins, later ones are skipped while it runs):")
        for market in data:
            t = results.get((intraday, market))
            if t is not None and len(t):
                say(tline(f"    {tu.NAMES[market]}", one_at_a_time(t), extra=False))

    say()
    say("BY YEAR, average R per trade after costs (intraday / overnight)")
    years = sorted({y for t in results.values() if len(t) for y in t["time"].dt.year.unique()})
    say(f"  {'':<18}" + "".join(f"{y:>12}" for y in years))
    for market in data:
        cells = []
        for y in years:
            parts = []
            for intraday in (True, False):
                t = results.get((intraday, market))
                g = t[t["time"].dt.year == y] if t is not None and len(t) else None
                parts.append(f"{g['r_net'].mean():+.2f}" if g is not None and len(g) >= 5 else "  .  ")
            cells.append(f"{parts[0]}/{parts[1]}".rjust(12))
        say(f"  {tu.NAMES[market]:<18}" + "".join(cells))

    if all_t:
        allt = pd.concat(all_t)
        allt.round({k: 4 for k in allt.select_dtypes("number").columns}).to_csv(
            OUT_DIR / "sweep_trend_trades.csv", index=False)
    (OUT_DIR / "sweep_trend_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/test6_turtle/sweep_trend_report.txt, results/test6_turtle/sweep_trend_trades.csv")
    return results


def load(market, s, refresh=False):
    if market == "gold":
        m1 = bt.fetch_ltf("1m", {**bt.SETTINGS, **s}, refresh)
    else:
        m1 = tu.sc.fetch_market(market, "1m", s, refresh)
    import mt5_test as mt
    mt.connect()
    try:
        info = tu.sc.find_symbol(market)[1]
    finally:
        mt.mt5.shutdown()
    return tu.prepare_m1(m1, s), tu.COMMISSION_PER_LOT[market] / info.trade_contract_size, info


if __name__ == "__main__":
    refresh = "refresh" in [a.lower() for a in sys.argv[1:]]
    data = {}
    for market in SETTINGS["markets"]:
        try:
            data[market] = load(market, SETTINGS, refresh)
        except SystemExit as e:
            print(f"  {market}: {e}")
    run(data, SETTINGS)
