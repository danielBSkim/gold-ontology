"""Regression channel strategy: fade moves away from a rolling regression line.

Rules (change them in SETTINGS; current defaults shown):
    Channel   A straight line fitted by least squares through the last 200 closes (price
              against time). The line is the mean; the bands are standard deviations of the
              closes around it. Pearson's R measures how well the line fits.
    Filter    Only trade when |R| >= 0.8, i.e. price has been moving in a clean line.
    Entry     A limit order waits at each 2 SD band (from the channel at the last close,
              projected one candle on). When price moves out from inside the bands and
              reaches one, the order fills there, towards the line: short at the upper band,
              long at the lower band.
    Stop      At the 2.5 SD band (0.5 SD beyond the entry). Take profit at the line (the
              mean). Both fixed at entry, so reward:risk is about 4:1.
    Exit      Otherwise after 100 candles. One trade at a time.
    Costs     Recorded spread + commission + overnight swap. When a candle touches both the
              stop and the take profit, the stop counts.
    (First version, also tested: 100 candles, entry 1 SD, stop 2 SD.)

Main test: IC Markets gold, hourly, 2016-2026. Checks with the same rules: US500, US100
and EURUSD hourly, and gold on 15-minute candles.

It only READS price data from MT5. It never places a trade.

Run (MT5 open on your demo account):
    py strategies/regression_channel.py           (uses the hourly data quant_lab.py saved)
    py strategies/regression_channel.py refresh   (re-download)
"""

import sys

import numpy as np
import pandas as pd

import backtest as bt
import quant_lab as ql

OUT_DIR = bt.HERE / "results" / "test5_regression_channel"   # this test's reports and trade lists

SETTINGS = {
    "window": 200,             # candles in the regression
    "min_abs_r": 0.8,          # trade only when |Pearson's R| is at least this
    "entry_sd": 2.0,           # limit entry at this band
    "stop_sd": 2.5,            # stop at this band (0.5 SD beyond the entry)
    "max_hold": 100,           # candles
    "platform": "mt5",
    "account": "raw",
    "h1_bars": 100000,
    "zero_spread_fill": 0.05,
    "ltf_bars": 3000000,
}

# commission in $ per unit of the instrument, round trip (IC Markets Raw via MT5: $7 a lot;
# index CFDs are priced through the spread)
MARKETS = {
    "gold":   dict(name="Gold (XAUUSD)",   contract=100.0,    commission_per_lot=7.0),
    "us500":  dict(name="US500",           contract=1.0,      commission_per_lot=0.0),
    "us100":  dict(name="US100 (USTEC)",   contract=1.0,      commission_per_lot=0.0),
    "eurusd": dict(name="EURUSD",          contract=100000.0, commission_per_lot=7.0),
}


# ======================================================================
# Channel
# ======================================================================
def channel(close, n):
    """Rolling least-squares line of close on time over the last n candles, evaluated at the
    latest candle. Returns the line, the SD of closes around it, Pearson's R and the slope."""
    y = close.astype(float)
    t = pd.Series(np.arange(len(y), dtype=float), index=y.index)
    my, mt = y.rolling(n).mean(), t.rolling(n).mean()
    vy = y.rolling(n).var(ddof=0)
    vt = (n * n - 1) / 12.0                                   # variance of 0..n-1
    cov = (y * t).rolling(n).mean() - my * mt
    slope = cov / vt
    line = my + slope * (t - mt)
    resid_var = (vy - slope ** 2 * vt).clip(lower=0)
    r = cov / np.sqrt(vt * vy)
    return line, np.sqrt(resid_var), r, slope


