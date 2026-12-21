"""ICT OTE / MSS strategy backtest on IC Markets XAUUSD (via MetaTrader 5).

Top-down, the way you trade it:
    Bias (daily)    Daily bias turns bullish after a daily close above the latest
                    daily swing high, bearish after a close below the latest swing
                    low. Dealing range = latest daily swing high and low; above 50%
                    is premium, below is discount.
    Setup (1H)      Bullish leg = a 1H swing low followed by a higher 1H swing high
                    (shorts: the mirror image), at least min_leg_atr x the 1H ATR.
                    Its OTE zone is the 62-79% retracement. (leg_timeframe "4h" =
                    the earlier version with 4H legs.)
    Entry (MSS)     Inside the OTE zone, price sweeps a swing low on the entry
                    timeframe (15m, 3m or 1m), then a candle CLOSES above the swing
                    high that formed before that sweep, leaving a fair value gap.
                    Limit order at the middle of the gap, stop below the sweep low,
                    target the leg's swing high (at least 1.5R). Orders only fill in
                    the London/NY kill zone (07:00-16:30 UK).
    entry_model "ote" = version 1: a plain limit at the 70.5% level, no MSS.

Every trade pays the real IC Markets spread at the fill plus commission, and is
tagged with its context (session, US release time, FVG in the OTE zone,
volatility, what the dollar was doing) so the report can show what explains the
winners and losers. Section 4 runs the same rules on 15m, 3m and 1m entries over
the same dates.

It only READS price data from MT5. It never places a trade.

Run (MT5 open and logged into your demo account):
    py strategies/backtest.py             1H legs, MSS on 15m, plus the 15m / 3m / 1m comparison
    py strategies/backtest.py 1m          detailed report for 1-minute entries (or 3m)
    py strategies/backtest.py legs4h 1h   the previous version (4H legs, MSS on 1H)
    py strategies/backtest.py ote         version 1 (plain OTE limit)
    py strategies/backtest.py refresh     re-download the minute data (it is cached for a day)
For the longest minute history, in MT5 set Tools > Options > Charts >
"Max. bars in chart" to Unlimited, then restart MT5.
"""

import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ======================================================================
# SETTINGS - change these and run again
# ======================================================================
SETTINGS = {
    "entry_model": "mss",         # "mss" = ICT market structure shift (version 2), "ote" = plain OTE limit (version 1)
    "leg_timeframe": "1h",        # where the impulse leg and its OTE zone come from: "1h" or "4h"
    "mss_timeframe": "15m",       # where the MSS entry is found: "15m", "3m", "1m" (or "1h" with 4H legs)
    "compare_timeframes": ("15m", "3m", "1m"),  # section 4: same rules on each; () to skip
    # --- MSS entry (version 2)
    "ltf_swing_strength": 1,      # swings on the entry timeframe: candles each side (1 = ICT 3-candle swing)
    "require_sweep": True,        # price must take a swing low (sell-side liquidity) inside the zone first
    "require_displacement_fvg": True,  # the shift must leave a fair value gap
    "fvg_entry": 0.5,             # limit entry inside the FVG: 0.5 = middle (consequent encroachment)
    "min_rr": 1.5,                # skip setups whose target is less than this many R away
    "kill_zone_uk": ("07:00", "16:30"),  # orders only fill in this UK window; None = any time
    "setup_expiry_candles": 30,   # give up on a leg after this many leg-timeframe candles (30 x 1H = 30 hours)
    "mss_order_expiry_candles": 48,  # cancel an unfilled order after this many entry-timeframe candles
    # --- Leg, bias and trade
    "entry_timeframe": "1h",      # OTE model only: "1h" or "4h" candles to fill and manage trades on
    "swing_strength": 2,          # daily and leg-timeframe swings: candles each side (2 = 5-candle swing)
    "min_leg_atr": 2.0,           # ignore legs smaller than this many ATRs (ATR of the leg timeframe)
    "ote_entry": 0.705,           # OTE model: limit at this retracement of the leg
    "ote_zone": (0.62, 0.79),     # the OTE zone
    "stop_buffer": 0.50,          # $ beyond the swing low/high for the stop
    "target_mode": "swing",       # "swing" = back to the leg's high/low, "r" = fixed R multiple
    "target_r": 2.0,              # used when target_mode is "r"
    "use_daily_bias": True,       # only trade in the direction of the daily bias
    "use_premium_discount": True, # longs only in discount, shorts only in premium (daily range)
    "direction": "both",          # "both", "long" or "short"
    "order_expiry_hours": 120,    # OTE model: cancel an unfilled order after this many hours
    "platform": "tradingview",    # where you place trades: "tradingview" or "mt5" (sets commission)
    "account": "raw",             # "raw" or "standard"
    "slippage": 0.0,              # extra $/oz per trade
    "h1_bars": 100000,            # most 1-hour candles to request from MT5 (it gives what it has)
    "zero_spread_fill": 0.05,     # MT5 records a spread of 0 on many old candles; charge this $/oz instead
    "ltf_bars": 3000000,          # most minute candles to request (MT5 gives what it has)
    "driver_tags": True,          # tag trades with what the dollar was doing (uses Yahoo data)
}

ROOT = Path(__file__).resolve().parents[1]   # the project folder: data/ and results/ live there
HERE = ROOT
RESULTS_DIR = HERE / "results"
OUT_DIR = RESULTS_DIR / "test3_ict_mss"   # this test's reports and charts


