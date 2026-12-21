"""The Turtle Traders' rules on IC Markets gold (XAUUSD), from 1-minute to 4-hour candles.

Richard Dennis taught these trend-following rules to his "Turtles" in 1983; they were later
published by Curtis Faith ("The Original Turtle Trading Rules"). The Turtles used daily
candles on futures. Here every "day" in the rules becomes one candle of the timeframe tested.
The rules were fixed before any test and are the same on every timeframe.

    N          Volatility: a 20-candle average true range, smoothed the Turtle way,
               N = (19 x previous N + today's true range) / 20.
    System 1   Buy when price breaks above the 20-candle high, sell short below the
               20-candle low. Exit on a break of the 10-candle low (high for shorts).
               Filter: skip the breakout if the previous System 1 breakout would have made
               money. A skipped breakout is still followed on paper, and a 55-candle
               breakout is always taken (the failsafe).
    System 2   Breaks of the 55-candle high or low, exit on a 20-candle break. No filter.
    Stop       2N from the entry.
    Adding     One more unit each time price moves another 0.5N in favour, up to 4 units.
               After each add, the stop for all units moves to 2N from the latest entry.
    Size       Each unit risks 1% of the account per N, so a 2N stop costs 2% a unit
               (the Turtle sizing). Results are also given in R, where 1R is one unit's 2N.
    Fills      Channels and N come from the timeframe's own candles, but the orders are
               executed along the 1-minute candles inside each one, in time order, so a
               dip before a breakout is not mistaken for a stop after it. Orders fill at
               their level, or at the open if price gaps through. Inside one 1-minute
               candle the order of its high and low is unknown, so a fair coin decides
               (seeded: every run gives the same answer), and if a 1-minute candle that
               filled an order also reaches the stop, the stop counts (worst case). All
               timeframes are tested on the same period: the 1-minute history (mid-2018 on).
    Costs      Recorded spread + $7/lot commission ($0.07/oz) per unit, and overnight swap.

It only READS price data from MT5. It never places a trade.

Run (MT5 open on your demo account):
    py strategies/turtle.py            gold, all timeframes 1m to 4h, positions may be held overnight
    py strategies/turtle.py markets    1-hour candles, INTRADAY (flat by 23:55 server time, so no swap),
                            on gold, silver, Brent crude and Bitcoin
    py strategies/turtle.py trailing   1-hour candles, Turtle entries and adds, exit on the 2N stop or a
                            3 or 4 ATR trailing stop; intraday and overnight; all four markets
    add 'refresh' to re-download the data first
"""

import sys

import numpy as np
import pandas as pd

import backtest as bt
import ote_scalper as sc
import quant_lab as ql

OUT_DIR = bt.HERE / "results" / "test6_turtle"   # this test's reports and trade lists

NAMES = {"gold": "Gold (XAUUSD)", "silver": "Silver (XAGUSD)", "brent": "Brent crude", "btc": "Bitcoin (BTCUSD)",
         "us100": "Nasdaq 100 (USTEC)"}
# MT5 symbol names to try (IC Markets first); add yours at the front if it differs
sc.CANDIDATES.update({
    "silver": ["XAGUSD", "XAGUSD.a", "SILVER", "XAGUSD+"],
    "brent": ["XBRUSD", "UKOIL", "BRENT", "UKOUSD", "XBRUSD.a", "BRENT.a"],
    "btc": ["BTCUSD", "BTCUSD.a", "BTCUSDT", "BITCOIN"],
})
COMMISSION_PER_LOT = {"gold": 7.0, "silver": 7.0, "brent": 0.0, "btc": 0.0, "us100": 0.0}   # IC Markets Raw, MT5: metals only

SETTINGS = {
    "atr": 20,
    "s1_entry": 20, "s1_exit": 10, "s1_failsafe": 55, "s1_filter": True,
    "s2_entry": 55, "s2_exit": 20,
    "stop_n": 2.0,
    "add_every_n": 0.5,
    "trail_atr": None,              # None: Turtle channel exits; a number: exit on an N-ATR trailing stop instead
    "max_units": 4,
    "risk_per_unit": 0.01,          # of the account, per N
    "commission_per_oz": 0.07,      # IC Markets Raw via MT5: $7 per 100 oz lot, round trip
    "intraday": False,              # True: flat before the nightly swap, no overnight positions
    "flat_at": "23:55",             # server time: close everything (swap is charged at 00:00)
    "no_entry_from": "23:00",       # server time: no new positions or units in the last hour
    "intrabar": "coin",             # order inside a 1-minute candle: "coin" (random, seeded) or "close"
    "zero_spread_fill": 0.05,
    "ltf_bars": 3000000,
    "h1_bars": 100000,
    "daily_bars": 20000,
    "markets": ["gold", "silver", "brent", "btc"],
    "timeframes": ["1m", "3m", "5m", "15m", "30m", "1h", "4h"],
}


