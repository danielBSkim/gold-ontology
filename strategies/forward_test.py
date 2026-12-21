"""Forward test of the regression channel strategy, with the rules locked in advance.

The backtest of these rules on 2016-2026 hourly gold broke even (-0.04R a trade, t -0.6),
with losing years to 2020 and mostly winning years since 2022. That could be chance: many
rule sets were tried on the same data. The honest check is new data the rules have never
seen. So the rules below were fixed on 20 December 2026, BEFORE the test period, and are
not to be changed. Every run re-checks a fingerprint of them.

What it does each time you run it:
    1. Reads hourly candles for gold, US100, US500 and EURUSD from MT5 (read only).
    2. Applies the locked rules to the candles from 21 December 2026 onwards, exactly as
       regression_channel.py does (same code), with spread, commission and swap.
    3. Writes every forward-test trade to results/test5_regression_channel/forward_log.csv (open trades marked),
       the scorecard to results/test5_regression_channel/forward_report.txt, adds a line to
       results/test5_regression_channel/forward_history.csv, and prints where the limit orders would sit right now.

It never places a trade. It is a paper test: fills are simulated the same way as the
backtest (limit order at the band, stop counts first when a candle touches both).

Decision rule (also fixed in advance):
    Main measure  average R per trade after costs, all four markets pooled.
    Decide at     300 closed trades (about a year at the backtest's rate).
    Pass          average R above 0 AND t of 2.0 or more.
    Fail          average R at or below 0.
    Unclear       anything else: keep running to 600 trades, same rules, then decide the
                  same way. The 100 and 200-trade checkpoints are for information only.

Run (MT5 open on your demo account), as often as you like, e.g. once a week:
    py strategies/forward_test.py
"""

import hashlib
import json
import sys
from datetime import datetime

import numpy as np
import pandas as pd

import backtest as bt
import quant_lab as ql
import regression_channel as rc

OUT_DIR = bt.HERE / "results" / "test5_regression_channel"   # this test's reports and trade lists

# ----------------------------------------------------------------------
# LOCKED RULES - do not edit. Changing anything here changes the fingerprint and the
# report will say the test is no longer the pre-registered one.
# ----------------------------------------------------------------------
LOCKED = {
    "strategy": "regression channel, fade to the line",
    "timeframe": "H1",
    "window": 200,
    "min_abs_r": 0.8,
    "entry_sd": 2.0,
    "stop_sd": 2.5,
    "target": "regression line",
    "max_hold": 100,
    "markets": ["gold", "us100", "us500", "eurusd"],
    "start_server_time": "2026-12-21 00:00",
    "costs": "recorded spread (zero spreads -> market median), $7/lot commission on gold and EURUSD, MT5 swap",
    "decide_at_trades": 300,
    "pass_rule": "pooled avg R > 0 and t >= 2.0",
    "locked_on": "2026-12-20",
}
EXPECTED_FINGERPRINT = "01b1f92909e7"
CHECKPOINTS = (100, 200, 300, 600)


def fingerprint(rules):
    return hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()[:12]


def settings_from(rules):
    s = dict(rc.SETTINGS)
    s.update({k: rules[k] for k in ("window", "min_abs_r", "entry_sd", "stop_sd", "max_hold")})
    return s


def fetch_all(refresh=True):
    """Hourly candles and MT5 symbol info for each market. Drops the newest candle, which may
    still be forming."""
    ql.SYMBOLS.setdefault("us100", ["USTEC", "US100", "NAS100", "USTECH"])
    data = {m: ql.fetch_hourly(m, rc.SETTINGS, refresh) for m in LOCKED["markets"]}
    import mt5_test as mt
    mt.connect()
    infos = {}
    try:
        infos["gold"] = mt.find_gold()[1]
        for m in LOCKED["markets"]:
            if m == "gold":
                continue
            for sym in ql.SYMBOLS[m]:
                info = mt.mt5.symbol_info(sym)
                if info is not None:
                    infos[m] = info
                    break
    finally:
        mt.mt5.shutdown()
    return {m: (df.iloc[:-1] if df is not None and len(df) else df) for m, df in data.items()}, infos