# ======================================================================
# Data
# ======================================================================
def clean_history(df, minutes, settings, label):
    """MT5 pads its oldest history with one candle a day under every timeframe. Drop
    everything up to the last month where most gaps aren't the candle length, and charge
    a normal spread where MT5 recorded none."""
    step = pd.Timedelta(minutes=minutes)
    ok = pd.Series(df.index.to_series().diff().eq(step).to_numpy(), index=df.index)
    monthly = ok.groupby(df.index.to_period("M")).mean()
    bad = monthly[monthly < 0.2]
    if len(bad):
        start = (bad.index[-1] + 1).to_timestamp()
        dropped = int((df.index < start).sum())
        df = df[df.index >= start]
        if dropped:
            print(f"  {label}: ignoring {dropped:,} padded candles before {start:%b %Y} (not real {label} data)")
    df = df.copy()
    df["spread_usd"] = df["spread_usd"].mask(df["spread_usd"] <= 0, settings["zero_spread_fill"])
    return df


def fetch_h1(settings):
    """IC Markets XAUUSD hourly bars, indexed by SERVER time (so daily candles
    close at the New York 5pm close, like on the MT5 chart)."""
    import mt5_test as mt
    mt.connect()
    try:
        symbol, info = mt.find_gold()
        rates = None
        for count in (settings["h1_bars"], 60000, 40000, 30000, 20000, 10000):
            if count > settings["h1_bars"]:
                continue
            rates = mt.mt5.copy_rates_from_pos(symbol, mt.mt5.TIMEFRAME_H1, 0, count)
            if rates is not None and len(rates):
                break
            print(f"  MT5 couldn't supply {count} hourly bars, trying fewer...")
    finally:
        mt.mt5.shutdown()
    if rates is None or not len(rates):
        raise SystemExit("MT5 returned no hourly history. Open an XAUUSD H1 chart, press Home, try again.")
    df = pd.DataFrame(rates)
    df.index = pd.to_datetime(df["time"], unit="s")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["spread_usd"] = df["spread"] * info.point
    df["utc"] = mt.server_to_utc(df.index)
    df = clean_history(df[["open", "high", "low", "close", "spread_usd", "utc"]], 60, settings, "1h")
    print(f"  1h: {len(df):,} candles, {df.index[0]:%d %b %Y} to {df.index[-1]:%d %b %Y}")
    return df, symbol, info


MT5_TIMEFRAMES = {"1m": "TIMEFRAME_M1", "3m": "TIMEFRAME_M3", "15m": "TIMEFRAME_M15"}


def fetch_ltf(tf, settings, refresh=False):
    """15m / 3m / 1m XAUUSD candles from MT5 (server time), cached in data/ for a day."""
    cache = HERE / "data" / f"mt5_xauusd_{tf}.pkl"
    if cache.exists() and not refresh and time.time() - cache.stat().st_mtime < 86400:
        df = clean_history(pd.read_pickle(cache), TF_MINUTES[tf], settings, tf)
        print(f"Using cached {tf} candles ({len(df):,}, from {df.index[0]:%d %b %Y}); "
              f"add 'refresh' to re-download")
        return df
    import mt5_test as mt
    print(f"Downloading {tf} candles from MT5 (minute data can take a minute)...")
    mt.connect()
    try:
        symbol, info = mt.find_gold()
        code = getattr(mt.mt5, MT5_TIMEFRAMES[tf])
        rates = None
        for count in (settings["ltf_bars"], 2000000, 1000000, 500000, 250000, 100000, 50000):
            if count > settings["ltf_bars"]:
                continue
            rates = mt.mt5.copy_rates_from_pos(symbol, code, 0, count)
            if rates is not None and len(rates):
                break
            print(f"  MT5 couldn't supply {count:,} {tf} candles, trying fewer...")
    finally:
        mt.mt5.shutdown()
    if rates is None or not len(rates):
        raise SystemExit(f"MT5 returned no {tf} history. Open an XAUUSD {tf} chart, press Home, try again.")
    df = pd.DataFrame(rates)
    df.index = pd.to_datetime(df["time"], unit="s")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["spread_usd"] = df["spread"] * info.point
    df["utc"] = mt.server_to_utc(df.index)
    df = df[["open", "high", "low", "close", "spread_usd", "utc"]]
    cache.parent.mkdir(exist_ok=True)
    df.to_pickle(cache)
    df = clean_history(df, TF_MINUTES[tf], settings, tf)
    print(f"  {tf}: {len(df):,} candles, {df.index[0]:%d %b %Y} to {df.index[-1]:%d %b %Y}")
    return df


def resample(h1, rule):
    agg = h1.resample(rule, origin="start_day", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    agg["close_time"] = agg.index + pd.Timedelta(rule)
    return agg


def atr(df, n=14):
    prev = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - prev).abs(),
                    (df["low"] - prev).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def find_swings(df, k):
    """Fractal swings. A swing at bar i is only KNOWN once bar i+k has closed."""
    hi, lo = df["high"].to_numpy(), df["low"].to_numpy()
    close_time = df["close_time"].to_numpy()
    out = []
    for i in range(k, len(df) - k):
        left_h, right_h = hi[i - k:i], hi[i + 1:i + k + 1]
        if hi[i] > left_h.max() and hi[i] >= right_h.max():
            out.append({"type": "high", "idx": i, "price": hi[i], "known": close_time[i + k]})
        left_l, right_l = lo[i - k:i], lo[i + 1:i + k + 1]
        if lo[i] < left_l.min() and lo[i] <= right_l.min():
            out.append({"type": "low", "idx": i, "price": lo[i], "known": close_time[i + k]})
    return out


