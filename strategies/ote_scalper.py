"""ICT OTE strategy backtest on IC Markets gold (XAUUSD) or US100 (Nasdaq 100 CFD, USTEC):
1-minute or 3-minute candles (scalper, 2025-2026) or daily candles (swing, all the history
MT5 has).

Rules (all fixed before testing; change them in SETTINGS):
    Leg      A swing low followed by a swing high that takes out the previous swing high
             (buy-side liquidity swept) = bullish leg. Mirror image: a swing high followed
             by a swing low below the previous swing low = bearish leg. Swings are 5-candle
             fractals (2 candles each side); legs smaller than 2 x ATR are ignored.
    Entry    Limit order where the OTE zone starts, the 62% retracement of the leg: buys in
             the leg's discount, sells in its premium. No MSS, no FVG, no daily bias.
    Stop     At the 79% retracement, the far edge of the OTE zone.
    Target   3R. It needs to win more than 25% of trades to break even before costs.
    Cancel   If price makes a new high (low for shorts) beyond the leg before reaching the
             OTE, or a newer leg forms first.
    Hours    All day. One position at a time.

Every trade pays the IC Markets spread recorded on its candle plus commission. When a
candle touches both the stop and the target, the stop counts; when a candle both reaches
the OTE and makes a new high, the trade is skipped. Swings are only used once confirmed.

It only READS price data from MT5. It never places a trade.

Run (MT5 open on your demo account; uses the minute data backtest.py already saved):
    py strategies/ote_scalper.py          1-minute report, plus the 1m vs 3m comparison
    py strategies/ote_scalper.py 3m       3-minute report
    py strategies/ote_scalper.py 1d       swing version: daily legs, fills checked on hourly candles,
                               overnight swap charged at IC Markets' current rates
    py strategies/ote_scalper.py us100    the same rules on US100 (add 1d for the swing version)
    py strategies/ote_scalper.py refresh  re-download the minute data
"""

import sys

import numpy as np
import pandas as pd

import backtest as bt

OUT_DIR = bt.HERE / "results" / "test4_ict_scalper"   # this test's reports and trade lists

SETTINGS = {
    "market": "gold",                  # "gold" (XAUUSD) or "us100" (IC Markets' USTEC)
    "index_commission": 0.0,           # $ per index point per side on US100 (IC Markets prices indices through the spread)
    "timeframe": "1m",                 # "1m" or "3m" (scalper), or "1d" (swing: daily legs, hourly fills)
    "compare_timeframes": ("1m", "3m"),  # section 4: same rules on each; () to skip
    "start": "2025-01-01",             # test period
    "end": None,                       # None = latest data
    "swing_strength": 2,               # candles each side of a swing (2 = 5-candle swing)
    "min_leg_atr": 2.0,                # ignore legs smaller than this many ATRs
    "atr_length": 14,
    "require_sweep": True,             # the leg must take out the previous swing high/low
    "ote_entry": 0.62,                 # limit entry: retracement of the leg (OTE zone is 0.62-0.79)
    "stop_level": 0.79,                # stop at this retracement (1.0 = start of the leg); None = swing + buffer
    "stop_buffer": 0.0,                # extra $ beyond the stop level
    "target_mode": "r",                # "r" = target_r x risk; "leg_end" = the leg's high (low for shorts)
    "target_r": 3.0,                   # take profit in R, when target_mode is "r"
    "kill_zone_uk": None,              # None = trade all day; e.g. ("07:00", "16:30")
    "direction": "both",               # "both", "long" or "short"
    "platform": "mt5",                 # commission: "mt5" ($7 a lot) or "tradingview" ($3 per $100k a side)
    "account": "raw",
    "slippage": 0.0,                   # extra $/oz per trade
    "zero_spread_fill": 0.05,          # $/oz charged where MT5 recorded a spread of 0
    "ltf_bars": 3000000,
    "driver_tags": True,               # tag trades with what the dollar was doing (Yahoo data)
    # --- daily (swing) version only
    "daily_start": None,               # None = all the history MT5 has
    "daily_bars": 20000,
    "h1_bars": 200000,                 # hourly candles used to check daily trades' fills
    "charge_swap": True,               # overnight financing at IC Markets' current swap rates
}