# ======================================================================
# Data
# ======================================================================
TF_RULES = {"1m": None, "3m": "3min", "5m": "5min", "15m": "15min", "30m": "30min", "1h": "1h", "4h": "4h"}


def resample(df, rule):
    """Longer candles from 1-minute ones (server time, starting at midnight)."""
    agg = df.resample(rule, origin="start_day", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "spread_usd": "mean"})
    return agg.dropna(subset=["open"])


def load_m1(s, refresh=False):
    m1 = bt.fetch_ltf("1m", {**bt.SETTINGS, **s}, refresh)
    return prepare_m1(m1, s)


def prepare_m1(m1, s):
    m1 = m1[["open", "high", "low", "close", "spread_usd"]].copy()
    m1["spread_usd"] = m1["spread_usd"].mask(m1["spread_usd"] <= 0, s["zero_spread_fill"])
    return m1


# ======================================================================
# Indicators
# ======================================================================
def turtle_n(df, n):
    """The Turtles' N: Wilder-smoothed true range. Value at candle j uses candles up to j."""
    prev = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def channels(df, n):
    """Highest high and lowest low of the n candles BEFORE each candle."""
    return df["high"].rolling(n).max().shift(1), df["low"].rolling(n).min().shift(1)


# ======================================================================
# Simulation
# ======================================================================
def simulate(m1, tf, s, system, swap_info=None, comm=None, trade_from=None):
    """One Turtle system on one timeframe. Signals (channels, N) come from the timeframe's
    candles; orders are executed along the 1-minute candles inside each one, in time order.
    Inside a 1-minute candle the order of the high and low is unknown: by default a fair coin
    (seeded, so every run is the same) decides whether price went open -> low -> high -> close
    or open -> high -> low -> close. Returns one row per position."""
    df = m1 if TF_RULES[tf] is None else resample(m1, TF_RULES[tf])
    if system == 1:
        e_n, x_n, use_filter, fs_n = s["s1_entry"], s["s1_exit"], s["s1_filter"], s["s1_failsafe"]
    else:
        e_n, x_n, use_filter, fs_n = s["s2_entry"], s["s2_exit"], False, None
    H, L = df["high"].to_numpy().tolist(), df["low"].to_numpy().tolist()
    nv = turtle_n(df, s["atr"]).shift(1).to_numpy().tolist()          # N known at the open
    eh, el = (x.to_numpy().tolist() for x in channels(df, e_n))
    xh, xl = (x.to_numpy().tolist() for x in channels(df, x_n))
    fh, fl = (x.to_numpy().tolist() for x in channels(df, fs_n)) if fs_n else (eh, el)
    first = m1.index.searchsorted(df.index)
    last = np.r_[first[1:], len(m1)].tolist()
    first = first.tolist()
    mo, mh, ml, mc, msp = (m1[k].to_numpy().tolist() for k in ("open", "high", "low", "close", "spread_usd"))
    if s["intrabar"] == "close":         # low first if the candle closed up
        low_first = (m1["close"] >= m1["open"]).to_numpy().tolist()
    else:                                 # a fair coin per candle, the same on every run
        low_first = (np.random.default_rng(0).random(len(m1)) < 0.5).tolist()
    midx = m1.index
    stop_n, step_n, max_u = s["stop_n"], s["add_every_n"], s["max_units"]
    comm = s["commission_per_oz"] if comm is None else comm
    intraday = s["intraday"]
    if intraday:
        mins = (midx.hour * 60 + midx.minute).to_numpy()
        hh, mm = map(int, s["flat_at"].split(":"))
        flat_min = hh * 60 + mm
        hh, mm = map(int, s["no_entry_from"].split(":"))
        noentry_min = hh * 60 + mm
        days = midx.normalize()
        day_last = np.r_[days[1:] != days[:-1], True].tolist()     # last 1-minute candle of a server day
        late = (mins >= flat_min).tolist()
        no_entry = (mins >= noentry_min).tolist()
        swap_info = None                                           # never held at the rollover
    else:
        day_last = late = no_entry = None
    inf = float("inf")
    start = max(e_n, x_n, fs_n or 0, s["atr"]) + 1

    st = dict(d=0, units=[], N0=0.0, stop=0.0, nxt=0.0,          # real position
              vd=0, v_entry=0.0, v_stop=0.0, last_win=False,     # paper position (System 1 filter)
              best=0.0, trail=None, v_best=0.0, v_trail=None, v_N=0.0,  # trailing-stop mode
              exit_now=False, v_exit_now=False,
              skipped=0)
    trades = []

    def close_out(k, px, why):
        d, units = st["d"], st["units"]
        trades.append(dict(time=units[0][1], exit_time=midx[k], direction=d, units=len(units),
                           entry=units[0][0], exit=px, n=st["N0"],
                           gross=sum(d * (px - u[0]) for u in units),
                           cost=sum(u[2] + comm for u in units),
                           fills=[(u[1], u[0]) for u in units], exit_reason=why))
        st["d"], st["units"] = 0, []
        st["exit_now"] = False

    trail_x = s.get("trail_atr")

    def rlvl(j):
        """Exit level of the real position: its 2N stop, or the exit channel / trailing stop
        if that is closer."""
        d = st["d"]
        if trail_x:
            tr = st["trail"]
            if tr is None:
                return st["stop"]
            return max(st["stop"], tr) if d == 1 else min(st["stop"], tr)
        return max(st["stop"], xl[j]) if d == 1 else min(st["stop"], xh[j])

    def vlvl(j):
        vd = st["vd"]
        if trail_x:
            tr = st["v_trail"]
            if tr is None:
                return st["v_stop"]
            return max(st["v_stop"], tr) if vd == 1 else min(st["v_stop"], tr)
        return max(st["v_stop"], xl[j]) if vd == 1 else min(st["v_stop"], xh[j])

    def step(a, b, gap, j, k, N, flags):
        """Price moves from a to b (a jump if gap, else continuously). Handle every order
        that this move reaches, in the order price reaches them."""
        if a == b:
            return
        sg = 1 if b > a else -1                     # direction of this move
        def crosses(level):                       # stops, exits, adds: touching counts
            return level == level and sg * a < sg * level <= sg * b
        def breaks(level):                        # breakout entries: price must go past it
            return level == level and sg * a <= sg * level < sg * b
        def fill(level):
            return b if gap else level
        # 1. paper position (System 1 filter)
        new_bo, win_before, bo_px = 0, st["last_win"], 0.0
        if use_filter:
            if st["vd"] == -sg:                      # move against the paper trade: exit?
                lvl = vlvl(j)
                if crosses(lvl):
                    px = fill(lvl)
                    st["last_win"] = st["vd"] * (px - st["v_entry"]) > 0
                    st["vd"] = 0
                    flags["paper_closed"] = True
            elif st["vd"] == 0 and not flags["paper_closed"] and not flags["no_entry"]:
                lvl = eh[j] if sg == 1 else el[j]
                if breaks(lvl):
                    bo_px = fill(lvl)
                    st["vd"], st["v_entry"] = sg, bo_px
                    st["v_stop"] = bo_px - sg * stop_n * N
                    st["v_best"], st["v_trail"], st["v_N"] = bo_px, None, N
                    st["v_exit_now"] = False
                    new_bo = sg
                    flags["paper_filled"] = True
        # 2. real position: exit if the move goes against it
        cur = a
        if st["d"] == -sg:
            lvl = rlvl(j)
            if crosses(lvl):
                px = fill(lvl)
                why = "stop" if lvl == st["stop"] else ("trailing stop" if trail_x else "exit channel")
                close_out(k, px, why)
                flags["real_closed"] = True
                return
        # 3. new entry in the direction of the move
        if st["d"] == 0 and not flags["real_closed"] and not flags["no_entry"]:
            px = None
            if use_filter:
                if new_bo and not win_before:
                    px = bo_px
                else:
                    if new_bo:
                        st["skipped"] += 1
                    lvl = fh[j] if sg == 1 else fl[j]
                    if breaks(lvl):
                        px = fill(lvl)
            else:
                lvl = eh[j] if sg == 1 else el[j]
                if breaks(lvl):
                    px = fill(lvl)
            if px is not None:
                flags["filled"] = True
                st["d"], st["N0"] = sg, N
                st["units"] = [[px, midx[k], msp[k]]]
                st["stop"] = px - sg * stop_n * N
                st["best"], st["trail"] = px, None
                st["exit_now"] = False
                st["nxt"] = px + sg * step_n * N
                cur = px
        # 4. adds in the direction of the move
        if st["d"] == sg and not flags["no_entry"]:
            while len(st["units"]) < max_u and sg * cur < sg * st["nxt"] <= sg * b:
                px = fill(st["nxt"])
                flags["filled"] = True
                st["units"].append([px, midx[k], msp[k]])
                st["stop"] = px - sg * stop_n * st["N0"]
                st["nxt"] = px + sg * step_n * st["N0"]
                cur = px
        # 5. best price since entry (for the trailing stop)
        if st["d"] != 0 and st["d"] * b > st["d"] * st["best"]:
            st["best"] = b
        if st["vd"] != 0 and st["vd"] * b > st["vd"] * st["v_best"]:
            st["v_best"] = b

    def end_candle(price):
        """At each candle close, move the trailing stops to N-ATR behind the best price. If the
        close is already past the new level, the stop is hit at the next price (next open)."""
        if st["d"] != 0:
            st["trail"] = st["best"] - st["d"] * trail_x * st["N0"]
            lvl = rlvl(0)
            if st["d"] * price <= st["d"] * lvl:
                st["exit_now"] = True
        if st["vd"] != 0:
            st["v_trail"] = st["v_best"] - st["vd"] * trail_x * st["v_N"]
            lvl = vlvl(0)
            if st["vd"] * price <= st["vd"] * lvl:
                st["v_exit_now"] = True

    if trade_from is not None:            # earlier candles only warm up N and the channels
        start = max(start, int(df.index.searchsorted(pd.Timestamp(trade_from))))
    prev = mc[first[start] - 1] if start < len(first) and first[start] > 0 else mo[0]
    for j in range(start, len(df)):
        N = nv[j]
        if N != N or N <= 0 or first[j] >= last[j]:
            if first[j] < last[j]:
                prev = mc[last[j] - 1]
            continue
        # quick skip: can anything happen in this candle?
        up, dn = inf, -inf
        d, vd = st["d"], st["vd"]
        if d == 1:
            dn = rlvl(j)
            if len(st["units"]) < max_u:
                up = st["nxt"]
        elif d == -1:
            up = rlvl(j)
            if len(st["units"]) < max_u:
                dn = st["nxt"]
        else:
            up, dn = min(eh[j], fh[j]), max(el[j], fl[j])
        if use_filter:
            if vd == 1:
                dn = max(dn, vlvl(j))
            elif vd == -1:
                up = min(up, vlvl(j))
            else:
                up, dn = min(up, eh[j]), max(dn, el[j])
        if H[j] < up and L[j] > dn and not st["exit_now"] and not st["v_exit_now"] and not (intraday and (st["d"] != 0 or st["vd"] != 0)
                                              and any(late[first[j]:last[j]]) | any(day_last[first[j]:last[j]])):
            prev = mc[last[j] - 1]
            if trail_x:
                if st["d"] != 0:
                    st["best"] = max(st["best"], H[j]) if st["d"] == 1 else min(st["best"], L[j])
                if st["vd"] != 0:
                    st["v_best"] = max(st["v_best"], H[j]) if st["vd"] == 1 else min(st["v_best"], L[j])
                end_candle(prev)
            continue
        flags = {"paper_closed": False, "real_closed": False, "filled": False, "paper_filled": False,
                 "no_entry": False}
        for k in range(first[j], last[j]):
            o_, h_, l_, c_ = mo[k], mh[k], ml[k], mc[k]
            if intraday:
                flags["no_entry"] = no_entry[k]
                if late[k]:                       # past the cut-off: close at this minute's open
                    if st["d"] != 0:
                        close_out(k, o_, "end of day")
                        flags["real_closed"] = True
                    if st["vd"] != 0:
                        st["last_win"] = st["vd"] * (o_ - st["v_entry"]) > 0
                        st["vd"] = 0
                        flags["paper_closed"] = True
                    prev = c_
                    continue
            if st["exit_now"]:                    # trailing stop already passed at the last close
                st["exit_now"] = False
                if st["d"] != 0:
                    close_out(k, o_, "trailing stop")
                    flags["real_closed"] = True
            if st["v_exit_now"]:
                st["v_exit_now"] = False
                if st["vd"] != 0:
                    st["last_win"] = st["vd"] * (o_ - st["v_entry"]) > 0
                    st["vd"] = 0
                    flags["paper_closed"] = True
            step(prev, o_, True, j, k, N, flags)
            if low_first[k]:
                step(o_, l_, False, j, k, N, flags); step(l_, h_, False, j, k, N, flags); step(h_, c_, False, j, k, N, flags)
            else:
                step(o_, h_, False, j, k, N, flags); step(h_, l_, False, j, k, N, flags); step(l_, c_, False, j, k, N, flags)
            # worst case inside the minute: if this 1-minute candle filled an order and its
            # range also reaches the exit level, assume the exit came after the fill
            if flags["paper_filled"] and st["vd"] != 0:
                lvl = vlvl(j)
                if (st["vd"] == 1 and l_ <= lvl) or (st["vd"] == -1 and h_ >= lvl):
                    st["last_win"] = st["vd"] * (lvl - st["v_entry"]) > 0
                    st["vd"] = 0
                    flags["paper_closed"] = True
            if flags["filled"] and st["d"] != 0:
                lvl = rlvl(j)
                if (st["d"] == 1 and l_ <= lvl) or (st["d"] == -1 and h_ >= lvl):
                    close_out(k, lvl, "stop (same minute)")
                    flags["real_closed"] = True
            flags["filled"] = flags["paper_filled"] = False
            if intraday and day_last[k]:            # market closes before the cut-off today
                if st["d"] != 0:
                    close_out(k, c_, "end of day")
                    flags["real_closed"] = True
                if st["vd"] != 0:
                    st["last_win"] = st["vd"] * (c_ - st["v_entry"]) > 0
                    st["vd"] = 0
                    flags["paper_closed"] = True
            prev = c_
        if trail_x:
            end_candle(prev)

    if st["d"] != 0:                 # still open when the data ends: mark at the last close
        close_out(len(mc) - 1, mc[-1], "end of data")
    info = dict(skipped=st["skipped"], candles=len(df), start=df.index[start] if len(df) > start else None)
    t = pd.DataFrame(trades)
    if t.empty:
        return t, info
    t["swap"] = 0.0
    if swap_info is not None:
        u = t[["direction", "exit_time", "fills"]].explode("fills")
        times = pd.DatetimeIndex([f[0] for f in u["fills"]])
        px = np.array([f[1] for f in u["fills"]])
        sw = ql.swap_cost(times, pd.DatetimeIndex(u["exit_time"]), u["direction"].to_numpy(), px, swap_info)
        t["swap"] = pd.Series(sw, index=u.index).groupby(level=0).sum()
    t["net"] = t["gross"] - t["cost"] + t["swap"]
    risk = s["stop_n"] * t["n"]
    t["r_net"] = t["net"] / risk
    t["r_gross"] = t["gross"] / risk
    t["pct"] = t["net"] / t["n"] * s["risk_per_unit"] * 100      # % of account, Turtle sizing
    t["cost_r"] = t["cost"] / t["units"] / risk                   # cost of one unit, in R
    return t, info