# ======================================================================
# Higher-timeframe context
# ======================================================================
def daily_states(d1, k):
    """Daily bias and dealing range as known after each daily close."""
    swings = find_swings(d1, k)
    by_known = {}
    for s in swings:
        by_known.setdefault(s["idx"] + k, []).append(s)
    sh = sl = None
    bias = 0
    rows = []
    for i in range(len(d1)):
        for s in by_known.get(i, []):
            if s["type"] == "high":
                sh = s["price"]
            else:
                sl = s["price"]
        c = d1["close"].iat[i]
        if sh is not None and c > sh:
            bias = 1
        elif sl is not None and c < sl:
            bias = -1
        eq = (sh + sl) / 2 if sh is not None and sl is not None else np.nan
        rows.append({"time": d1["close_time"].iat[i], "bias": bias, "range_high": sh,
                     "range_low": sl, "equilibrium": eq})
    return pd.DataFrame(rows).set_index("time")


def find_legs(h4, settings):
    """Impulse legs on the leg timeframe (1H or 4H), with the time each became known."""
    k = settings["swing_strength"]
    swings = sorted(find_swings(h4, k), key=lambda s: (s["known"], s["idx"]))
    h4_atr = atr(h4).to_numpy()
    hi, lo = h4["high"].to_numpy(), h4["low"].to_numpy()
    z_lo, z_hi = settings["ote_zone"]
    highs, lows, legs = [], [], []
    for s in swings:
        if s["type"] == "high":
            highs.append(s)
            prior = [l for l in lows if l["idx"] < s["idx"]]
            if prior and prior[-1]["price"] < s["price"]:
                a, b, direction = prior[-1], s, 1
            else:
                continue
        else:
            lows.append(s)
            prior = [h for h in highs if h["idx"] < s["idx"]]
            if prior and prior[-1]["price"] > s["price"]:
                a, b, direction = prior[-1], s, -1
            else:
                continue
        size = abs(b["price"] - a["price"])
        leg_atr = h4_atr[b["idx"]]
        if not np.isfinite(leg_atr) or size < settings["min_leg_atr"] * leg_atr:
            continue
        # OTE zone and whether a 4H fair value gap inside the leg overlaps it
        if direction == 1:
            zone = (b["price"] - z_hi * size, b["price"] - z_lo * size)
            gaps = [(hi[j - 2], lo[j]) for j in range(a["idx"] + 2, b["idx"] + 1) if lo[j] > hi[j - 2]]
        else:
            zone = (b["price"] + z_lo * size, b["price"] + z_hi * size)
            gaps = [(lo[j], hi[j - 2]) for j in range(a["idx"] + 2, b["idx"] + 1) if hi[j] < lo[j - 2]]
            gaps = [(min(g), max(g)) for g in gaps]
        fvg = any(g[0] < zone[1] and g[1] > zone[0] for g in gaps)
        legs.append({"known": pd.Timestamp(b["known"]), "dir": direction,
                     "origin": a["price"], "extreme": b["price"],
                     "origin_time": h4.index[a["idx"]], "extreme_time": h4.index[b["idx"]],
                     "size": size, "atr": leg_atr, "fvg_in_ote": fvg})
    return legs


h4_legs = find_legs   # old name


# ======================================================================
# Simulation
# ======================================================================
def make_order(leg, settings):
    d, size = leg["dir"], leg["size"]
    entry = leg["extreme"] - d * settings["ote_entry"] * size
    stop = leg["origin"] - d * settings["stop_buffer"]
    if settings["target_mode"] == "r":
        target = entry + d * settings["target_r"] * abs(entry - stop)
    else:
        target = leg["extreme"]
    return {**leg, "entry": entry, "stop": stop, "target": target}


def simulate(h1, legs, daily, settings, commission_fn):
    """Walk through the hourly bars. Orders are placed at the open of the first
    hourly bar after a leg is known; HTF information is only used once its bar
    has closed. When a bar touches both stop and target, the stop counts."""
    times = h1.index
    o, h, l, c = (h1[x].to_numpy() for x in ("open", "high", "low", "close"))
    spread = h1["spread_usd"].to_numpy()
    leg_i, pending, trade, trades = 0, None, None, []
    daily_times = daily.index.to_numpy()

    def daily_at(t):
        pos = np.searchsorted(daily_times, np.datetime64(t), side="right") - 1
        return daily.iloc[pos] if pos >= 0 else None

    for j, t in enumerate(times):
        # 1. New legs known by this bar's open
        while leg_i < len(legs) and legs[leg_i]["known"] <= t:
            leg = legs[leg_i]
            leg_i += 1
            if trade is not None:
                continue                      # one position at a time
            d = leg["dir"]
            if settings["direction"] == "long" and d != 1 or settings["direction"] == "short" and d != -1:
                continue
            state = daily_at(t)
            order = make_order(leg, settings)
            if state is None:
                continue
            if settings["use_daily_bias"] and state["bias"] != d:
                continue
            if settings["use_premium_discount"]:
                eq = state["equilibrium"]
                if not np.isfinite(eq) or (d == 1 and order["entry"] >= eq) or (d == -1 and order["entry"] <= eq):
                    continue
            # leg already broken before we could act?
            since = (times >= leg["extreme_time"]) & (times < t)
            if since.any():
                if (d == 1 and l[since].min() <= order["stop"]) or (d == -1 and h[since].max() >= order["stop"]):
                    continue
            order.update({"placed": t, "placed_j": j, "bias": state["bias"],
                          "equilibrium": state["equilibrium"]})
            pending = order                   # a new leg replaces an unfilled order

        # 2. Pending order: fill, run away, or expire
        filled_now = False
        if pending is not None and trade is None:
            d, lim = pending["dir"], pending["entry"]
            fill = None
            if d == 1 and o[j] <= lim:
                fill = o[j]
            elif d == 1 and l[j] <= lim:
                fill = lim
            elif d == -1 and o[j] >= lim:
                fill = o[j]
            elif d == -1 and h[j] >= lim:
                fill = lim
            if fill is not None:
                cost = spread[j] + commission_fn(fill) + settings["slippage"]
                trade = {**pending, "fill": fill, "fill_time": t, "fill_j": j, "cost": cost}
                pending, filled_now = None, True
            elif (d == 1 and h[j] >= pending["target"]) or (d == -1 and l[j] <= pending["target"]):
                pending = None                # price left without us
            elif (t - pending["placed"]) / pd.Timedelta(hours=1) >= settings["order_expiry_hours"]:
                pending = None

        # 3. Open trade: stop first, target only after the fill bar
        if trade is not None:
            d, stop, target = trade["dir"], trade["stop"], trade["target"]
            exit_px = reason = None
            # On the fill candle the stop is hit at the stop price, unless the
            # fill itself was already beyond it (a gap), which exits at the fill.
            ref = trade["fill"] if filled_now else o[j]
            if d == 1 and l[j] <= stop:
                exit_px, reason = min(ref, stop), "stop"
            elif d == -1 and h[j] >= stop:
                exit_px, reason = max(ref, stop), "stop"
            elif not filled_now and d == 1 and h[j] >= target:
                exit_px, reason = max(o[j], target), "target"
            elif not filled_now and d == -1 and l[j] <= target:
                exit_px, reason = min(o[j], target), "target"
            if exit_px is not None:
                trades.append(close_trade(trade, exit_px, t, reason))
                trade = None

    if trade is not None:
        trades.append(close_trade(trade, c[-1], times[-1], "open at end"))
    return pd.DataFrame(trades)