# ======================================================================
# Simulation
# ======================================================================
def simulate(bars, s, commission_usd, swap_info=None):
    """Limit orders sit at the +-1 SD bands of the channel fitted at the last close, with the
    line projected one candle forward (where it will be while the order can fill).
    When a candle reaches a band from inside, the order fills at the band (or at the open if
    the candle opened beyond it), with the stop at the 2 SD band and the target at the line.
    Inside the fill candle a stop hit is certain (price passed the entry on the way), but a
    target hit is not, so the target only counts from the next candle."""
    o, h, l, c = (bars[x].to_numpy() for x in ("open", "high", "low", "close"))
    spread = bars["spread_usd"].to_numpy()
    line, sd, r, slope = (x.to_numpy() for x in channel(bars["close"], s["window"]))
    z = (c - line) / sd
    n = len(bars)
    e_sd, s_sd = s["entry_sd"], s["stop_sd"]
    trades = []
    j = 1
    while j < n:
        p = j - 1
        ok = np.isfinite(z[p]) and abs(r[p]) >= s["min_abs_r"] and sd[p] > 0 and abs(z[p]) < e_sd
        if not ok:
            j += 1
            continue
        mid = line[p] + slope[p]                              # the line projected to this candle
        up, dn = mid + e_sd * sd[p], mid - e_sd * sd[p]
        st_up, st_dn = mid + s_sd * sd[p], mid - s_sd * sd[p]
        hit_up, hit_dn = h[j] >= up, l[j] <= dn
        if hit_up == hit_dn:                                  # neither, or both (can't tell which first)
            j += 1
            continue
        d = -1 if hit_up else 1
        entry = max(o[j], up) if d == -1 else min(o[j], dn)
        stop = st_up if d == -1 else st_dn
        tp = mid
        if (d == -1 and entry >= stop) or (d == 1 and entry <= stop):
            j += 1                                            # opened beyond the stop
            continue
        exit_px, exit_k, why = None, None, "time"
        if (d == -1 and h[j] >= stop) or (d == 1 and l[j] <= stop):
            exit_px, exit_k, why = stop, j, "stop"            # same candle: certain
        else:
            last = min(j + s["max_hold"], n - 1)
            for k in range(j + 1, last + 1):
                if (d == -1 and h[k] >= stop) or (d == 1 and l[k] <= stop):
                    exit_px = max(o[k], stop) if d == -1 else min(o[k], stop)
                    exit_k, why = k, "stop"
                    break
                if (d == -1 and l[k] <= tp) or (d == 1 and h[k] >= tp):
                    exit_px = min(o[k], tp) if d == -1 else max(o[k], tp)
                    exit_k, why = k, "target"
                    break
            if exit_px is None:
                exit_k, exit_px = last, c[last]
        trend = np.sign(slope[p])
        trades.append(dict(time=bars.index[j], direction=d, entry=entry, stop=stop, target=tp,
                           exit=exit_px, exit_time=bars.index[exit_k], exit_reason=why, r_value=r[p],
                           with_trend=bool(trend == d), risk=abs(entry - stop),
                           gross=d * (exit_px - entry), cost=spread[j] + commission_usd,
                           held=exit_k - j + 1))
        j = exit_k + 1                                        # one trade at a time
    t = pd.DataFrame(trades)
    if t.empty:
        return t
    t["swap"] = 0.0
    if swap_info is not None:
        t["swap"] = ql.swap_cost(t["time"], t["exit_time"] + (bars.index[1] - bars.index[0]),
                                 t["direction"].to_numpy(), t["entry"].to_numpy(), swap_info)
    t["net"] = t["gross"] - t["cost"] + t["swap"]
    t["r_net"] = t["net"] / t["risk"]
    t["r_gross"] = t["gross"] / t["risk"]
    t["rr"] = (t["target"] - t["entry"]).abs() / t["risk"]
    return t