# ======================================================================
# Legs
# ======================================================================
def scalp_legs(bars, s):
    """Legs that swept the previous swing, as (first candle it can be traded, direction,
    origin, extreme, origin candle, extreme candle). A swing at candle i is confirmed when
    candle i+k closes, so its leg can only be traded from candle i+k+1."""
    k = s["swing_strength"]
    (hi_idx, hi_px), (lo_idx, lo_px) = bt.swing_arrays(bars, k)
    a = bt.atr(bars, s["atr_length"]).to_numpy()
    events = sorted([(i, 1, p) for i, p in zip(hi_idx, hi_px)] +
                    [(i, -1, p) for i, p in zip(lo_idx, lo_px)])
    last_hi = last_lo = None
    legs = []
    for i, kind, p in events:
        if kind == 1:
            if last_lo is not None and last_lo[0] < i and p > last_lo[1] and \
                    (not s["require_sweep"] or (last_hi is not None and p > last_hi[1])):
                if np.isfinite(a[i]) and p - last_lo[1] >= s["min_leg_atr"] * a[i]:
                    legs.append((i + k + 1, 1, last_lo[1], p, last_lo[0], i))
            last_hi = (i, p)
        else:
            if last_hi is not None and last_hi[0] < i and p < last_hi[1] and \
                    (not s["require_sweep"] or (last_lo is not None and p < last_lo[1])):
                if np.isfinite(a[i]) and last_hi[1] - p >= s["min_leg_atr"] * a[i]:
                    legs.append((i + k + 1, -1, last_hi[1], p, last_hi[0], i))
            last_lo = (i, p)
    legs.sort(key=lambda x: (x[0], x[5]))
    return legs


# ======================================================================
# Simulation
# ======================================================================
def simulate(bars, legs, s, commission_fn, first_time=None):
    times = bars.index
    o, h, l, c = (bars[x].to_numpy() for x in ("open", "high", "low", "close"))
    spread = bars["spread_usd"].to_numpy()
    kz = bt.in_kill_zone(bars, s)
    want = {"long": 1, "short": -1}.get(s["direction"], 0)
    first_j = 0 if first_time is None else int(np.searchsorted(times, pd.Timestamp(first_time)))
    li = 0
    while li < len(legs) and legs[li][0] < first_j:
        li += 1
    setup = trade = None
    trades = []
    for j in range(first_j, len(bars)):
        # 1. Legs confirmed by this candle's open: the newest one replaces any waiting order
        while li < len(legs) and legs[li][0] <= j:
            start, d, origin, extreme, oi, ei = legs[li]
            li += 1
            if trade is not None or (want and d != want):
                continue
            size = abs(extreme - origin)
            entry = extreme - d * s["ote_entry"] * size
            if s["stop_level"] is None:
                stop = origin - d * s["stop_buffer"]
            else:
                stop = extreme - d * s["stop_level"] * size - d * s["stop_buffer"]
            risk = abs(entry - stop)
            # stop already broken while the swing was being confirmed: no setup
            if ei + 1 < j and ((d == 1 and l[ei + 1:j].min() <= stop) or (d == -1 and h[ei + 1:j].max() >= stop)):
                setup = None
                continue
            target = extreme if s["target_mode"] == "leg_end" else entry + d * s["target_r"] * risk
            setup = {"dir": d, "origin": origin, "extreme": extreme, "size": size, "entry": entry,
                     "stop": stop, "target": target, "placed": times[j],
                     "fvg_in_ote": False, "bias": 0}

        # 2. Waiting order: fill at the OTE, or cancel on a new high (low) first
        filled_now = False
        if setup is not None and trade is None:
            d, lim, ext = setup["dir"], setup["entry"], setup["extreme"]
            fill = None
            live = kz[j]                         # outside trading hours the order isn't live
            if d == 1:
                if live and o[j] <= lim:
                    fill = o[j]
                elif h[j] > ext:
                    setup = None                 # swept a new high before reaching the OTE
                elif live and l[j] <= lim:
                    fill = lim
            else:
                if live and o[j] >= lim:
                    fill = o[j]
                elif l[j] < ext:
                    setup = None
                elif live and h[j] >= lim:
                    fill = lim
            if fill is not None:
                cost = spread[j] + commission_fn(fill) + s["slippage"]
                trade = {**setup, "fill": fill, "fill_time": times[j], "cost": cost}
                setup, filled_now = None, True

        # 3. Open trade: stop first, target only after the fill candle
        if trade is not None:
            d, stop, target = trade["dir"], trade["stop"], trade["target"]
            ref = trade["fill"] if filled_now else o[j]
            exit_px = reason = None
            if d == 1 and l[j] <= stop:
                exit_px, reason = min(ref, stop), "stop"
            elif d == -1 and h[j] >= stop:
                exit_px, reason = max(ref, stop), "stop"
            elif not filled_now and d == 1 and h[j] >= target:
                exit_px, reason = max(o[j], target), "target"
            elif not filled_now and d == -1 and l[j] <= target:
                exit_px, reason = min(o[j], target), "target"
            if exit_px is not None:
                trades.append(bt.close_trade(trade, exit_px, times[j], reason))
                trade = None
    if trade is not None:
        trades.append(bt.close_trade(trade, c[-1], times[-1], "open at end"))
    return pd.DataFrame(trades)