def close_trade(trade, exit_px, t, reason):
    d = trade["dir"]
    # R is measured against the PLANNED risk (order price to stop). A gap fill can land
    # right next to the stop, and dividing by that tiny distance would inflate R.
    risk = abs(trade["entry"] - trade["stop"])
    gross = d * (exit_px - trade["fill"])
    net = gross - trade["cost"]
    return {"direction": "long" if d == 1 else "short", "placed": trade["placed"],
            "fill_time": trade["fill_time"], "exit_time": t, "entry": trade["fill"],
            "stop": trade["stop"], "target": trade["target"], "exit": exit_px, "exit_reason": reason,
            "risk_usd": risk, "gross_usd": gross, "cost_usd": trade["cost"], "net_usd": net,
            "r_net": net / risk if risk > 0 else np.nan, "leg_size": trade["size"],
            "fvg_in_ote": trade["fvg_in_ote"], "daily_bias": trade["bias"],
            "leg_dir": d, "hours_held": (t - trade["fill_time"]) / pd.Timedelta(hours=1)}


# ======================================================================
# Version 2: ICT market structure shift (MSS) entries
# ======================================================================
TF_MINUTES = {"1m": 1, "3m": 3, "15m": 15, "1h": 60, "4h": 240}


def swing_arrays(bars, k):
    """Swing highs and lows on any timeframe, as sorted arrays of (candle index, price).
    A swing at candle i is higher (lower) than the k candles before it and at least as
    high (low) as the k after it, so it only becomes KNOWN when candle i+k closes."""
    hi, lo = bars["high"].reset_index(drop=True), bars["low"].reset_index(drop=True)
    left_hi, left_lo = hi.shift(1).rolling(k).max(), lo.shift(1).rolling(k).min()
    right_hi = hi[::-1].shift(1).rolling(k).max()[::-1]
    right_lo = lo[::-1].shift(1).rolling(k).min()[::-1]
    hi_idx = np.flatnonzero(((hi > left_hi) & (hi >= right_hi)).to_numpy())
    lo_idx = np.flatnonzero(((lo < left_lo) & (lo <= right_lo)).to_numpy())
    return (hi_idx, hi.to_numpy()[hi_idx]), (lo_idx, lo.to_numpy()[lo_idx])


def in_kill_zone(bars, settings):
    kz = settings.get("kill_zone_uk")
    if not kz:
        return np.ones(len(bars), dtype=bool)
    uk = pd.DatetimeIndex(bars["utc"]).tz_localize("UTC").tz_convert("Europe/London")
    mins = uk.hour * 60 + uk.minute
    start = int(kz[0][:2]) * 60 + int(kz[0][3:])
    end = int(kz[1][:2]) * 60 + int(kz[1][3:])
    return np.asarray((mins >= start) & (mins < end))