# ======================================================================
# Report
# ======================================================================
def rsum(t, col="r_net"):
    if t is None or len(t) < 2:
        return dict(n=0 if t is None else len(t))
    x = t[col].to_numpy()
    return dict(n=len(x), win=(t["net" if col == "r_net" else "gross"] > 0).mean(), avg=x.mean(),
                total=x.sum(), t=x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


HEAD = f"  {'':<44}{'trades':>7}{'win':>6}{'avg R':>8}{'total R':>9}{'t':>7}"


def rfmt(name, r):
    if r.get("n", 0) < 2:
        return f"  {name:<44}{r.get('n', 0):>7}  (too few)"
    flag = "  (too few)" if r["n"] < 30 else ""
    return f"  {name:<44}{r['n']:>7}{r['win']:>6.0%}{r['avg']:>+8.3f}{r['total']:>+9.1f}{r['t']:>+7.1f}{flag}"


def fix_spread(df, fill_used):
    """quant_lab fills missing (zero) spreads with the gold value ($0.05). That is far too big
    for EURUSD and too small for the indices, so for other markets replace zeros and that
    fill with the market's own typical recorded spread (median of the real values)."""
    sp = df["spread_usd"]
    bad = (sp <= 0) | np.isclose(sp, fill_used)
    if bad.all():
        return df
    df = df.copy()
    df.loc[bad, "spread_usd"] = sp[~bad].median()
    return df


def commission_for(key, price, s):
    m = MARKETS[key]
    if s["account"] == "standard":
        return 0.0
    if key == "gold" and s["platform"] == "tradingview":
        return 2 * 3.0 / 100_000 * price
    return m["commission_per_lot"] / m["contract"]


def run(data, s, swap_info=None, fine=None):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    def say(line=""):
        print(line)
        out.append(line)

    gold = data["gold"]
    comm = commission_for("gold", float(gold["close"].iloc[-1]), s)
    t = simulate(gold, s, comm, swap_info)
    say(f"\nREGRESSION CHANNEL STRATEGY on IC Markets gold, hourly, {gold.index[0]:%d %b %Y} to {gold.index[-1]:%d %b %Y}")
    say(f"Rules: {s['window']}-candle regression line; trade only when |R| >= {s['min_abs_r']}; limit entry at the "
        f"{s['entry_sd']:g} SD band, stop at {s['stop_sd']:g} SD, take profit at the line; max {s['max_hold']} candles.")
    say("Costs: recorded spread + commission + overnight swap. R = profit / planned risk (entry to stop).")
    if t.empty:
        say("No trades.")
        return
    say(f"Average reward:risk at entry {t['rr'].mean():.2f}, so it needs to win about "
        f"{100 / (1 + t['rr'].mean()):.0f}% of trades to break even before costs.")
    split = t["time"].iloc[0] + (t["time"].iloc[-1] - t["time"].iloc[0]) / 2
    say()
    say("1. GOLD, HOURLY")
    say(HEAD)
    say(rfmt("All trades", rsum(t)))
    say(rfmt("  before costs", rsum(t, "r_gross")))
    say(rfmt(f"  first half (to {split:%b %Y})", rsum(t[t["time"] < split])))
    say(rfmt("  second half", rsum(t[t["time"] >= split])))
    say(rfmt("Longs", rsum(t[t["direction"] == 1])))
    say(rfmt("Shorts", rsum(t[t["direction"] == -1])))
    say(rfmt("With the channel's trend (buy dips in an uptrend)", rsum(t[t["with_trend"]])))
    say(rfmt("Against the trend (sell rallies in an uptrend)", rsum(t[~t["with_trend"]])))
    say(f"  {len(t) / max((t['time'].iloc[-1] - t['time'].iloc[0]).days / 365.25, 0.1):.0f} trades a year, "
        f"average hold {t['held'].mean():.0f} candles, costs {(t['cost'] - t['swap']).sum() / t['risk'].sum():.3f}R a trade")
    say("  Exits: " + ", ".join(f"{k} {v} ({v / len(t):.0%})" for k, v in t["exit_reason"].value_counts().items()))
    say(" By year:")
    for y, g in t.groupby(t["time"].dt.year):
        say(rfmt(str(y), rsum(g)))

    say()
    say("2. HOW SENSITIVE IT IS (whole period; for understanding only, not for picking)")
    say(HEAD)
    for name, ch in (("Your settings", {}), ("No correlation filter (|R| >= 0)", {"min_abs_r": 0.0}),
                     ("|R| >= 0.5", {"min_abs_r": 0.5}), ("|R| >= 0.9", {"min_abs_r": 0.9}),
                     ("100-candle window", {"window": 100}), ("Stop 1 SD from entry (3 SD)", {"stop_sd": 3.0}),
                     ("Previous rules (100 candles, 1 SD entry, 2 SD stop)", {"window": 100, "entry_sd": 1.0, "stop_sd": 2.0})):
        t2 = t if not ch else simulate(gold, {**s, **ch}, comm, swap_info)
        say(rfmt(name, rsum(t2)))

    say()
    say("3. OTHER MARKETS AND TIMEFRAMES (same rules, never tuned on these)")
    say(HEAD)
    for key in ("us500", "us100", "eurusd"):
        if data.get(key) is None:
            say(f"  {MARKETS[key]['name']:<44}  no data")
            continue
        df = data[key]
        df = fix_spread(df, s["zero_spread_fill"])
        tk = simulate(df, s, commission_for(key, float(df["close"].iloc[-1]), s), None)
        say(rfmt(f"{MARKETS[key]['name']}, hourly (no swap)", rsum(tk)))
        if len(tk) > 1:
            say(rfmt("  before costs", rsum(tk, "r_gross")))
    if fine is not None:
        tf = simulate(fine, s, comm, swap_info)
        say(rfmt("Gold, 15-minute candles", rsum(tf)))
        if len(tf) > 1:
            say(rfmt("  before costs", rsum(tf, "r_gross")))

    t.round({k: 4 for k in t.select_dtypes("number").columns}).to_csv(OUT_DIR / "channel_trades.csv", index=False)
    (OUT_DIR / "channel_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/test5_regression_channel/channel_report.txt, results/test5_regression_channel/channel_trades.csv")
    return t


if __name__ == "__main__":
    refresh = "refresh" in [a.lower() for a in sys.argv[1:]]
    data = {"gold": ql.fetch_hourly("gold", SETTINGS, refresh),
            "us500": ql.fetch_hourly("us500", SETTINGS, refresh),
            "eurusd": ql.fetch_hourly("eurusd", SETTINGS, refresh)}
    ql.SYMBOLS.setdefault("us100", ["USTEC", "US100", "NAS100", "USTECH"])
    data["us100"] = ql.fetch_hourly("us100", SETTINGS, refresh)
    try:
        fine = bt.fetch_ltf("15m", {**bt.SETTINGS, **SETTINGS}, refresh)
    except SystemExit:
        fine = None
    import mt5_test as mt
    mt.connect()
    try:
        symbol, info = mt.find_gold()
    finally:
        mt.mt5.shutdown()
    run(data, SETTINGS, info, fine)