# ======================================================================
# Report
# ======================================================================
def stats(t, col="r_net"):
    if t is None or len(t) < 2:
        return None
    x = t[col].to_numpy()
    cum = t["pct"].cumsum()
    return dict(n=len(t), win=(t["net" if col == "r_net" else "gross"] > 0).mean(), avg=x.mean(),
                t=x.mean() / x.std(ddof=1) * np.sqrt(len(x)), pct=t["pct"].sum(),
                dd=(cum.cummax() - cum).max(), units=t["units"].mean(),
                big=t.loc[t["net"] > 0, "r_net"].mean() if (t["net"] > 0).any() else np.nan,
                small=t.loc[t["net"] <= 0, "r_net"].mean() if (t["net"] <= 0).any() else np.nan,
                cost=t["cost_r"].median(), same=(t["exit_reason"] == "stop (same minute)").mean())


def line(name, st):
    if st is None:
        return f"  {name:<22} too few trades"
    return (f"  {name:<22}{st['n']:>7}{st['win']:>6.0%}{st['avg']:>+8.3f}{st['t']:>+7.1f}{st['pct']:>+9.0f}%"
            f"{st['dd']:>8.0f}%{st['big']:>+7.2f}{st['small']:>+7.2f}{st['units']:>6.1f}{st['cost']:>7.2f}{st['same']:>6.0%}")