def simulate_mss(bars, legs, daily, settings, commission_fn):
    """ICT MSS model. `bars` are the entry-timeframe candles (1H, 15m, 3m or 1m) and
    `legs` come from the leg timeframe (4H or 1H). Decisions are made at candle CLOSES;
    an order created at a close can only fill from the next candle. Swings are used only
    once confirmed. When a candle touches both the stop and the target, the stop counts."""
    n = len(bars)
    if n == 0 or not legs:
        return pd.DataFrame()
    times = bars.index
    tns = pd.DatetimeIndex(times).as_unit("ns").asi8          # all times as nanoseconds
    o, h, l, c = (bars[x].to_numpy() for x in ("open", "high", "low", "close"))
    spread = bars["spread_usd"].to_numpy()
    kz = in_kill_zone(bars, settings)
    k = settings["ltf_swing_strength"]
    (hi_idx, hi_px), (lo_idx, lo_px) = swing_arrays(bars, k)
    leg_ns = pd.DatetimeIndex([lg["known"] for lg in legs]).as_unit("ns").asi8
    daily_ns = pd.DatetimeIndex(daily.index).as_unit("ns").asi8
    bias_arr, eq_arr = daily["bias"].to_numpy(), daily["equilibrium"].to_numpy(dtype=float)
    bar_ns = int(np.median(np.diff(tns))) if n > 1 else 60 * 10**9
    setup_ns = settings["setup_expiry_candles"] * TF_MINUTES[settings["leg_timeframe"]] * 60 * 10**9
    order_ns = settings["mss_order_expiry_candles"] * bar_ns
    buf, z_lo, z_hi = settings["stop_buffer"], settings["ote_zone"][0], settings["ote_zone"][1]
    want = {"long": 1, "short": -1}.get(settings["direction"], 0)

    def last_before(idx_arr, px_arr, limit):
        """Price of the latest swing whose candle index is below `limit`."""
        p = np.searchsorted(idx_arr, limit, side="left") - 1
        return px_arr[p] if p >= 0 else None

    # Legs that became known before the data starts can't be followed: skip them
    leg_i = int(np.searchsorted(leg_ns, tns[0], side="left"))
    setup, pending, trade, trades = None, None, None, []
    j = int(np.searchsorted(tns, leg_ns[leg_i], side="left")) if leg_i < len(legs) else n
    while j < n:
        tj = tns[j]
        # --- 1. New legs known by this candle's open start a setup
        while leg_i < len(legs) and leg_ns[leg_i] <= tj:
            leg = legs[leg_i]
            leg_i += 1
            if trade is not None:
                continue
            d = leg["dir"]
            if want and d != want:
                continue
            pos = np.searchsorted(daily_ns, tj, side="right") - 1
            if pos < 0:
                continue
            bias, eq = bias_arr[pos], eq_arr[pos]
            if settings["use_daily_bias"] and bias != d:
                continue
            mid = leg["extreme"] - d * (z_lo + z_hi) / 2 * leg["size"]
            if settings["use_premium_discount"] and (not np.isfinite(eq) or (d == 1 and mid >= eq)
                                                     or (d == -1 and mid <= eq)):
                continue
            setup = {**leg, "zone_edge": leg["extreme"] - d * z_lo * leg["size"], "touched": False,
                     "swept": False, "pivot": None, "pivot_idx": None, "start": tj, "bias": bias}
            pending = None

        # --- 2. Pending order: fill only inside the kill zone
        filled_now = False
        if pending is not None and trade is None and j >= pending["active_from"]:
            d, lim = pending["dir"], pending["entry"]
            fill = None
            if kz[j]:
                if d == 1 and o[j] <= lim:
                    fill = o[j]
                elif d == 1 and l[j] <= lim:
                    fill = lim
                elif d == -1 and o[j] >= lim:
                    fill = o[j]
                elif d == -1 and h[j] >= lim:
                    fill = lim
            if fill is not None:
                cost = spread[j] + commission_fn(fill) + settings["slippage"]
                trade = {**pending, "fill": fill, "fill_time": times[j], "cost": cost}
                pending, filled_now, setup = None, True, None
            elif (d == 1 and (h[j] >= pending["target"] or l[j] <= pending["stop"])) or \
                 (d == -1 and (l[j] <= pending["target"] or h[j] >= pending["stop"])):
                pending, setup = None, None          # ran to target or broke the low first
            elif tj - pending["placed_ns"] >= order_ns:
                pending, setup = None, None

        # --- 3. Open trade: stop first, target only after the fill candle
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
                trades.append(close_trade(trade, exit_px, times[j], reason))
                trade = None

        # --- 4. Setup progress, judged at this candle's close
        if setup is not None and pending is None and trade is None:
            d = setup["dir"]
            if (d == 1 and l[j] <= setup["origin"] - buf) or (d == -1 and h[j] >= setup["origin"] + buf) \
                    or (not setup["touched"] and ((d == 1 and h[j] >= setup["extreme"]) or
                                                  (d == -1 and l[j] <= setup["extreme"]))) \
                    or tj - setup["start"] >= setup_ns:
                setup = None                                  # origin broken, ran away, or too old
            else:
                if not setup["touched"] and ((d == 1 and l[j] <= setup["zone_edge"]) or
                                             (d == -1 and h[j] >= setup["zone_edge"])):
                    setup["touched"] = True
                if setup["touched"]:
                    ext = l[j] if d == 1 else h[j]
                    if setup["pivot"] is None or (d == 1 and ext < setup["pivot"]) or \
                            (d == -1 and ext > setup["pivot"]):
                        # a new low (longs) inside the zone: did it take the latest confirmed swing low?
                        # swings confirmed before this close have index < j - k
                        prior = last_before(lo_idx, lo_px, j - k) if d == 1 else last_before(hi_idx, hi_px, j - k)
                        if prior is not None and ((d == 1 and ext < prior) or (d == -1 and ext > prior)):
                            setup["swept"] = True
                        setup["pivot"], setup["pivot_idx"] = ext, j

        # --- 5. Market structure shift at this close (swings confirmed by this close count)
        if setup is not None and pending is None and trade is None and setup["touched"] \
                and setup["pivot_idx"] is not None:
            d, p_idx = setup["dir"], setup["pivot_idx"]
            if j > p_idx and (setup["swept"] or not settings["require_sweep"]):
                # the swing high (longs) that formed before the sweep low
                limit = min(p_idx, j - k + 1)
                ref_px = last_before(hi_idx, hi_px, limit) if d == 1 else last_before(lo_idx, lo_px, limit)
                if ref_px is not None and ((d == 1 and c[j] > ref_px) or (d == -1 and c[j] < ref_px)):
                    gap = None
                    for m in range(j, p_idx + 1, -1):          # newest FVG in the displacement
                        if d == 1 and l[m] > h[m - 2]:
                            gap = (h[m - 2], l[m])
                            break
                        if d == -1 and h[m] < l[m - 2]:
                            gap = (h[m], l[m - 2])
                            break
                    if gap is not None or not settings["require_displacement_fvg"]:
                        if gap is not None:
                            entry = gap[0] + settings["fvg_entry"] * (gap[1] - gap[0]) if d == 1 else \
                                gap[1] - settings["fvg_entry"] * (gap[1] - gap[0])
                        else:
                            entry = ref_px
                        stop = setup["pivot"] - d * buf
                        target = setup["extreme"] if settings["target_mode"] == "swing" else \
                            entry + d * settings["target_r"] * abs(entry - stop)
                        risk = abs(entry - stop)
                        if risk > 0 and d * (target - entry) / risk >= settings["min_rr"] and d * (entry - stop) > 0:
                            pending = {**setup, "entry": entry, "stop": stop, "target": target,
                                       "placed": times[j], "placed_ns": tj, "active_from": j + 1}
                        else:
                            setup = None                       # shift happened but the trade isn't worth it
                    # a break with no gap: keep waiting

        # --- Nothing in play: jump straight to the next leg (saves time on minute data)
        if setup is None and pending is None and trade is None:
            if leg_i >= len(legs):
                break
            j = max(j + 1, int(np.searchsorted(tns, leg_ns[leg_i], side="left")))
        else:
            j += 1

    if trade is not None:
        trades.append(close_trade(trade, c[-1], times[-1], "open at end"))
    return pd.DataFrame(trades)


