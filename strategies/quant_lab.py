"""Quant lab: can anything predict gold's next 12 hours?

Steps 1 and 2 of the quant plan, plus a simple trading test of the predictions.

  Target    y = log(price 12 hourly candles ahead) - log(price now), measured from each
            hourly close on IC Markets XAUUSD.
  Features  only things known at that close (fixed before testing):
              gold momentum       return over the last 1, 4, 12 and 24 hours
              mean reversion      z-score of price vs its 24-hour and 120-hour mean
              volatility          SD of hourly returns over the last 24 hours
              dollar (ontology)   minus EURUSD's return over the last 1 and 12 hours
              stocks (ontology)   US500's return over the last 1 and 12 hours
              session             London, London/NY overlap, late US (vs Asia)
  Test      1. Information coefficient (IC = correlation with y) of each feature, by year.
            2. Walk-forward regression: fit y = b0 + b1 x1 + ... on the past 12 months,
               predict the next month, roll forward. Every prediction is out of sample.
            3. Trade test of those predictions: every hour, go long if the prediction is
               positive and short if negative, hold 12 hours; pay the real spread,
               commission and overnight swap. Compared with simply buying every hour.
            4. Trade management: stop at 1 SD; at +1R move it to break-even and add a second
               position with its stop at the first entry.
            5. Trailing stop: stop at 1 SD, moved up 1 SD each time price gains another SD.
            6. The same exits checked on 15-minute candles, for a more exact answer.

12-hour windows overlap (each shares 11 hours with the next), which makes ordinary
t-stats far too big. Every t-stat here is corrected for that (Newey-West, 12 lags).

It only READS price data from MT5. It never places a trade.

Run (MT5 open on your demo account):
    py strategies/quant_lab.py            gold, with dollar and US500 features
    py strategies/quant_lab.py refresh    re-download the hourly data (cached for a day)
"""

import sys
import time

import numpy as np
import pandas as pd

import backtest as bt

OUT_DIR = bt.HERE / "results" / "explorations"   # this test's reports and trade lists

SETTINGS = {
    "horizon": 12,                    # hours ahead to predict, and hours to hold each trade
    "train_months": 12,               # walk-forward training window
    "min_train_rows": 2000,
    "z_windows": (24, 120),           # hours for the mean-reversion z-scores
    "vol_window": 24,
    "trade_threshold_costs": 2.0,     # filtered variant: trade only if |predicted move| > this x cost
    "stops_sd": (1.0, 2.0),           # stop variants, in SDs of the 12-hour move
    "pyramid_stop_sd": 1.0,           # trade management test: first stop, in SDs of the 12-hour move
    "pyramid_trigger_r": 1.0,         # at this many R in profit: stop to break-even, add a second position
    "trail_step_sd": 1.0,             # trailing stop: each +1 SD in profit moves the stop up 1 SD
    "platform": "mt5",                # commission: "mt5" or "tradingview"
    "account": "raw",
    "h1_bars": 100000,
    "zero_spread_fill": 0.05,
}

FEATURES = ["ret_1h", "ret_4h", "ret_12h", "ret_24h", "z_24h", "z_120h", "vol_24h",
            "usd_ret_1h", "usd_ret_12h", "spx_ret_1h", "spx_ret_12h",
            "sess_london", "sess_overlap", "sess_late_us"]
DRIVER_FEATURES = {"usd": ["usd_ret_1h", "usd_ret_12h"], "spx": ["spx_ret_1h", "spx_ret_12h"]}
SYMBOLS = {"eurusd": ["EURUSD", "EURUSD.a", "EURUSD+"],
           "us500": ["US500", "SPX500", "US500.cash", "SP500", "US500.a"]}


# ======================================================================
# Data
# ======================================================================
def fetch_hourly(name, settings, refresh=False):
    """Hourly candles for gold or another MT5 symbol (server time), cached for a day."""
    cache = bt.HERE / "data" / f"mt5_{name}_1h.pkl"
    if cache.exists() and not refresh and time.time() - cache.stat().st_mtime < 86400:
        df = pd.read_pickle(cache)
        print(f"Using cached {name} hourly candles ({len(df):,})")
        return df
    import mt5_test as mt
    mt.connect()
    try:
        if name == "gold":
            symbol, info = mt.find_gold()
        else:
            for symbol in SYMBOLS[name]:
                if mt.mt5.symbol_info(symbol) is not None:
                    break
            else:
                print(f"  {name}: not found in MT5 (tried {', '.join(SYMBOLS[name])}); its features are skipped")
                return None
            mt.mt5.symbol_select(symbol, True)
            info = mt.mt5.symbol_info(symbol)
        rates = None
        for count in (settings["h1_bars"], 60000, 40000, 20000):
            if count > settings["h1_bars"]:
                continue
            rates = mt.mt5.copy_rates_from_pos(symbol, mt.mt5.TIMEFRAME_H1, 0, count)
            if rates is not None and len(rates):
                break
    finally:
        mt.mt5.shutdown()
    if rates is None or not len(rates):
        print(f"  {name}: MT5 returned no hourly history")
        return None
    df = pd.DataFrame(rates)
    df.index = pd.to_datetime(df["time"], unit="s")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["spread_usd"] = df["spread"] * info.point
    df["utc"] = mt.server_to_utc(df.index)
    df = bt.clean_history(df[["open", "high", "low", "close", "spread_usd", "utc"]], 60, settings, f"{name} 1h")
    cache.parent.mkdir(exist_ok=True)
    df.to_pickle(cache)
    print(f"  {name} 1h: {len(df):,} candles, {df.index[0]:%d %b %Y} to {df.index[-1]:%d %b %Y}")
    return df