HEAD = (f"  {'':<22}{'trades':>7}{'win':>6}{'avg R':>8}{'t':>7}{'total':>10}{'max DD':>9}"
        f"{'win R':>7}{'loss R':>7}{'units':>6}{'cost R':>7}{'same':>6}")


def run(m1, s, swap_info=None):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    def say(x=""):
        print(x)
        out.append(x)

    say("\nTURTLE TRADING RULES on IC Markets gold (XAUUSD)")
    say(f"System 1: {s['s1_entry']}-candle breakout, {s['s1_exit']}-candle exit, skip after a winning breakout, "
        f"{s['s1_failsafe']}-candle failsafe. System 2: {s['s2_entry']}-candle breakout, {s['s2_exit']}-candle exit.")
    say(f"Stop {s['stop_n']:g}N, add a unit every {s['add_every_n']:g}N up to {s['max_units']}, "
        f"{s['risk_per_unit']:.0%} of the account per N per unit. Costs: spread + $0.07/oz + swap.")
    say("R = profit of the whole position / one unit's 2N risk. 'total' and 'max DD' are % of the account with")
    say("Turtle sizing, added up (not compounded). 'win R' / 'loss R' = average winner / loser. 'cost R' = typical")
    say("spread + commission of one unit, in R. 'same' = share of positions stopped in the 1-minute candle that")
    say("filled an order (worst case); the higher this is, the less the result can be trusted.")
    say(f"Every timeframe is executed on the same 1-minute data, {m1.index[0]:%d %b %Y} to {m1.index[-1]:%d %b %Y}.")

    results, all_trades = {}, []
    for system in (1, 2):
        say()
        say(f"SYSTEM {system}")
        say(HEAD)
        for tf in s["timeframes"]:
            t, info = simulate(m1, tf, s, system, swap_info)
            st = stats(t)
            results[(system, tf)] = (t, st)
            say(line(f"{tf} ({info['candles']:,} candles)", st))
            if len(t):
                all_trades.append(t.assign(system=system, timeframe=tf).drop(columns="fills"))

    say()
    say("BEFORE COSTS (average R per position)")
    say("    " + "".join(f"{tf:>8}" for tf in s["timeframes"]))
    for system in (1, 2):
        cells = []
        for tf in s["timeframes"]:
            r = results.get((system, tf))
            st = stats(r[0], "r_gross") if r else None
            cells.append(f"{st['avg']:>+8.3f}" if st else f"{'':>8}")
        say(f"  S{system}" + "".join(cells))

    say()
    say("BY YEAR, % of the account (Turtle sizing, after costs)")
    years = sorted({y for (sy, tf), (t, st) in results.items() if len(t) for y in t["time"].dt.year.unique()})
    for system in (1, 2):
        say(f"  System {system}   " + "".join(f"{y:>6}" for y in years))
        for tf in s["timeframes"]:
            r = results.get((system, tf))
            if not r or not len(r[0]):
                continue
            by = r[0].groupby(r[0]["time"].dt.year)["pct"].sum()
            say(f"    {tf:<11}" + "".join(f"{by[y]:>+6.0f}" if y in by.index else f"{'':>6}" for y in years))

    say()
    say("LONGS AND SHORTS (average R per position, after costs)")
    for system in (1, 2):
        cells = []
        for tf in s["timeframes"]:
            r = results.get((system, tf))
            if not r or not len(r[0]):
                continue
            t = r[0]
            cells.append(f"{tf} {t.loc[t.direction == 1, 'r_net'].mean():+.2f}/{t.loc[t.direction == -1, 'r_net'].mean():+.2f}")
        say(f"  System {system} (long/short): " + ", ".join(cells))

    if all_trades:
        allt = pd.concat(all_trades)
        allt.round({k: 4 for k in allt.select_dtypes("number").columns}).to_csv(OUT_DIR / "turtle_trades.csv", index=False)
    (OUT_DIR / "turtle_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/test6_turtle/turtle_report.txt, results/test6_turtle/turtle_trades.csv")
    return results