def run_model(bars, mss_bars, legs, daily, settings, commission_fn):
    if settings["entry_model"] == "mss":
        return simulate_mss(mss_bars, legs, daily, settings, commission_fn)
    return simulate(bars, legs, daily, settings, commission_fn)


# ======================================================================
# Ontology tags
# ======================================================================
def session_uk(ts_utc):
    uk = ts_utc.tz_localize("UTC").tz_convert("Europe/London")
    m = uk.hour * 60 + uk.minute
    if m >= 21 * 60 and m < 23 * 60:
        return "Rollover 21:00-23:00"
    if m >= 23 * 60 or m < 7 * 60:
        return "Asia 23:00-07:00"
    if m < 12 * 60:
        return "London 07:00-12:00"
    if m < 16 * 60 + 30:
        return "London/NY overlap 12:00-16:30"
    return "Late US 16:30-21:00"


def add_tags(trades, h1, h4, settings):
    if trades.empty:
        return trades
    utc = h1["utc"]
    trades["fill_utc"] = utc.reindex(trades["fill_time"]).to_numpy()
    trades["session"] = [session_uk(pd.Timestamp(t)) for t in trades["fill_utc"]]
    # Was the fill within 30 minutes after a US release time (08:30, 10:00, 14:00 New York)?
    bar_mins = int(round(pd.Series(h1.index).diff().median() / pd.Timedelta(minutes=1)))
    ny = pd.to_datetime(trades["fill_utc"]).dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    slots = {8 * 60 + 30: "08:30 data", 10 * 60: "10:00 data", 14 * 60: "14:00 FOMC slot"}
    def release(x):
        if x.weekday() >= 5:
            return "no"
        start = x.hour * 60 + x.minute
        # the fill candle overlaps the 30 minutes after a release
        hits = [name for m, name in slots.items() if start < m + 30 and m < start + bar_mins]
        return hits[0] if hits else "no"
    trades["us_release_hour"] = [release(x) for x in ny]
    # Volatility: 4H ATR at the fill, versus its own last 100 4H bars
    a = atr(h4)
    pct = a.rolling(100).rank(pct=True)
    pos = np.searchsorted(h4["close_time"].to_numpy(), trades["fill_time"].to_numpy(), side="right") - 1
    p = pct.to_numpy()[np.clip(pos, 0, len(pct) - 1)]
    trades["volatility"] = np.where(p < 1 / 3, "low", np.where(p < 2 / 3, "normal", "high"))
    trades.loc[~np.isfinite(p), "volatility"] = "n/a"
    trades["fvg_in_ote"] = np.where(trades["fvg_in_ote"], "yes", "no")
    # Dollar over the 24 hours before the fill (signal-layer driver)
    trades["dollar_24h"] = "n/a"
    if settings["driver_tags"]:
        try:
            import signal_test as st
            yahoo = st.load_data(False)
            if "US dollar" in yahoo:
                usd = yahoo["US dollar"].dropna()
                for i, row in trades.iterrows():
                    t = pd.Timestamp(row["fill_utc"])
                    if t < usd.index[0] + pd.Timedelta(hours=24) or t > usd.index[-1]:
                        continue
                    now = usd.asof(t)
                    before = usd.asof(t - pd.Timedelta(hours=24))
                    if pd.notna(now) and pd.notna(before) and before > 0:
                        chg = (now / before - 1) * 100
                        helps = (chg < 0) if row["leg_dir"] == 1 else (chg > 0)
                        trades.at[i, "dollar_24h"] = "with the trade" if helps else "against the trade"
        except Exception as e:
            print(f"  (dollar tags skipped: {e})")
    return trades


# ======================================================================
# Report
# ======================================================================
def summary(t):
    n = len(t)
    if n == 0:
        return {"trades": 0}
    net = t["net_usd"]
    wins, losses = net[net > 0].sum(), -net[net < 0].sum()
    eq = net.cumsum()
    dd = (eq - eq.cummax()).min()
    sd = net.std(ddof=1) if n > 1 else np.nan
    return {"trades": n, "win_rate": 100 * (net > 0).mean(), "avg_r": t["r_net"].mean(),
            "total_r": t["r_net"].sum(), "net_usd": net.sum(), "avg_usd": net.mean(),
            "profit_factor": wins / losses if losses > 0 else np.inf, "max_dd_usd": dd,
            "t_stat": net.mean() / (sd / np.sqrt(n)) if n > 1 and sd > 0 else np.nan,
            "avg_cost": t["cost_usd"].mean()}