def build_features(gold, drivers, s):
    """One row per hourly close. Every feature uses only data up to that close."""
    h = s["horizon"]
    df = pd.DataFrame(index=gold.index)
    lp = np.log(gold["close"])
    r1 = lp.diff()
    for n in (1, 4, 12, 24):
        df[f"ret_{n}h"] = lp - lp.shift(n)
    for w in s["z_windows"]:
        m, sd = gold["close"].rolling(w).mean(), gold["close"].rolling(w).std()
        df[f"z_{w}h"] = (gold["close"] - m) / sd
    df["vol_24h"] = r1.rolling(s["vol_window"]).std()
    for key, other in drivers.items():
        if other is None:
            continue
        olp = np.log(other["close"]).reindex(gold.index).ffill(limit=2)
        sign = -1.0 if key == "usd" else 1.0          # EURUSD up = dollar down
        df[f"{key}_ret_1h"] = sign * (olp - olp.shift(1))
        df[f"{key}_ret_12h"] = sign * (olp - olp.shift(12))
    uk = pd.DatetimeIndex(gold["utc"]).tz_localize("UTC").tz_convert("Europe/London")
    hour = np.asarray(uk.hour)
    df["sess_london"] = ((hour >= 7) & (hour < 12)).astype(float)
    df["sess_overlap"] = ((hour >= 12) & (hour < 16)).astype(float)
    df["sess_late_us"] = ((hour >= 16) & (hour < 21)).astype(float)
    # target: the next 12 candles' log return (not known until 12 hours later)
    df["y"] = lp.shift(-h) - lp
    df["close"] = gold["close"]
    df["sd12_usd"] = df["vol_24h"] * np.sqrt(h) * gold["close"]   # 1 SD of a 12-hour move, in $
    return df