# ======================================================================
# Several markets, one timeframe, intraday (no overnight positions)
# ======================================================================
def load_market(market, s, refresh=False):
    """1-minute candles and the commission per unit of the instrument."""
    if market == "gold":
        m1 = bt.fetch_ltf("1m", {**bt.SETTINGS, **s}, refresh)
    else:
        m1 = sc.fetch_market(market, "1m", s, refresh)
    import mt5_test as mt
    mt.connect()
    try:
        info = sc.find_symbol(market)[1]
    finally:
        mt.mt5.shutdown()
    return prepare_m1(m1, s), COMMISSION_PER_LOT[market] / info.trade_contract_size, info


def run_markets(data, s, tf="1h"):
    """data: {market: (1-minute candles, commission per unit)}"""
    s = dict(s, intraday=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    def say(x=""):
        print(x)
        out.append(x)

    say(f"\nTURTLE RULES, {tf} candles, INTRADAY: every position closed by {s['flat_at']} server time "
        f"(before the 00:00 swap), no new positions or units from {s['no_entry_from']}.")
    say(f"System 1: {s['s1_entry']}/{s['s1_exit']} with the last-breakout filter and {s['s1_failsafe']} failsafe. "
        f"System 2: {s['s2_entry']}/{s['s2_exit']}. Longs and shorts, same rules.")
    say(f"Stop {s['stop_n']:g}N, add every {s['add_every_n']:g}N up to {s['max_units']} units. "
        "Costs: recorded spread + commission (metals only, $7/lot). No swap.")
    say("R = profit of the whole position / one unit's 2N risk. 'eod' = share closed at the end of the day.")
    rows, all_t = {}, []
    for system in (1, 2):
        say()
        say(f"SYSTEM {system}")
        say(f"  {'':<34}{'trades':>7}{'win':>6}{'avg R':>8}{'t':>7}{'before':>8}{'longs':>7}{'shorts':>7}"
            f"{'win R':>7}{'loss R':>7}{'eod':>6}{'cost R':>7}")
        for market, (m1, comm, *_) in data.items():
            if m1 is None or len(m1) < 10000:
                say(f"  {NAMES[market]:<34}no data")
                continue
            t, info = simulate(m1, tf, s, system, None, comm)
            rows[(system, market)] = t
            label = f"{NAMES[market]} {m1.index[0]:%b %Y}-{m1.index[-1]:%b %y}"
            if len(t) < 2:
                say(f"  {label:<34}too few trades")
                continue
            x = t["r_net"]
            say(f"  {label:<34}{len(t):>7}{(t['net'] > 0).mean():>6.0%}{x.mean():>+8.3f}"
                f"{x.mean() / x.std() * np.sqrt(len(x)):>+7.1f}{t['r_gross'].mean():>+8.3f}"
                f"{t.loc[t.direction == 1, 'r_net'].mean():>+7.2f}{t.loc[t.direction == -1, 'r_net'].mean():>+7.2f}"
                f"{t.loc[t.net > 0, 'r_net'].mean():>+7.2f}{t.loc[t.net <= 0, 'r_net'].mean():>+7.2f}"
                f"{(t['exit_reason'] == 'end of day').mean():>6.0%}{t['cost_r'].median():>7.2f}")
            all_t.append(t.assign(system=system, market=market).drop(columns="fills"))

    say()
    say("BY YEAR, average R per position after costs (S1 / S2)")
    years = sorted({y for t in rows.values() if len(t) for y in t["time"].dt.year.unique()})
    say(f"  {'':<18}" + "".join(f"{y:>12}" for y in years))
    for market in data:
        cells = []
        for y in years:
            parts = []
            for system in (1, 2):
                t = rows.get((system, market))
                g = t[t["time"].dt.year == y] if t is not None and len(t) else None
                parts.append(f"{g['r_net'].mean():+.2f}" if g is not None and len(g) >= 5 else "  .  ")
            cells.append(f"{parts[0]}/{parts[1]}".rjust(12))
        say(f"  {NAMES[market]:<18}" + "".join(cells))

    say()
    say("ALL MARKETS TOGETHER (every position, equal weight in R)")
    for system in (1, 2):
        ts = [rows[(system, m)] for m in data if (system, m) in rows and len(rows[(system, m)])]
        if ts:
            x = pd.concat(ts)["r_net"]
            say(f"  System {system}: {len(x):,} positions, average {x.mean():+.3f}R, t {x.mean() / x.std() * np.sqrt(len(x)):+.1f}")

    if all_t:
        allt = pd.concat(all_t)
        allt.round({k: 4 for k in allt.select_dtypes("number").columns}).to_csv(
            OUT_DIR / "turtle_markets_trades.csv", index=False)
    (OUT_DIR / "turtle_markets_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/test6_turtle/turtle_markets_report.txt, results/test6_turtle/turtle_markets_trades.csv")
    return rows


def run_trailing(data, s, trails=(3.0, 4.0), tf="1h"):
    """Turtle entries and adds, but exit on a fixed 2N stop or an N-ATR trailing stop (no channel
    exit, no take profit). Intraday and overnight. data: {market: (1-minute candles, commission, info)}"""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    def say(x=""):
        print(x)
        out.append(x)

    say(f"\nTURTLE ENTRIES WITH AN ATR TRAILING STOP, {tf} candles, executed on 1-minute data")
    say(f"Entries: System 1 ({s['s1_entry']}-candle breakout, last-breakout filter, {s['s1_failsafe']} failsafe) and "
        f"System 2 ({s['s2_entry']}-candle breakout). Add a unit every {s['add_every_n']:g} ATR up to {s['max_units']}.")
    say(f"Exit: the {s['stop_n']:g} ATR stop (moved to {s['stop_n']:g} ATR from the latest unit after each add) or a trailing stop")
    say("X ATR behind the best hourly high/low since entry, whichever is closer. No take profit, no channel exit.")
    say("R = profit of the whole position / one unit's 2 ATR. 'stop/trail/eod' = how positions ended.")
    head = (f"  {'':<26}{'trades':>7}{'win':>6}{'avg R':>8}{'t':>7}{'before':>8}{'longs':>7}{'shorts':>7}"
            f"{'win R':>7}{'units':>6}{'hours':>7}{'stop/trail/eod':>16}{'cost R':>7}{'swap R':>7}")
    rows, all_t = {}, []
    for X in trails:
        for intraday in (True, False):
            ss = dict(s, trail_atr=X, intraday=intraday)
            say()
            say(f"TRAILING STOP {X:g} ATR, " + ("INTRADAY (flat by 23:55, no swap)" if intraday else "OVERNIGHT (swap charged)"))
            say(head)
            for system in (1, 2):
                pooled = []
                for market, (m1, comm, info) in data.items():
                    if m1 is None or len(m1) < 10000:
                        continue
                    t, _ = simulate(m1, tf, ss, system, None if intraday else info, comm)
                    if len(t) < 2:
                        continue
                    rows[(X, intraday, system, market)] = t
                    pooled.append(t)
                    x = t["r_net"]
                    hrs = (t["exit_time"] - t["time"]).dt.total_seconds() / 3600
                    ex = t["exit_reason"]
                    mix = (f"{(ex.isin(['stop', 'stop (same minute)'])).mean():.0%}/{(ex == 'trailing stop').mean():.0%}"
                           f"/{(ex == 'end of day').mean():.0%}")
                    say(f"  S{system} {NAMES[market]:<23}{len(t):>7}{(t['net'] > 0).mean():>6.0%}{x.mean():>+8.3f}"
                        f"{x.mean() / x.std() * np.sqrt(len(x)):>+7.1f}{t['r_gross'].mean():>+8.3f}"
                        f"{t.loc[t.direction == 1, 'r_net'].mean():>+7.2f}{t.loc[t.direction == -1, 'r_net'].mean():>+7.2f}"
                        f"{t.loc[t.net > 0, 'r_net'].mean():>+7.2f}{t['units'].mean():>6.1f}{hrs.median():>7.1f}{mix:>16}"
                        f"{t['cost_r'].median():>7.2f}{(t['swap'] / (s['stop_n'] * t['n'])).mean():>+7.2f}")
                    all_t.append(t.assign(trail_atr=X, version="intraday" if intraday else "overnight", system=system,
                                          market=market).drop(columns="fills"))
                if pooled:
                    x = pd.concat(pooled)["r_net"]
                    say(f"  S{system} all markets{'':<14}{len(x):>7}{'':>6}{x.mean():>+8.3f}{x.mean() / x.std() * np.sqrt(len(x)):>+7.1f}")

    say()
    say("SUMMARY: average R per position after costs, all markets pooled (t in brackets)")
    for X in trails:
        for intraday in (True, False):
            cells = []
            for system in (1, 2):
                ts = [rows[k] for k in rows if k[:3] == (X, intraday, system)]
                if ts:
                    x = pd.concat(ts)["r_net"]
                    cells.append(f"S{system} {x.mean():+.3f} ({x.mean() / x.std() * np.sqrt(len(x)):+.1f})")
            say(f"  {X:g} ATR {'intraday ' if intraday else 'overnight'}  " + "   ".join(cells))

    if all_t:
        allt = pd.concat(all_t)
        allt.round({k: 4 for k in allt.select_dtypes("number").columns}).to_csv(
            OUT_DIR / "turtle_trailing_trades.csv", index=False)
    (OUT_DIR / "turtle_trailing_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/test6_turtle/turtle_trailing_report.txt, results/test6_turtle/turtle_trailing_trades.csv")
    return rows


if __name__ == "__main__":
    args = [a.lower() for a in sys.argv[1:]]
    refresh = "refresh" in args
    if "trailing" in args:
        data = {}
        for market in SETTINGS["markets"]:
            try:
                data[market] = load_market(market, SETTINGS, refresh)
            except SystemExit as e:
                print(f"  {market}: {e}")
        run_trailing(data, SETTINGS)
    elif "markets" in args:
        data = {}
        for market in SETTINGS["markets"]:
            try:
                data[market] = load_market(market, SETTINGS, refresh)
            except SystemExit as e:
                print(f"  {market}: {e}")
        run_markets(data, SETTINGS, "1h")
    else:
        m1 = load_m1(SETTINGS, refresh)
        import mt5_test as mt
        mt.connect()
        try:
            symbol, info = mt.find_gold()
        finally:
            mt.mt5.shutdown()
        run(m1, SETTINGS, info)