def forward_trades(df, key, s, info, start):
    """Trades of the locked rules whose entry is at or after start. The channel needs
    `window` candles of history, so the run begins that many candles before start, and the
    first possible entry is the first candle at or after start."""
    if df is None or not len(df):
        return pd.DataFrame()
    first = int(df.index.searchsorted(start))
    if first >= len(df):
        return pd.DataFrame()
    bars = df.iloc[max(0, first - s["window"]):]
    if key != "gold":
        bars = rc.fix_spread(bars, s["zero_spread_fill"])
    else:
        bars = bars.copy()
        bars.loc[bars["spread_usd"] <= 0, "spread_usd"] = s["zero_spread_fill"]
    comm = rc.commission_for(key, float(bars["close"].iloc[-1]), s)
    t = rc.simulate(bars, s, comm, info)
    if t.empty:
        return t
    t = t[t["time"] >= start].copy()
    # a trade still running when the data ends has a 'time' exit at the last candle before
    # its 100 candles are up: mark it open and keep it out of the scorecard
    last = bars.index[-1]
    t["status"] = np.where((t["exit_time"] == last) & (t["exit_reason"] == "time")
                           & (t["held"] < s["max_hold"] + 1), "open", "closed")
    t.loc[t["status"] == "open", "exit_reason"] = "open (marked at last close)"
    t.insert(0, "market", key)
    return t


def pending_orders(df, key, s, has_open):
    """Where the limit orders sit for the next candle, from the channel at the last close."""
    if df is None or len(df) < s["window"]:
        return f"  {rc.MARKETS[key]['name']:<16} no data"
    line, sd, r, slope = (x.iloc[-1] for x in rc.channel(df["close"], s["window"]))
    name = rc.MARKETS[key]["name"]
    if has_open:
        return f"  {name:<16} a trade is open, so no new orders"
    if not np.isfinite(r) or abs(r) < s["min_abs_r"]:
        return f"  {name:<16} R = {r:+.2f}: trend not clean enough, no orders"
    mid = line + slope
    dp = 5 if key == "eurusd" else 2
    up, dn = mid + s["entry_sd"] * sd, mid - s["entry_sd"] * sd
    su, sdn = mid + s["stop_sd"] * sd, mid - s["stop_sd"] * sd
    return (f"  {name:<16} R = {r:+.2f}  sell limit {up:.{dp}f} (stop {su:.{dp}f}), "
            f"buy limit {dn:.{dp}f} (stop {sdn:.{dp}f}), target {mid:.{dp}f}; last close {df['close'].iloc[-1]:.{dp}f}")


def verdict(n, avg, tstat):
    if n < LOCKED["decide_at_trades"]:
        return f"Not decided yet: {n} of {LOCKED['decide_at_trades']} closed trades."
    if avg <= 0:
        return "FAIL: average R at or below 0 after costs."
    if tstat >= 2.0:
        return "PASS: average R above 0 with t >= 2.0."
    if n < 600:
        return "UNCLEAR: positive but t below 2.0. Keep running to 600 trades with the same rules."
    return "FAIL: still not significant at 600 trades."