# ======================================================================
# Statistics
# ======================================================================
def nw_t(x, lags):
    """t-stat of the mean of x, corrected for overlapping windows (Newey-West)."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 3 * (lags + 1):
        return np.nan
    e = x - x.mean()
    s = (e @ e) / n
    for lag in range(1, lags + 1):
        s += 2 * (1 - lag / (lags + 1)) * (e[lag:] @ e[:-lag]) / n
    return x.mean() / np.sqrt(s / n) if s > 0 else np.nan


def ic(x, y):
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 50 or np.std(x[ok]) == 0:
        return np.nan, 0
    return float(np.corrcoef(x[ok], y[ok])[0, 1]), int(ok.sum())


def ic_t(r, n, h):
    """Rough t-stat for an IC from overlapping data: about n / h independent observations."""
    return r * np.sqrt(max(n / h - 2, 1)) / np.sqrt(max(1 - r * r, 1e-9))


# ======================================================================
# Walk-forward regression
# ======================================================================
def walk_forward(df, feats, s):
    """Fit on the past train_months, predict the next calendar month, roll on. The last
    `horizon` rows of each training window are dropped, because their targets reach into
    the month being predicted."""
    h = s["horizon"]
    data = df.dropna(subset=feats + ["y"]).copy()
    months = data.index.to_period("M").unique()
    preds = pd.Series(np.nan, index=df.index)
    betas = []
    X_all = data[feats].to_numpy()
    y_all = data["y"].to_numpy()
    month_of = data.index.to_period("M")
    for m in months[s["train_months"]:]:
        train = (month_of >= m - s["train_months"]) & (month_of < m)
        idx = np.flatnonzero(train)[:-h] if train.sum() > h else np.array([], int)
        if len(idx) < s["min_train_rows"]:
            continue
        X, y = X_all[idx], y_all[idx]
        mu, sd = X.mean(0), X.std(0)
        sd[sd == 0] = 1.0
        Z = np.column_stack([np.ones(len(idx)), (X - mu) / sd])
        b, *_ = np.linalg.lstsq(Z, y, rcond=None)
        betas.append(pd.Series(b[1:], index=feats, name=str(m)))
        # predict every hour of month m (including hours whose target isn't known yet)
        test = df.index.to_period("M") == m
        Xt = df.loc[test, feats].to_numpy()
        ok = np.isfinite(Xt).all(1)
        p = np.full(test.sum(), np.nan)
        p[ok] = np.column_stack([np.ones(ok.sum()), (Xt[ok] - mu) / sd]) @ b
        preds[test] = p
    return preds, pd.DataFrame(betas)


# ======================================================================
# Trade test
# ======================================================================
def trades_from(df, gold, direction, s, commission_fn, swap_info=None, stop_sd=None):
    """Every hour with a non-zero direction opens a trade at that close and closes it 12
    candles later (or at a stop k SDs away, checked on each hourly high/low; a gap through
    the stop exits at the open). Returns one row per trade, in $ per ounce."""
    h = s["horizon"]
    o, hi, lo, c = (gold[x].to_numpy() for x in ("open", "high", "low", "close"))
    spread = gold["spread_usd"].to_numpy()
    n = len(gold)
    d = np.asarray(direction, dtype=float)
    entry_i = np.flatnonzero((d != 0) & np.isfinite(d) & (np.arange(n) + h < n))
    dd = d[entry_i]
    entry = c[entry_i]
    exit_px = c[entry_i + h].copy()
    exit_i = entry_i + h
    reason = np.full(len(entry_i), "time", dtype=object)
    if stop_sd is not None:
        sd12 = df["sd12_usd"].to_numpy()[entry_i]
        stop = entry - dd * stop_sd * sd12
        from numpy.lib.stride_tricks import sliding_window_view
        win_lo = sliding_window_view(lo, h)[entry_i + 1]       # candles entry+1 .. entry+h
        win_hi = sliding_window_view(hi, h)[entry_i + 1]
        win_o = sliding_window_view(o, h)[entry_i + 1]
        hit = np.where(dd[:, None] > 0, win_lo <= stop[:, None], win_hi >= stop[:, None])
        hit &= np.isfinite(stop)[:, None]
        any_hit = hit.any(1)
        first = hit.argmax(1)
        rows = np.flatnonzero(any_hit)
        op = win_o[rows, first[rows]]
        st = stop[rows]
        exit_px[rows] = np.where(dd[rows] > 0, np.minimum(op, st), np.maximum(op, st))
        exit_i[rows] = entry_i[rows] + 1 + first[rows]
        reason[rows] = "stop"
    gross = dd * (exit_px - entry)
    cost = spread[np.minimum(entry_i + 1, n - 1)] + np.array([commission_fn(p) for p in entry])
    swap = np.zeros(len(entry_i))
    if swap_info is not None:
        swap = swap_cost(gold.index[entry_i] + pd.Timedelta(hours=1), gold.index[exit_i] + pd.Timedelta(hours=1),
                         dd, entry, swap_info)
    t = pd.DataFrame({"time": gold.index[entry_i], "direction": dd, "entry": entry, "exit": exit_px,
                      "exit_reason": reason, "gross_usd": gross, "cost_usd": cost, "swap_usd": swap,
                      "sd12_usd": df["sd12_usd"].to_numpy()[entry_i]})
    t["net_usd"] = t["gross_usd"] - t["cost_usd"] + t["swap_usd"]
    t["net_sd"] = t["net_usd"] / t["sd12_usd"]
    return t


def trades_pyramid(df, gold, direction, s, commission_fn, swap_info=None):
    """Stop at k SD. When price reaches +trigger R, move the stop to break-even and add a
    second, equal position whose stop is the first entry (so both share one stop). Both
    close at the 12-hour time exit or at that stop. Worst case inside a candle: an adverse
    stop counts before the trigger, and if a candle reaches the trigger and also comes
    back to the entry, the add happens and is then stopped out."""
    h = s["horizon"]
    o, hi, lo, c = (gold[x].to_numpy() for x in ("open", "high", "low", "close"))
    spread = gold["spread_usd"].to_numpy()
    sd12_all = df["sd12_usd"].to_numpy()
    n = len(gold)
    d_all = np.asarray(direction, dtype=float)
    idx = np.flatnonzero((d_all != 0) & np.isfinite(d_all) & np.isfinite(sd12_all) & (np.arange(n) + h < n))
    k, trig = s["pyramid_stop_sd"], s["pyramid_trigger_r"]
    rec = []
    for i in idx:
        d, entry, sd = d_all[i], c[i], sd12_all[i]
        stop1, trigger = entry - d * k * sd, entry + d * trig * k * sd
        added, fill2, add_j, exit_px, exit_j, why = False, np.nan, -1, None, i + h, "time"
        for j in range(i + 1, i + h + 1):
            O, H, L = o[j], hi[j], lo[j]
            if not added:
                if (d > 0 and L <= stop1) or (d < 0 and H >= stop1):
                    exit_px, exit_j, why = (min(O, stop1) if d > 0 else max(O, stop1)), j, "stop"
                    break
                if (d > 0 and H >= trigger) or (d < 0 and L <= trigger):
                    added, add_j = True, j
                    fill2 = max(O, trigger) if d > 0 else min(O, trigger)
                    if (d > 0 and L <= entry) or (d < 0 and H >= entry):
                        exit_px, exit_j, why = entry, j, "break-even (same candle)"
                        break
            else:
                if (d > 0 and L <= entry) or (d < 0 and H >= entry):
                    exit_px, exit_j, why = (min(O, entry) if d > 0 else max(O, entry)), j, "break-even"
                    break
        if exit_px is None:
            exit_px = c[i + h]
        p1 = d * (exit_px - entry)
        p2 = d * (exit_px - fill2) if added else 0.0
        c1 = spread[i + 1] + commission_fn(entry)
        c2 = (spread[add_j] + commission_fn(fill2)) if added else 0.0
        rec.append((gold.index[i], d, entry, sd, added, fill2, gold.index[add_j] if added else pd.NaT,
                    gold.index[exit_j], exit_px, why, p1, p2, c1 + c2))
    t = pd.DataFrame(rec, columns=["time", "direction", "entry", "sd12_usd", "added", "fill2", "add_time",
                                   "exit_time", "exit", "exit_reason", "pnl1_usd", "pnl2_usd", "cost_usd"])
    if t.empty:
        return t
    swap = np.zeros(len(t))
    if swap_info is not None:
        hr = pd.Timedelta(hours=1)
        swap = swap_cost(t["time"] + hr, t["exit_time"] + hr, t["direction"].to_numpy(), t["entry"].to_numpy(), swap_info)
        a = t["added"].to_numpy()
        if a.any():
            swap[a] += swap_cost(t.loc[a, "add_time"] + hr, t.loc[a, "exit_time"] + hr,
                                 t.loc[a, "direction"].to_numpy(), t.loc[a, "fill2"].to_numpy(), swap_info)
    t["swap_usd"] = swap
    t["gross_usd"] = t["pnl1_usd"] + t["pnl2_usd"]
    t["net_usd"] = t["gross_usd"] - t["cost_usd"] + t["swap_usd"]
    t["net_sd"] = t["net_usd"] / t["sd12_usd"]
    return t


def trades_trail(df, gold, direction, s, commission_fn, swap_info=None):
    """Stop starts k SD away. Each time price reaches another full step (in SD) in the
    trade's favour, the stop moves up one step: +1 SD -> break-even, +2 SD -> +1 SD, ...
    Exit at the stop or after 12 hours. Worst case inside a candle: the current stop is
    checked first, and if a candle reaches a new step and also falls back to the new
    stop, the trade is counted as stopped."""
    h = s["horizon"]
    o, hi, lo, c = (gold[x].to_numpy() for x in ("open", "high", "low", "close"))
    spread = gold["spread_usd"].to_numpy()
    sd12_all = df["sd12_usd"].to_numpy()
    n = len(gold)
    d_all = np.asarray(direction, dtype=float)
    idx = np.flatnonzero((d_all != 0) & np.isfinite(d_all) & np.isfinite(sd12_all) & (np.arange(n) + h < n))
    k, step = s["pyramid_stop_sd"], s["trail_step_sd"]
    rec = []
    for i in idx:
        d, entry, sd = d_all[i], c[i], sd12_all[i]
        stop, level = entry - d * k * sd, 0
        exit_px, exit_j, why = None, i + h, "time"
        for j in range(i + 1, i + h + 1):
            O, H, L = o[j], hi[j], lo[j]
            if (d > 0 and L <= stop) or (d < 0 and H >= stop):
                exit_px, exit_j = (min(O, stop) if d > 0 else max(O, stop)), j
                why = "stop" if level == 0 else ("break-even" if level == 1 else "trailing stop")
                break
            best = (H - entry) if d > 0 else (entry - L)
            steps = int(np.floor(best / (step * sd)))
            if steps > level:
                level = steps
                stop = entry + d * (level - 1) * step * sd
                if (d > 0 and L <= stop) or (d < 0 and H >= stop):
                    exit_px, exit_j, why = stop, j, "trailed, same candle"
                    break
        if exit_px is None:
            exit_px = c[i + h]
        rec.append((gold.index[i], d, entry, sd, level, gold.index[exit_j], exit_px, why,
                    d * (exit_px - entry), spread[i + 1] + commission_fn(entry)))
    t = pd.DataFrame(rec, columns=["time", "direction", "entry", "sd12_usd", "max_level", "exit_time", "exit",
                                   "exit_reason", "gross_usd", "cost_usd"])
    if t.empty:
        return t
    swap = np.zeros(len(t))
    if swap_info is not None:
        hr = pd.Timedelta(hours=1)
        swap = swap_cost(t["time"] + hr, t["exit_time"] + hr, t["direction"].to_numpy(), t["entry"].to_numpy(), swap_info)
    t["swap_usd"] = swap
    t["net_usd"] = t["gross_usd"] - t["cost_usd"] + t["swap_usd"]
    t["net_sd"] = t["net_usd"] / t["sd12_usd"]
    return t


def manage_fine(df, gold, fine, direction, s, commission_fn, swap_info=None, mode="trail", worst=True):
    """Hourly signals and entries, but every exit rule checked on 15-minute candles for the
    12 hours after entry. mode: "plain" (fixed stop), "trail" (trailing stop) or "pyramid"
    (break-even + add at +1R). worst=True scores a 15-minute candle that both reaches a new
    level and touches the new stop as stopped; worst=False assumes it did not."""
    h = s["horizon"]
    k, step, trig = s["pyramid_stop_sd"], s["trail_step_sd"], s["pyramid_trigger_r"]
    fo, fh, fl, fc = (fine[x].to_numpy() for x in ("open", "high", "low", "close"))
    fspread = fine["spread_usd"].to_numpy()
    ft = fine.index
    c = gold["close"].to_numpy()
    spread = gold["spread_usd"].to_numpy()
    sd12_all = df["sd12_usd"].to_numpy()
    n = len(gold)
    d_all = np.asarray(direction, dtype=float)
    hr = pd.Timedelta(hours=1)
    ok = (d_all != 0) & np.isfinite(d_all) & np.isfinite(sd12_all) & (np.arange(n) + h < n) & (gold.index + hr >= ft[0])
    idx = np.flatnonzero(ok)
    starts = ft.searchsorted(gold.index[idx] + hr, side="left")
    ends = ft.searchsorted(gold.index[idx] + hr + pd.Timedelta(hours=h), side="left")
    rec = []
    for i, st, en in zip(idx, starts, ends):
        if en <= st:
            continue
        d, entry, sd = d_all[i], c[i], sd12_all[i]
        stop, level, added, fill2, add_j = entry - d * k * sd, 0, False, np.nan, -1
        trigger = entry + d * trig * k * sd
        exit_px, exit_j, why = None, en - 1, "time"
        for j in range(st, en):
            O, H, L = fo[j], fh[j], fl[j]
            if (d > 0 and L <= stop) or (d < 0 and H >= stop):
                exit_px, exit_j = (min(O, stop) if d > 0 else max(O, stop)), j
                why = "stop" if (level == 0 and not added) else "break-even or trailed"
                break
            if mode == "trail":
                best = (H - entry) if d > 0 else (entry - L)
                steps = int(np.floor(best / (step * sd)))
                if steps > level:
                    level, stop = steps, entry + d * (steps - 1) * step * sd
                    if worst and ((d > 0 and L <= stop) or (d < 0 and H >= stop)):
                        exit_px, exit_j, why = stop, j, "same 15-min candle"
                        break
            elif mode == "pyramid" and not added:
                if (d > 0 and H >= trigger) or (d < 0 and L <= trigger):
                    added, add_j, stop = True, j, entry
                    fill2 = max(O, trigger) if d > 0 else min(O, trigger)
                    if worst and ((d > 0 and L <= entry) or (d < 0 and H >= entry)):
                        exit_px, exit_j, why = entry, j, "same 15-min candle"
                        break
        if exit_px is None:
            exit_px = fc[en - 1]
        p = d * (exit_px - entry) + (d * (exit_px - fill2) if added else 0.0)
        cost = spread[i + 1] + commission_fn(entry) + ((fspread[add_j] + commission_fn(fill2)) if added else 0.0)
        rec.append((gold.index[i], d, entry, sd, added, fill2, ft[add_j] if added else pd.NaT, ft[exit_j],
                    exit_px, why, p, cost))
    t = pd.DataFrame(rec, columns=["time", "direction", "entry", "sd12_usd", "added", "fill2", "add_time",
                                   "exit_time", "exit", "exit_reason", "gross_usd", "cost_usd"])
    if t.empty:
        return t
    swap = np.zeros(len(t))
    if swap_info is not None:
        q = pd.Timedelta(minutes=15)
        swap = swap_cost(t["time"] + hr, t["exit_time"] + q, t["direction"].to_numpy(), t["entry"].to_numpy(), swap_info)
        a = t["added"].to_numpy()
        if a.any():
            swap[a] += swap_cost(t.loc[a, "add_time"] + q, t.loc[a, "exit_time"] + q,
                                 t.loc[a, "direction"].to_numpy(), t.loc[a, "fill2"].to_numpy(), swap_info)
    t["swap_usd"] = swap
    t["net_usd"] = t["gross_usd"] - t["cost_usd"] + t["swap_usd"]
    t["net_sd"] = t["net_usd"] / t["sd12_usd"]
    return t


def swap_cost(start, end, direction, price, info):
    """Overnight swap ($/oz, negative = paid) for positions held from start to end (server
    time). Rollover at server midnight, Monday to Friday nights, triple on one night."""
    import ote_scalper as sc
    long_ = sc.swap_per_oz(info, 1.0, 1)
    short_ = sc.swap_per_oz(info, 1.0, -1)
    if long_ is None or short_ is None:
        return np.zeros(len(start))
    if getattr(info, "swap_mode", None) in (5, 6):          # % rates scale with price
        per = np.where(direction > 0, sc.swap_per_oz(info, 1.0, 1), sc.swap_per_oz(info, 1.0, -1)) * price
    else:
        per = np.where(direction > 0, long_, short_)
    triple_py = (getattr(info, "swap_rollover3days", 3) - 1) % 7
    start, end = pd.DatetimeIndex(start), pd.DatetimeIndex(end)
    nights = np.zeros(len(start))
    base = start.normalize()
    for k in range(1, 5):
        day = base + pd.Timedelta(days=k)
        crossed = np.asarray(day <= end)
        wd = np.asarray((day - pd.Timedelta(days=1)).weekday)
        nights += crossed * np.where(wd <= 4, np.where(wd == triple_py, 3, 1), 0)
    return per * nights


def tsum(t, h):
    if t is None or len(t) == 0:
        return dict(n=0)
    x = t["net_usd"].to_numpy()
    return dict(n=len(t), win=(x > 0).mean(), avg=x.mean(), avg_sd=t["net_sd"].mean(),
                total=x.sum(), t=nw_t(x, h))


THEAD = f"  {'':<44}{'trades':>8}{'win':>6}{'avg $/oz':>10}{'avg SD':>9}{'total $/oz':>12}{'t':>7}"


def tfmt(name, r):
    if r.get("n", 0) == 0:
        return f"  {name:<44}{'no trades':>8}"
    flag = "  (too few)" if r["n"] < 300 else ""
    return (f"  {name:<44}{r['n']:>8}{r['win']:>6.0%}{r['avg']:>+10.2f}{r['avg_sd']:>+9.3f}"
            f"{r['total']:>+12.0f}{r['t']:>+7.1f}{flag}")


# ======================================================================
# Report
# ======================================================================
def run(gold, drivers, s, contract_size=100.0, swap_info=None, symbol="XAUUSD", fine=None):
    import mt5_test as mt
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    def say(line=""):
        print(line)
        out.append(line)

    h = s["horizon"]
    df = build_features(gold, drivers, s)
    feats = [f for f in FEATURES if f in df.columns and df[f].notna().sum() > 1000]
    missing = [f for f in FEATURES if f not in feats]
    commission = lambda px: mt.commission_per_oz(px, s["platform"], s["account"], contract_size)

    say(f"\nQUANT LAB: predicting IC Markets {symbol}'s next {h} hourly candles, "
        f"{df.index[0]:%d %b %Y} to {df.index[-1]:%d %b %Y} ({len(df):,} hours)")
    say(f"Features ({len(feats)}): {', '.join(feats)}")
    if missing:
        say(f"Not available, skipped: {', '.join(missing)}")
    say(f"Walk-forward: {s['train_months']}-month training window, refitted monthly, last {h} training rows "
        "dropped so no target overlaps the month being predicted.")
    say(f"t-stats are corrected for overlapping {h}-hour windows (|t| > 2 = unlikely to be luck).")

    say()
    say("0. THE SIZE OF WHAT WE'RE PREDICTING")
    say(f"  {'year':<8}{'hours':>8}{'1h SD $':>10}{'12h SD $':>10}{'avg 12h $':>11}{'cost / 12h SD':>15}")
    move = df["close"].shift(-h) - df["close"]
    for y, g in df.groupby(df.index.year):
        sd12 = move.loc[g.index].std()
        cst = np.mean([commission(p) for p in g["close"].iloc[::200]]) + gold["spread_usd"].loc[g.index].median()
        say(f"  {y:<8}{len(g):>8}{g['close'].diff().std():>10.2f}{sd12:>10.2f}"
            f"{move.loc[g.index].mean():>+11.2f}{cst / sd12:>15.3f}")

    say()
    say("1. WHAT EACH FEATURE SAYS ABOUT THE NEXT 12 HOURS (IC = correlation, by year)")
    say("   A useful signal has an IC of a few hundredths with the SAME sign nearly every year.")
    years = sorted(df.index.year.unique())
    say(f"  {'feature':<14}" + "".join(f"{y:>7}" for y in years) + f"{'all':>8}{'t':>7}{'same sign':>11}")
    ic_rows = []
    yv = df["y"].to_numpy()
    for f in feats:
        x = df[f].to_numpy()
        r_all, n_all = ic(x, yv)
        per = []
        for y in years:
            m = np.asarray(df.index.year == y)
            per.append(ic(x[m], yv[m])[0])
        same = sum(1 for p in per if np.isfinite(p) and np.sign(p) == np.sign(r_all))
        ic_rows.append(dict(feature=f, **{str(y): p for y, p in zip(years, per)}, all=r_all,
                            t=ic_t(r_all, n_all, h), same_sign=f"{same}/{sum(np.isfinite(per))}"))
        say(f"  {f:<14}" + "".join(f"{p:>+7.3f}" if np.isfinite(p) else f"{'':>7}" for p in per)
            + f"{r_all:>+8.3f}{ic_t(r_all, n_all, h):>+7.1f}{same:>6}/{sum(np.isfinite(per))}")
    pd.DataFrame(ic_rows).round(4).to_csv(OUT_DIR / "quant_ic_by_year.csv", index=False)
    say(f"   With {len(feats)} features, about one would show |t| > 2 by luck alone.")

    say()
    say("2. WALK-FORWARD REGRESSION (every prediction made on data the model had not seen)")
    preds, betas = walk_forward(df, feats, s)
    df["pred"] = preds
    ok = df["pred"].notna() & df["y"].notna()
    r_oos, n_oos = ic(df.loc[ok, "pred"].to_numpy(), df.loc[ok, "y"].to_numpy())
    hit = (np.sign(df.loc[ok, "pred"]) == np.sign(df.loc[ok, "y"])).mean()
    sse = ((df.loc[ok, "y"] - df.loc[ok, "pred"]) ** 2).sum()
    sst = (df.loc[ok, "y"] ** 2).sum()
    say(f"  Out-of-sample IC {r_oos:+.3f} (t {ic_t(r_oos, n_oos, h):+.1f}), direction right {hit:.1%} of hours, "
        f"R-squared vs predicting zero {1 - sse / sst:+.4f}, {n_oos:,} hours")
    say(f"  {'year':<8}{'hours':>8}{'IC':>8}{'right':>8}")
    for y, g in df[ok].groupby(df[ok].index.year):
        r, n = ic(g["pred"].to_numpy(), g["y"].to_numpy())
        say(f"  {y:<8}{n:>8}{r:>+8.3f}{(np.sign(g['pred']) == np.sign(g['y'])).mean():>8.1%}")
    if len(betas):
        say("  What the model leaned on (average standardised coefficient, and share of months it was positive):")
        for f in feats:
            say(f"    {f:<14}{betas[f].mean() * 1e4:>+8.2f} bp per SD   positive in {(betas[f] > 0).mean():.0%} of months")

    say()
    say("3. TRADE TEST (out-of-sample predictions only; $ per ounce; every trade pays spread + commission"
        + (" + swap" if swap_info is not None else "") + ")")
    say("   Every hour: long if the prediction is positive, short if negative, hold 12 hours.")
    say("   'avg SD' = profit per trade in units of the 12-hour SD at entry (your risk unit).")
    say(THEAD)
    sign = np.sign(df["pred"].to_numpy())
    sign[~np.isfinite(sign)] = 0
    first_pred = df["pred"].first_valid_index()
    base_dir = np.where(df.index >= first_pred, 1.0, 0.0) if first_pred is not None else np.zeros(len(df))
    t_main = trades_from(df, gold, sign, s, commission, swap_info)
    rows = [("Model, every hour (your plan)", t_main)]
    for k in s["stops_sd"]:
        rows.append((f"Model, every hour, stop at {k:g} SD", trades_from(df, gold, sign, s, commission, swap_info, stop_sd=k)))
    cost_est = np.array([commission(p) for p in df["close"]]) + gold["spread_usd"].to_numpy()
    pred_usd = df["pred"].to_numpy() * df["close"].to_numpy()
    strong = np.where(np.abs(pred_usd) > s["trade_threshold_costs"] * cost_est, sign, 0)
    rows.append((f"Model, only when predicted move > {s['trade_threshold_costs']:g}x cost", trades_from(df, gold, strong, s, commission, swap_info)))
    rows.append(("Always long, every hour (gold's trend)", trades_from(df, gold, base_dir, s, commission, swap_info)))
    gross_main = t_main.assign(net_usd=t_main["gross_usd"], net_sd=t_main["gross_usd"] / t_main["sd12_usd"])
    rows.insert(1, ("Model, every hour, before any costs", gross_main))
    for name, t in rows:
        say(tfmt(name, tsum(t, h)))
    longs, shorts = t_main[t_main["direction"] > 0], t_main[t_main["direction"] < 0]
    say(tfmt("  of which longs", tsum(longs, h)))
    say(tfmt("  of which shorts", tsum(shorts, h)))
    say("   The model only beats gold's trend if its row is clearly above 'Always long'.")
    say(" By year (model, every hour):")
    for y, g in t_main.groupby(t_main["time"].dt.year):
        say(tfmt(str(y), tsum(g, h)))

    say()
    k, trig = s["pyramid_stop_sd"], s["pyramid_trigger_r"]
    say(f"4. TRADE MANAGEMENT: stop at {k:g} SD; at +{trig:g}R move it to break-even and add a second")
    say("   position with its stop at the first entry. Both close after 12 hours or at that stop.")
    say("   'avg SD' counts both positions together, in units of one position's risk (1 SD).")
    say(THEAD)
    rng = np.random.default_rng(12)
    coin = np.where(df.index >= first_pred, rng.choice([-1.0, 1.0], len(df)), 0.0) if first_pred is not None else np.zeros(len(df))
    pyr_rows = [("Model direction, managed", trades_pyramid(df, gold, sign, s, commission, swap_info)),
                (f"Model direction, plain {k:g} SD stop (no add)", trades_from(df, gold, sign, s, commission, swap_info, stop_sd=k)),
                ("Coin-flip direction, managed", trades_pyramid(df, gold, coin, s, commission, swap_info)),
                ("Always long, managed", trades_pyramid(df, gold, base_dir, s, commission, swap_info))]
    for name, t in pyr_rows:
        say(tfmt(name, tsum(t, h)))
    tp = pyr_rows[0][1]
    if not tp.empty:
        gross = tp.assign(net_usd=tp["gross_usd"], net_sd=tp["gross_usd"] / tp["sd12_usd"])
        say(tfmt("Model direction, managed, before any costs", tsum(gross, h)))
        say(f"   Second position added on {tp['added'].mean():.0%} of trades. How managed trades ended:")
        for why, g in tp.groupby("exit_reason"):
            say(f"     {why:<26}{len(g) / len(tp):>6.0%} of trades, average {g['net_sd'].mean():+.2f} SD")
        say("   If the coin-flip row is as good as the model's, the management, not the forecast,")
        say("   is doing the work. On prices with no edge, no stop or add rule makes money on average.")
        tp.round({c: 4 for c in tp.select_dtypes("number").columns}).to_csv(OUT_DIR / "quant_managed_trades.csv", index=False)

    say()
    step = s["trail_step_sd"]
    say(f"5. TRAILING STOP: stop at {k:g} SD; each time price gains another {step:g} SD, the stop moves up")
    say(f"   {step:g} SD (+1 SD -> break-even, +2 SD -> +1 SD, ...). Otherwise exit after 12 hours.")
    say(THEAD)
    tr_rows = [("Model direction, trailing stop", trades_trail(df, gold, sign, s, commission, swap_info)),
               (f"Model direction, plain {k:g} SD stop (no trailing)", trades_from(df, gold, sign, s, commission, swap_info, stop_sd=k)),
               ("Coin-flip direction, trailing stop", trades_trail(df, gold, coin, s, commission, swap_info)),
               ("Always long, trailing stop", trades_trail(df, gold, base_dir, s, commission, swap_info))]
    for name, t in tr_rows:
        say(tfmt(name, tsum(t, h)))
    tt = tr_rows[0][1]
    if not tt.empty:
        gross = tt.assign(net_usd=tt["gross_usd"], net_sd=tt["gross_usd"] / tt["sd12_usd"])
        say(tfmt("Model direction, trailing stop, before any costs", tsum(gross, h)))
        say("   How trailing-stop trades ended:")
        for why, g in tt.groupby("exit_reason"):
            say(f"     {why:<26}{len(g) / len(tt):>6.0%} of trades, average {g['net_sd'].mean():+.2f} SD")
        say(f"   Furthest a trade got: +1 SD or more on {(tt['max_level'] >= 1).mean():.0%}, "
            f"+2 SD or more on {(tt['max_level'] >= 2).mean():.0%}, +3 SD or more on {(tt['max_level'] >= 3).mean():.0%}.")
        tt.round({c: 4 for c in tt.select_dtypes("number").columns}).to_csv(OUT_DIR / "quant_trailing_trades.csv", index=False)

    if fine is not None and len(fine):
        say()
        f0 = max(fine.index[0], first_pred) if first_pred is not None else fine.index[0]
        say(f"6. THE SAME EXITS CHECKED ON 15-MINUTE CANDLES ({f0:%b %Y} on; same hourly signals and entries)")
        say("   A 15-minute candle that both reaches a new level and touches the new stop is scored both")
        say("   ways; the truth lies between the two rows.")
        say(THEAD)
        late = lambda t: t[t["time"] >= f0] if len(t) else t
        fine_rows = [
            (f"Plain {k:g} SD stop, hourly candles", late(trades_from(df, gold, sign, s, commission, swap_info, stop_sd=k))),
            (f"Plain {k:g} SD stop, 15-min candles", manage_fine(df, gold, fine, sign, s, commission, swap_info, "plain")),
            ("Trailing stop, 15-min, worst case", manage_fine(df, gold, fine, sign, s, commission, swap_info, "trail", True)),
            ("Trailing stop, 15-min, best case", manage_fine(df, gold, fine, sign, s, commission, swap_info, "trail", False)),
            ("Break-even + add, 15-min, worst case", manage_fine(df, gold, fine, sign, s, commission, swap_info, "pyramid", True)),
            ("Break-even + add, 15-min, best case", manage_fine(df, gold, fine, sign, s, commission, swap_info, "pyramid", False)),
            ("Coin flip, trailing stop, 15-min, best case", manage_fine(df, gold, fine, coin, s, commission, swap_info, "trail", False)),
        ]
        for name, t in fine_rows:
            say(tfmt(name, tsum(t, h)))
        for name, t in fine_rows[2:6:2]:
            if len(t):
                say(f"   {name.split(',')[0]}: same-candle cases on {(t['exit_reason'] == 'same 15-min candle').mean():.1%} of trades")
        tr = fine_rows[2][1]
        if len(tr):
            g = tr.assign(net_usd=tr["gross_usd"], net_sd=tr["gross_usd"] / tr["sd12_usd"])
            say(tfmt("Trailing stop, 15-min, worst case, before costs", tsum(g, h)))
            say(" Trailing stop, 15-min, worst case, by year:")
            for y, gy in tr.groupby(tr["time"].dt.year):
                say(tfmt(str(y), tsum(gy, h)))

    say()
    say("7. WHAT 'BET SMALL BUT OFTEN' MEANS HERE")
    say(f"   Trading every hour and holding {h} hours keeps up to {h} trades open at once. Size each one")
    say(f"   at 1/{h} of your risk budget: e.g. if one SD of a 12-hour move should cost at most 0.25% of the")
    say(f"   account, each hourly trade risks about {0.25 / h:.3f}%. Margin rises with the number open.")

    df.loc[:, ["close", "y", "pred"]].dropna().round(6).to_csv(OUT_DIR / "quant_predictions.csv")
    t_main.round({k: 4 for k in t_main.select_dtypes("number").columns}).to_csv(OUT_DIR / "quant_trades.csv", index=False)
    plot(t_main, rows[-1][1], OUT_DIR / "quant_equity.png", h)
    (OUT_DIR / "quant_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/explorations/quant_report.txt, quant_ic_by_year.csv, quant_predictions.csv, quant_trades.csv, quant_equity.png")
    return df, t_main


def plot(model, baseline, path, h):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if model.empty:
        return
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for t, name, col in ((model, "Model: long or short every hour", "#257de0"),
                         (baseline, "Always long every hour (gold's trend)", "#8a8a8a")):
        if not t.empty:
            ax.plot(t["time"], (t["net_usd"] / h).cumsum(), label=name, color=col, linewidth=1.6)
    ax.axhline(0, color="#c2c2c2", linewidth=0.8)
    ax.set_title(f"Out-of-sample trades, each 1/{h} of a 1 oz position, after costs", loc="left", fontsize=11)
    ax.set_ylabel("Cumulative profit ($ per oz of total exposure)")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#e7e7e7")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    refresh = "refresh" in [a.lower() for a in sys.argv[1:]]
    gold = fetch_hourly("gold", SETTINGS, refresh)
    drivers = {"usd": fetch_hourly("eurusd", SETTINGS, refresh), "spx": fetch_hourly("us500", SETTINGS, refresh)}
    try:
        fine = bt.fetch_ltf("15m", {**bt.SETTINGS, **SETTINGS, "ltf_bars": 3000000}, refresh)
    except SystemExit as e:
        print(f"  15-minute candles unavailable ({e}); skipping section 6")
        fine = None
    import mt5_test as mt
    mt.connect()
    try:
        symbol, info = mt.find_gold()
    finally:
        mt.mt5.shutdown()
    run(gold, drivers, SETTINGS, info.trade_contract_size, info, symbol, fine)