# ======================================================================
# Report
# ======================================================================
def cost_in_r(t):
    return t["cost_usd"].sum() / t["risk_usd"].sum() if len(t) else np.nan


def run(bars_by_tf, s, contract_size, symbol="XAUUSD"):
    import mt5_test as mt
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ftag = "" if s["market"] == "gold" else f"_{s['market']}"
    out = []
    def say(line=""):
        print(line)
        out.append(line)

    def commission(px, plat=None):
        if s["market"] != "gold":
            return 2 * s["index_commission"]
        return mt.commission_per_oz(px, plat or s["platform"], s["account"], contract_size)
    start = pd.Timestamp(s["start"])
    end = pd.Timestamp(s["end"]) if s["end"] else None

    def prepare(tf):
        df = bars_by_tf[tf]
        df = df[df.index >= start - pd.Timedelta(days=3)]
        if end is not None:
            df = df[df.index <= end]
        return df

    def backtest(tf, s2):
        df = prepare(tf)
        legs = scalp_legs(df, s2)
        return simulate(df, legs, s2, lambda px: commission(px, s2["platform"]), first_time=start), df, legs

    tf = s["timeframe"]
    trades, bars, legs = backtest(tf, s)
    period = bars.index[bars.index >= start]
    if len(period) == 0:
        raise SystemExit(f"No {tf} candles after {start:%d %b %Y}.")
    split = period[0] + (period[-1] - period[0]) / 2
    h4 = bt.resample(bars, "4h")
    trades = bt.add_tags(trades, bars, h4, s)
    days = max(len(pd.Index(period.date).unique()), 1)

    say(f"\nICT OTE scalper on IC Markets {symbol} {tf} candles, {period[0]:%d %b %Y} to {period[-1]:%d %b %Y} "
        f"({len(period):,} candles, {len(legs):,} legs that swept a swing)")
    say("Settings: " + ", ".join(f"{k}={v}" for k, v in s.items() if k not in ("ltf_bars",)))
    say("Columns: n trades, win rate, average R after costs, total R, net $ per ounce, profit factor,")
    say("max drawdown ($/oz), t-stat (|t| > 2 = unlikely to be luck). R = the trade's planned risk.")
    if s["target_mode"] == "leg_end" and s["stop_level"] is not None:
        rr = s["ote_entry"] / (s["stop_level"] - s["ote_entry"])
    else:
        rr = s["target_r"]
    say(f"Each win is about {rr:.2f}R, so it needs a win rate above {100 / (1 + rr):.1f}% to break even before costs.")
    say()
    say("1. OVERALL")
    say(bt.HEADER)
    say(bt.fmt("All trades", bt.summary(trades)))
    if trades.empty:
        (OUT_DIR / f"scalper{ftag}_report.txt").write_text("\n".join(out), encoding="utf-8")
        return trades
    say(bt.fmt(f"First half (to {split:%d %b %Y})", bt.summary(trades[trades["fill_time"] < split])))
    say(bt.fmt("Second half", bt.summary(trades[trades["fill_time"] >= split])))
    say(bt.fmt("Longs", bt.summary(trades[trades["direction"] == "long"])))
    say(bt.fmt("Shorts", bt.summary(trades[trades["direction"] == "short"])))
    say(f"  {len(trades) / days:.1f} trades a trading day, average hold {trades['hours_held'].mean() * 60:.0f} minutes, "
        f"average risk ${trades['risk_usd'].mean():.2f}/oz, average cost ${trades['cost_usd'].mean():.2f}/oz "
        f"({cost_in_r(trades):.2f}R a trade)")
    say("  Exits: " + ", ".join(f"{k} {v}" for k, v in trades["exit_reason"].value_counts().items()))
    say(" By quarter:")
    for q, grp in trades.groupby(trades["fill_time"].dt.to_period("Q")):
        say(bt.fmt(str(q), bt.summary(grp)))

    say()
    say("2. WHAT EXPLAINS THE RESULTS (ontology tags)")
    say("   Read these as clues, not rules: choosing the best group would be tuning on the same data.")
    for tag, title in (("session", "UK session at entry"),
                       ("us_release_hour", "Filled within 30 min after a US release"),
                       ("volatility", "Volatility (4H ATR vs last 100 bars)"),
                       ("dollar_24h", "US dollar over the previous 24h")):
        say(f" {title}:")
        for val, grp in trades.groupby(tag):
            say(bt.fmt(str(val), bt.summary(grp)))

    say()
    say("3. HOW MUCH COSTS MATTER (same trades)")
    say(bt.HEADER)
    gross = trades.assign(net_usd=trades["gross_usd"], cost_usd=0.0, r_net=trades["gross_usd"] / trades["risk_usd"])
    say(bt.fmt("Before any costs", bt.summary(gross)))
    say(bt.fmt(f"After costs, {s['platform']} commission", bt.summary(trades)))
    if s["market"] == "gold":
        other = "tradingview" if s["platform"] == "mt5" else "mt5"
        t_other, _, _ = backtest(tf, {**s, "platform": other})
        say(bt.fmt(f"After costs, {other} commission", bt.summary(t_other)))

    say()
    say("4. HOW SENSITIVE IT IS (whole period; for understanding only, not for picking)")
    say("   With several rows, one will look best by luck. Changing the rules to the best row")
    say("   and testing on the same data is how the earlier tests fooled us.")
    say(bt.HEADER)
    for name, change in (("Your settings", {}),
                         ("Last version: target at the leg's end", {"target_mode": "leg_end"}),
                         ("Target 2.5R", {"target_r": 2.5}),
                         ("Entry 70.5% instead of 62%", {"ote_entry": 0.705}),
                         ("No sweep required", {"require_sweep": False}),
                         ("London and New York hours only", {"kill_zone_uk": ("07:00", "16:30")})):
        t2 = trades if not change else backtest(tf, {**s, **change})[0]
        say(bt.fmt(name, bt.summary(t2)))

    compare = [x for x in s["compare_timeframes"] if x in bars_by_tf]
    if len(compare) > 1:
        say()
        say("5. TIMEFRAME COMPARISON (same rules, same dates)")
        say(bt.HEADER)
        for tf2 in compare:
            t3 = trades if tf2 == tf else backtest(tf2, s)[0]
            say(bt.fmt(f"{tf2}, all", bt.summary(t3)))
            if not t3.empty:
                say(bt.fmt(f"{tf2}, first half", bt.summary(t3[t3["fill_time"] < split])))
                say(bt.fmt(f"{tf2}, second half", bt.summary(t3[t3["fill_time"] >= split])))
                say(f"  {'':<34} {len(t3) / days:.1f} trades a day, cost {cost_in_r(t3):.2f}R a trade")

    trades.round({k: 3 for k in trades.select_dtypes("number").columns}).to_csv(
        OUT_DIR / f"scalper{ftag}_trades.csv", index=False)
    bt.plot_equity(trades, split, OUT_DIR / f"scalper{ftag}_equity.png")
    (OUT_DIR / f"scalper{ftag}_report.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"\nSaved: results/test4_ict_scalper/scalper{ftag}_report.txt, results/test4_ict_scalper/scalper{ftag}_trades.csv, results/test4_ict_scalper/scalper{ftag}_equity.png")
    return trades


# ======================================================================
# Daily (swing) version
# ======================================================================
def fetch_daily(settings):
    """IC Markets XAUUSD daily candles from MT5 (server time: each day closes at 5pm New York)."""
    import mt5_test as mt
    mt.connect()
    try:
        symbol, info = mt.find_gold()
        rates = None
        for count in (settings["daily_bars"], 10000, 5000, 3000):
            rates = mt.mt5.copy_rates_from_pos(symbol, mt.mt5.TIMEFRAME_D1, 0, count)
            if rates is not None and len(rates):
                break
    finally:
        mt.mt5.shutdown()
    if rates is None or not len(rates):
        raise SystemExit("MT5 returned no daily history. Open an XAUUSD D1 chart, press Home, try again.")
    df = pd.DataFrame(rates)
    df.index = pd.to_datetime(df["time"], unit="s")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["spread_usd"] = df["spread"] * info.point
    df["utc"] = mt.server_to_utc(df.index)
    df = bt.clean_history(df[["open", "high", "low", "close", "spread_usd", "utc"]], 1440, settings, "1d")
    print(f"  1d: {len(df):,} candles, {df.index[0]:%d %b %Y} to {df.index[-1]:%d %b %Y}")
    return df


def map_legs(legs, leg_bars, exec_bars):
    """Daily legs re-expressed on the hourly (execution) candles: a leg can be traded from the
    first hourly candle after the confirming daily candle closes, and the 'stop already hit'
    check starts at the first hourly candle after the leg's extreme day."""
    day = pd.Timedelta(days=1)
    t = exec_bars.index
    out = []
    for start, d, origin, extreme, oi, ei in legs:
        if start >= len(leg_bars):
            continue
        known = leg_bars.index[start - 1] + day           # close of the confirming candle
        j = int(np.searchsorted(t, known, side="left"))
        if j >= len(t) or known < t[0]:
            continue
        after_extreme = int(np.searchsorted(t, leg_bars.index[ei] + day, side="left"))
        out.append((j, d, origin, extreme, 0, after_extreme - 1))
    out.sort(key=lambda x: (x[0], x[5]))
    return out


def swap_per_oz(info, price, direction):
    """Overnight swap in $ per ounce per night (negative = you pay), from MT5's symbol info."""
    if info is None:
        return None
    mode = getattr(info, "swap_mode", None)
    val = getattr(info, "swap_long" if direction == 1 else "swap_short", None)
    if mode is None or val is None:
        return None
    if mode == 1:                       # points
        return val * info.point
    if mode in (2, 3, 4):               # money per lot
        return val / info.trade_contract_size
    if mode in (5, 6):                  # annual interest %
        return price * val / 100 / 360
    return None


def swap_nights(fill, exit_, triple_day):
    """Rollovers between fill and exit (server midnight, Monday to Friday nights; the
    triple-swap night counts 3). triple_day uses MT5's numbering: 0 = Sunday, 3 = Wednesday."""
    fill, exit_ = pd.Timestamp(fill), pd.Timestamp(exit_)
    days = pd.date_range(fill.normalize() + pd.Timedelta(days=1), exit_.normalize(), freq="D")
    triple_py = (triple_day - 1) % 7    # MT5 Sunday=0 -> Python Monday=0
    nights = 0
    for dday in days:
        night = (dday - pd.Timedelta(days=1)).weekday()
        if night <= 4:
            nights += 3 if night == triple_py else 1
    return nights


def add_swap(trades, info):
    if trades.empty or info is None:
        return trades, False
    triple = getattr(info, "swap_rollover3days", 3)
    swaps = []
    for _, r in trades.iterrows():
        d = 1 if r["direction"] == "long" else -1
        per = swap_per_oz(info, r["entry"], d)
        if per is None:
            return trades, False
        swaps.append(per * swap_nights(r["fill_time"], r["exit_time"], triple))
    t = trades.copy()
    t["swap_usd"] = swaps
    t["net_usd"] = t["net_usd"] + t["swap_usd"]
    t["r_net"] = t["net_usd"] / t["risk_usd"]
    return t, True


def run_daily(d1, exec_bars, s, contract_size, swap_info=None, label_exec="1h", symbol="XAUUSD"):
    import mt5_test as mt
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ftag = "" if s["market"] == "gold" else f"_{s['market']}"
    out = []
    def say(line=""):
        print(line)
        out.append(line)

    def commission(px, plat=None):
        if s["market"] != "gold":
            return 2 * s["index_commission"]
        return mt.commission_per_oz(px, plat or s["platform"], s["account"], contract_size)
    start = pd.Timestamp(s["daily_start"]) if s["daily_start"] else max(exec_bars.index[0], d1.index[0])
    ex = exec_bars[exec_bars.index >= start - pd.Timedelta(days=10)]

    def backtest(s2, swap=True):
        legs = map_legs(scalp_legs(d1, s2), d1, ex)
        t = simulate(ex, legs, s2, lambda px: commission(px, s2["platform"]), first_time=start)
        if swap and s2["charge_swap"]:
            t, _ = add_swap(t, swap_info)
        return t

    raw = backtest(s, swap=False)
    trades, swapped = add_swap(raw, swap_info) if s["charge_swap"] else (raw, False)
    period = ex.index[ex.index >= start]
    split = period[0] + (period[-1] - period[0]) / 2
    years = max((period[-1] - period[0]).days / 365.25, 1 / 365.25)
    rr = s["target_r"] if s["target_mode"] == "r" else s["ote_entry"] / (s["stop_level"] - s["ote_entry"])

    say(f"\nICT OTE swing strategy on IC Markets {symbol}: legs from daily candles, fills checked on "
        f"{label_exec} candles, {period[0]:%d %b %Y} to {period[-1]:%d %b %Y}")
    say("Settings: " + ", ".join(f"{k}={v}" for k, v in s.items() if k not in ("ltf_bars", "h1_bars", "daily_bars")))
    if swapped:
        px = float(trades["entry"].iloc[-1])
        say(f"Overnight swap at IC Markets' current rates: long {swap_per_oz(swap_info, px, 1):+.2f}, "
            f"short {swap_per_oz(swap_info, px, -1):+.2f} $ per unit a night (triple on one night a week). "
            "Rates were lower when interest rates were near zero, so older years are charged too much.")
    else:
        say("Overnight swap NOT included (MT5 didn't report it here).")
    say("Columns: n trades, win rate, average R after costs, total R, net $ per ounce, profit factor,")
    say("max drawdown ($/oz), t-stat (|t| > 2 = unlikely to be luck). R = the trade's planned risk.")
    say(f"Each win is about {rr:.2f}R, so it needs a win rate above {100 / (1 + rr):.1f}% to break even before costs.")
    say()
    say("1. OVERALL")
    say(bt.HEADER)
    say(bt.fmt("All trades", bt.summary(trades)))
    if trades.empty:
        (OUT_DIR / f"scalper{ftag}_daily_report.txt").write_text("\n".join(out), encoding="utf-8")
        return trades
    say(bt.fmt(f"First half (to {split:%b %Y})", bt.summary(trades[trades["fill_time"] < split])))
    say(bt.fmt("Second half", bt.summary(trades[trades["fill_time"] >= split])))
    say(bt.fmt("2025 to 2026 only", bt.summary(trades[trades["fill_time"] >= "2025-01-01"])))
    say(bt.fmt("Longs", bt.summary(trades[trades["direction"] == "long"])))
    say(bt.fmt("Shorts", bt.summary(trades[trades["direction"] == "short"])))
    say(f"  {len(trades) / years:.1f} trades a year, average hold {trades['hours_held'].mean() / 24:.1f} days, "
        f"average risk ${trades['risk_usd'].mean():.2f}/oz, spread and commission {cost_in_r(trades):.3f}R a trade"
        + (f", swap {(trades['swap_usd'].sum() / trades['risk_usd'].sum()):+.3f}R a trade" if swapped else ""))
    say("  Exits: " + ", ".join(f"{k} {v}" for k, v in trades["exit_reason"].value_counts().items()))
    say(" By year:")
    for y, grp in trades.groupby(trades["fill_time"].dt.year):
        say(bt.fmt(str(y), bt.summary(grp)))

    say()
    say("2. HOW MUCH COSTS MATTER (same trades)")
    say(bt.HEADER)
    gross = raw.assign(net_usd=raw["gross_usd"], cost_usd=0.0, r_net=raw["gross_usd"] / raw["risk_usd"])
    say(bt.fmt("Before any costs", bt.summary(gross)))
    say(bt.fmt("After spread and commission", bt.summary(raw)))
    if swapped:
        say(bt.fmt("After spread, commission and swap", bt.summary(trades)))

    say()
    say("3. HOW SENSITIVE IT IS (whole period; for understanding only, not for picking)")
    say("   With several rows, one will look best by luck. Changing the rules to the best row")
    say("   and testing on the same data is how the earlier tests fooled us.")
    say(bt.HEADER)
    for name, change in (("Your settings", {}),
                         ("Stop at the start of the leg", {"stop_level": 1.0}),
                         ("Target at the leg's end", {"target_mode": "leg_end"}),
                         ("Target 2R", {"target_r": 2.0}),
                         ("Entry 70.5% instead of 62%", {"ote_entry": 0.705}),
                         ("No sweep required", {"require_sweep": False})):
        t2 = trades if not change else backtest({**s, **change})
        say(bt.fmt(name, bt.summary(t2)))

    say()
    say("4. DAILY CANDLES ONLY, ALL OF MT5'S DAILY HISTORY (a rougher check)")
    say("   Without hourly candles the order of events inside a day is unknown, so this assumes the")
    say("   worst: when a day touches both the stop and the target, the stop counts, and when a day")
    say("   reaches the entry and also makes a new high, the trade is skipped.")
    say(bt.HEADER)
    td = simulate(d1, scalp_legs(d1, s), s, lambda px: commission(px, s["platform"]))
    if s["charge_swap"]:
        td, _ = add_swap(td, swap_info)
    say(bt.fmt(f"All ({d1.index[0]:%Y} to {d1.index[-1]:%Y})", bt.summary(td)))
    if not td.empty:
        for dec, grp in td.groupby((td["fill_time"].dt.year // 5) * 5):
            say(bt.fmt(f"{dec} to {dec + 4}", bt.summary(grp)))

    trades.round({k: 3 for k in trades.select_dtypes("number").columns}).to_csv(
        OUT_DIR / f"scalper{ftag}_daily_trades.csv", index=False)
    bt.plot_equity(trades, split, OUT_DIR / f"scalper{ftag}_daily_equity.png")
    (OUT_DIR / f"scalper{ftag}_daily_report.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"\nSaved: results/test4_ict_scalper/scalper{ftag}_daily_report.txt, results/test4_ict_scalper/scalper{ftag}_daily_trades.csv, results/test4_ict_scalper/scalper{ftag}_daily_equity.png")
    return trades


# ======================================================================
# Other markets (US100)
# ======================================================================
CANDIDATES = {"us100": ["USTEC", "US100", "NAS100", "USTECH", "NDX100", "US100.cash", "USTEC.a"]}
MT5_CODES = {"1m": "TIMEFRAME_M1", "3m": "TIMEFRAME_M3", "15m": "TIMEFRAME_M15", "1h": "TIMEFRAME_H1", "1d": "TIMEFRAME_D1"}
MINUTES = {"1m": 1, "3m": 3, "15m": 15, "1h": 60, "1d": 1440}


def find_symbol(market):
    import mt5_test as mt
    if market == "gold":
        return mt.find_gold()
    for name in CANDIDATES[market]:
        if mt.mt5.symbol_info(name) is not None:
            break
    else:
        raise SystemExit(f"Couldn't find {market.upper()} in MT5 (tried {', '.join(CANDIDATES[market])}). "
                         "Add it to Market Watch, or put its name first in CANDIDATES.")
    mt.mt5.symbol_select(name, True)
    info = mt.mt5.symbol_info(name)
    print(f"Symbol: {name} (contract size {info.trade_contract_size:g}, price step {info.point:g})")
    return name, info


def fetch_market(market, tf, settings, refresh=False):
    """Candles for any market from MT5, cleaned like the gold data and cached for a day.
    MT5 records a spread of 0 on some old candles; those get the median recorded spread."""
    import time
    cache = bt.HERE / "data" / f"mt5_{market}_{tf}.pkl"
    if cache.exists() and not refresh and time.time() - cache.stat().st_mtime < 86400:
        df = pd.read_pickle(cache)
        print(f"Using cached {market} {tf} candles ({len(df):,}); add 'refresh' to re-download")
    else:
        import mt5_test as mt
        # ask for about the same span of history on every minute timeframe (3m: a third as many
        # candles as 1m), so MT5 isn't asked to build years of 3-minute candles it doesn't have
        counts = {"1d": settings["daily_bars"], "1h": settings["h1_bars"]}.get(tf, settings["ltf_bars"] // MINUTES[tf])
        print(f"Downloading {market} {tf} candles from MT5...")
        mt.connect()
        try:
            symbol, info = find_symbol(market)
            code = getattr(mt.mt5, MT5_CODES[tf])
            rates = None
            for count in (counts, 2000000, 1000000, 500000, 200000, 100000, 50000, 20000, 10000, 5000):
                if count > counts:
                    continue
                rates = mt.mt5.copy_rates_from_pos(symbol, code, 0, count)
                if rates is not None and len(rates):
                    break
        finally:
            mt.mt5.shutdown()
        if rates is None or not len(rates):
            raise SystemExit(f"MT5 returned no {tf} history for {symbol}. Open its chart, press Home, try again.")
        df = pd.DataFrame(rates)
        df.index = pd.to_datetime(df["time"], unit="s")
        df = df[~df.index.duplicated(keep="last")].sort_index()
        df["spread_usd"] = df["spread"] * info.point
        df["utc"] = mt.server_to_utc(df.index)
        df = df[["open", "high", "low", "close", "spread_usd", "utc"]]
        cache.parent.mkdir(exist_ok=True)
        df.to_pickle(cache)
    nonzero = df.loc[df["spread_usd"] > 0, "spread_usd"]
    fill = float(nonzero.median()) if len(nonzero) else settings["zero_spread_fill"]
    df = bt.clean_history(df, MINUTES[tf], {**settings, "zero_spread_fill": fill}, tf)
    print(f"  {market} {tf}: {len(df):,} candles, {df.index[0]:%d %b %Y} to {df.index[-1]:%d %b %Y}")
    return df


if __name__ == "__main__":
    refresh = False
    for arg in (a.lower() for a in sys.argv[1:]):
        if arg in ("1m", "3m", "1d"):
            SETTINGS["timeframe"] = arg
        elif arg in ("us100", "gold"):
            SETTINGS["market"] = arg
        elif arg == "refresh":
            refresh = True
    import mt5_test as mt
    market = SETTINGS["market"]
    mt.connect()
    try:
        symbol, info = find_symbol(market)
    finally:
        mt.mt5.shutdown()
    if SETTINGS["timeframe"] == "1d":
        if market == "gold":
            d1 = fetch_daily(SETTINGS)
            h1, _, _ = bt.fetch_h1(SETTINGS)
        else:
            d1 = fetch_market(market, "1d", SETTINGS, refresh)
            h1 = fetch_market(market, "1h", SETTINGS, refresh)
        run_daily(d1, h1, SETTINGS, info.trade_contract_size, info, symbol=symbol)
    else:
        tfs = list(dict.fromkeys([SETTINGS["timeframe"], *SETTINGS["compare_timeframes"]]))
        if market == "gold":
            data = {tf: bt.fetch_ltf(tf, SETTINGS, refresh) for tf in tfs}
        else:
            data = {tf: fetch_market(market, tf, SETTINGS, refresh) for tf in tfs}
        run(data, SETTINGS, info.trade_contract_size, symbol=symbol)