def fmt(label, s, width=34):
    if s["trades"] == 0:
        return f"  {label:<{width}} no trades"
    pf = "inf" if not np.isfinite(s["profit_factor"]) else f"{s['profit_factor']:.2f}"
    t = "  n/a" if pd.isna(s["t_stat"]) else f"{s['t_stat']:+5.1f}"
    few = "  (too few)" if s["trades"] < 30 else ""
    return (f"  {label:<{width}} {s['trades']:>5}  {s['win_rate']:>4.0f}%  {s['avg_r']:>+6.2f}R  "
            f"{s['total_r']:>+7.1f}R  ${s['net_usd']:>+8.1f}  {pf:>5}  ${s['max_dd_usd']:>7.1f}  {t}{few}")


HEADER = (f"  {'':<34} {'n':>5}  {'win':>5}  {'avg R':>7}  {'total R':>8}  {'net $/oz':>9}  "
          f"{'PF':>5}  {'max DD':>8}  {'t':>5}")


def report(trades, period, settings, symbol, say):
    split = period[len(period) // 2]
    tf = settings["mss_timeframe"] if settings["entry_model"] == "mss" else settings["entry_timeframe"]
    legs = settings["leg_timeframe"].upper()
    say(f"\nICT {settings['entry_model'].upper()} backtest on IC Markets {symbol}: {legs} legs, "
        f"entries on {tf} candles, {period[0]:%d %b %Y} to {period[-1]:%d %b %Y} ({len(period):,} candles)")
    say("Settings: " + ", ".join(f"{k}={v}" for k, v in settings.items() if k not in ("h1_bars", "ltf_bars")))
    say("Columns: n trades, win rate, average R after costs, total R, net $ per ounce, profit factor,")
    say("max drawdown ($/oz), t-stat (|t| > 2 = unlikely to be luck). R = the trade's own risk.")
    say()
    say("1. OVERALL")
    say(HEADER)
    say(fmt("All trades", summary(trades)))
    if trades.empty:
        return split
    say(fmt("First half (to " + f"{split:%b %Y})", summary(trades[trades["fill_time"] < split])))
    say(fmt("Second half", summary(trades[trades["fill_time"] >= split])))
    say(fmt("Longs", summary(trades[trades["direction"] == "long"])))
    say(fmt("Shorts", summary(trades[trades["direction"] == "short"])))
    years = max((period[-1] - period[0]).days / 365.25, 1 / 365.25)
    say(f"  {len(trades) / years:.1f} trades a year, average hold {trades['hours_held'].mean():.0f} hours, "
        f"average cost ${trades['cost_usd'].mean():.2f}/oz, average risk ${trades['risk_usd'].mean():.2f}/oz")
    say(f"  Exits: " + ", ".join(f"{k} {v}" for k, v in trades["exit_reason"].value_counts().items()))
    say(" By year (a test of an idea is only fair on years you didn't look at when forming it):")
    for year, grp in trades.groupby(trades["fill_time"].dt.year):
        say(fmt(str(year), summary(grp)))

    say()
    say("2. WHAT EXPLAINS THE RESULTS (ontology tags, whole period)")
    say("   Read these as clues, not rules: groups under 30 trades are too small, and picking")
    say("   the best group to trade would be tuning on the same data.")
    for tag, title in (("session", "UK session at entry"), ("us_release_hour", "Filled within 30 min after a US release"),
                       ("fvg_in_ote", f"{legs} fair value gap inside the OTE zone"),
                       ("volatility", "Volatility (4H ATR vs last 100 bars)"),
                       ("dollar_24h", "US dollar over the previous 24h")):
        say(f" {title}:")
        for val, grp in trades.groupby(tag):
            say(fmt(str(val), summary(grp)))
    return split


def plot_equity(trades, split, path):
    if trades.empty:
        return
    eq = trades.set_index("exit_time")["r_net"].cumsum()
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(eq.index, eq.values, color="#257de0", linewidth=2)
    ax.axhline(0, color="#c2c2c2", linewidth=1)
    ax.axvline(split, color="#878787", linestyle="--", linewidth=1)
    ax.text(split, ax.get_ylim()[1], "  second half", color="#666666", fontsize=9, va="top")
    ax.set_title(f"ICT strategy: cumulative R after costs ({len(trades)} trades)", loc="left",
                 fontsize=12, color="#191919")
    ax.set_ylabel("R", color="#666666")
    ax.grid(axis="y", color="#e7e7e7", linewidth=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#c2c2c2")
    ax.tick_params(colors="#666666")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


# ======================================================================
def run(h1, settings, symbol, contract_size, get_ltf=None):
    """get_ltf(tf) returns the 15m / 3m / 1m candles (fetched from MT5 and cached)."""
    import mt5_test as mt
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    def say(line=""):
        print(line)
        out.append(line)

    leg_tf, mss_tf, model = settings["leg_timeframe"], settings["mss_timeframe"], settings["entry_model"]
    h4, d1 = resample(h1, "4h"), resample(h1, "1D")
    leg_bars = h4 if leg_tf == "4h" else resample(h1, "1h")
    daily = daily_states(d1, settings["swing_strength"])
    legs = find_legs(leg_bars, settings)
    commission = lambda px: mt.commission_per_oz(px, settings["platform"], settings["account"], contract_size)
    if model == "ote" and settings["entry_timeframe"] == "4h":
        # Fill and manage trades on 4H candles; the spread is the widest hourly spread in the candle
        bars = h4[["open", "high", "low", "close"]].copy()
        bars["spread_usd"] = h1["spread_usd"].resample("4h", origin="start_day").max().reindex(bars.index)
        bars["utc"] = h1["utc"].resample("4h", origin="start_day").first().reindex(bars.index)
    else:
        bars = h1
    mss_bars = bars
    if model == "mss":
        if TF_MINUTES[mss_tf] >= TF_MINUTES[leg_tf]:
            raise SystemExit(f"The MSS timeframe ({mss_tf}) must be lower than the leg timeframe ({leg_tf}).")
        mss_bars = h1 if mss_tf == "1h" else get_ltf(mss_tf)
        mss_bars = mss_bars[mss_bars.index >= h1.index[0]]     # only where the 1H legs exist
    trades = run_model(bars, mss_bars, legs, daily, settings, commission)
    trades = add_tags(trades, mss_bars, h4, settings)
    print(f"Found {len(legs)} qualifying {leg_tf.upper()} legs, {len(trades)} trades.")
    period = mss_bars.index if model == "mss" else bars.index
    split = report(trades, period, settings, symbol, say)

    # How much each filter matters: the same rules with filters switched off
    say()
    say("3. HOW MUCH EACH FILTER MATTERS (same rules, same period)")
    say("   Strict filters mean fewer trades, and fewer trades are harder to judge.")
    say(HEADER)
    variants = [("Your settings", {}),
                ("No premium/discount filter", {"use_premium_discount": False}),
                ("No daily bias filter", {"use_daily_bias": False}),
                ("No filters at all", {"use_premium_discount": False, "use_daily_bias": False})]
    if model == "mss":
        variants += [("MSS: no kill zone", {"kill_zone_uk": None}),
                     ("MSS: no sweep required", {"require_sweep": False}),
                     ("MSS: no bias, PD or kill zone", {"use_premium_discount": False,
                                                        "use_daily_bias": False, "kill_zone_uk": None})]
    for name, change in variants:
        s2 = {**settings, **change}
        t2 = trades if not change else run_model(bars, mss_bars, legs, daily, s2, commission)
        say(fmt(name, summary(t2)))

    # Which entry timeframe works best: the same rules on 15m, 3m and 1m, over the same dates
    compare = [tf for tf in settings["compare_timeframes"] if TF_MINUTES[tf] < TF_MINUTES[leg_tf]]
    if model == "mss" and settings["compare_timeframes"] and len(compare) > 1 and get_ltf is not None:
        data = {tf: (h1 if tf == "1h" else get_ltf(tf)) for tf in compare}
        start = max([df.index[0] for df in data.values()] + [h1.index[0]])
        end = min(df.index[-1] for df in data.values())
        mid = start + (end - start) / 2
        say()
        say(f"4. ENTRY TIMEFRAME COMPARISON ({leg_tf.upper()} legs, MSS on each timeframe)")
        say(f"   Same rules and same dates for every row: {start:%d %b %Y} to {end:%d %b %Y}, "
            f"split at {mid:%d %b %Y}.")
        say("   History available: " + ", ".join(f"{tf} from {df.index[0]:%d %b %Y}" for tf, df in data.items()))
        say(HEADER)
        for tf in compare:
            df = data[tf]
            df = df[(df.index >= start) & (df.index <= end)]
            t3 = run_model(bars, df, legs, daily, {**settings, "mss_timeframe": tf}, commission)
            say(fmt(f"{tf} entries, all", summary(t3)))
            if not t3.empty:
                say(fmt(f"{tf} entries, first half", summary(t3[t3["fill_time"] < mid])))
                say(fmt(f"{tf} entries, second half", summary(t3[t3["fill_time"] >= mid])))
                say(f"  {'':<34} average risk ${t3['risk_usd'].mean():.2f}/oz, "
                    f"average cost ${t3['cost_usd'].mean():.2f}/oz "
                    f"({t3['cost_usd'].sum() / t3['risk_usd'].sum():.2f}R a trade)")
        say("   Pick the timeframe on the rules you set beforehand, not on whichever row looks best:")
        say("   with several rows, one of them looks best by luck.")

    if not trades.empty:
        trades.round({c: 3 for c in trades.select_dtypes("number").columns}).to_csv(
            OUT_DIR / "backtest_trades.csv", index=False)
    plot_equity(trades, split, OUT_DIR / "backtest_equity.png")
    (OUT_DIR / "backtest_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/test3_ict_mss/backtest_report.txt, results/test3_ict_mss/backtest_trades.csv, results/test3_ict_mss/backtest_equity.png")
    return trades


if __name__ == "__main__":
    import sys
    refresh = False
    for arg in (a.lower() for a in sys.argv[1:]):
        if arg in ("ote", "mss"):
            SETTINGS["entry_model"] = arg                     # py strategies/backtest.py ote
        elif arg in ("legs1h", "legs4h"):
            SETTINGS["leg_timeframe"] = arg[4:]               # py strategies/backtest.py legs4h 1h
        elif arg in ("1m", "3m", "15m"):
            SETTINGS["mss_timeframe"] = arg                   # py strategies/backtest.py 1m
        elif arg in ("1h", "4h"):
            if SETTINGS["entry_model"] == "ote" or "ote" in [a.lower() for a in sys.argv[1:]]:
                SETTINGS["entry_timeframe"] = arg             # py strategies/backtest.py ote 4h
            elif arg == "1h":
                SETTINGS["mss_timeframe"] = "1h"              # py strategies/backtest.py legs4h 1h
        elif arg == "refresh":
            refresh = True                                    # re-download minute data
    cache = {}
    def get_ltf(tf):
        if tf not in cache:
            cache[tf] = fetch_ltf(tf, SETTINGS, refresh)
        return cache[tf]
    h1, symbol, info = fetch_h1(SETTINGS)
    run(h1, SETTINGS, symbol, info.trade_contract_size, get_ltf)