def report(data, infos, start=None, rules=LOCKED):
    fp = fingerprint(rules)
    start = pd.Timestamp(start or rules["start_server_time"])
    s = settings_from(rules)
    out = []
    def say(line=""):
        print(line)
        out.append(line)

    say(f"\nFORWARD TEST: regression channel, run {datetime.now():%d %b %Y %H:%M}")
    say(f"Rules locked on {rules['locked_on']}; fingerprint {fp}")
    if fp != EXPECTED_FINGERPRINT:
        say("  WARNING: the rules differ from the locked ones. This is NOT the pre-registered test.")
    say(f"Rules: {s['window']}-candle regression line on hourly closes; trade only when |R| >= {s['min_abs_r']}; "
        f"limit entry at {s['entry_sd']:g} SD, stop {s['stop_sd']:g} SD, target the line; max {s['max_hold']} candles.")
    say(f"Test period: from {start:%d %b %Y %H:%M} (MT5 server time)")

    trades = []
    for key in rules["markets"]:
        t = forward_trades(data.get(key), key, s, infos.get(key), start)
        if len(t):
            trades.append(t)
    allt = pd.concat(trades, ignore_index=True) if trades else pd.DataFrame()
    closed = allt[allt["status"] == "closed"] if len(allt) else allt

    say()
    say("1. SCORECARD (closed trades, after costs)")
    say(rc.HEAD)
    pooled = rc.rsum(closed) if len(closed) else dict(n=0)
    say(rc.rfmt("All four markets (main measure)", pooled))
    for key in rules["markets"]:
        sub = closed[closed["market"] == key] if len(closed) else closed
        last = data.get(key)
        to = f" (data to {last.index[-1]:%d %b %H:%M})" if last is not None and len(last) else ""
        say(rc.rfmt(f"  {rc.MARKETS[key]['name']}{to}", rc.rsum(sub) if len(sub) else dict(n=0)))
    if len(closed) > 1:
        say(rc.rfmt("  all, before costs", rc.rsum(closed, "r_gross")))
    say("  Backtest 2016-2026 for comparison: gold -0.04R, US100 +0.02R, US500 -0.06R, EURUSD -0.11R a trade.")

    say()
    say("2. DECISION")
    n = pooled.get("n", 0)
    say("  " + verdict(n, pooled.get("avg", 0.0), pooled.get("t", 0.0)))
    nxt = next((c for c in CHECKPOINTS if c > n), None)
    if nxt:
        say(f"  Next checkpoint: {nxt} trades ({nxt - n} to go; the backtest averaged about 290 a year across the four).")

    say()
    say("3. OPEN TRADES")
    opens = allt[allt["status"] == "open"] if len(allt) else allt
    if not len(opens):
        say("  None.")
    for _, tr in opens.iterrows():
        side = "long" if tr["direction"] == 1 else "short"
        say(f"  {rc.MARKETS[tr['market']]['name']}: {side} from {tr['time']:%d %b %H:%M} at {tr['entry']:g}, "
            f"stop {tr['stop']:g}, target {tr['target']:g}; at last close {tr['r_net']:+.2f}R")

    say()
    say("4. WHERE THE ORDERS SIT FOR THE NEXT HOURLY CANDLE (if you want to watch it on the chart)")
    for key in rules["markets"]:
        has_open = len(opens) and (opens["market"] == key).any()
        say(pending_orders(data.get(key), key, s, bool(has_open)))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if len(allt):
        allt.round({k: 6 for k in allt.select_dtypes("number").columns}).to_csv(
            OUT_DIR / "forward_log.csv", index=False)
    (OUT_DIR / "forward_report.txt").write_text("\n".join(out), encoding="utf-8")
    hist = OUT_DIR / "forward_history.csv"
    row = pd.DataFrame([{"run_at": f"{datetime.now():%Y-%m-%d %H:%M}", "fingerprint": fp,
                         "closed_trades": n, "avg_r": round(pooled.get("avg", np.nan), 4),
                         "total_r": round(pooled.get("total", np.nan), 2), "t": round(pooled.get("t", np.nan), 2),
                         "open_trades": len(opens)}])
    row.to_csv(hist, mode="a", header=not hist.exists(), index=False)
    print("\nSaved: results/test5_regression_channel/forward_report.txt, results/test5_regression_channel/forward_log.csv, results/test5_regression_channel/forward_history.csv")
    return allt


if __name__ == "__main__":
    data, infos = fetch_all(refresh=True)
    report(data, infos)
