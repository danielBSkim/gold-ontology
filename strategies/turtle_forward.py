"""Forward test of the Turtle strategy (Test 6), with the rules locked in advance.

The best backtest version (System 2, 4 ATR trailing stop, held overnight) made +0.16R a
position after costs across four markets, t +2.0, but it was the best of eight versions tried on
the same history. The honest check is new data. The rules below were fixed on 20 December
2026, before the test period, and are not to be changed: every run re-checks a fingerprint.

    Entry      Break of the 55-hour high (buy) or low (sell), hourly candles, server time.
    Adding     One more unit every 0.5 ATR in favour, up to 4 (ATR = 20-hour Turtle N at entry).
    Stop       2 ATR from the newest unit, or a trailing stop 4 ATR behind the best hourly
               high (low for shorts) since entry, whichever is closer. No take profit.
    Held       Overnight; swap is charged.
    Markets    Gold, Brent crude, Bitcoin (silver was left out: it lost after costs).

Each run reads hourly and 1-minute candles from MT5 (read only), applies the locked rules to
everything from 21 December 2026 with turtle.py's simulator (same costs and fill rules as the
backtest), and writes:
    results/test6_turtle/turtle_forward_log.csv      every forward-test position (open ones marked)
    results/test6_turtle/turtle_forward_report.txt   the scorecard and the decision status
    results/test6_turtle/turtle_forward_history.csv  one line per run

Decision rule (fixed in advance):
    Main measure  average R per position after costs, the three markets pooled
    Decide at     1,000 closed positions (about two years at the backtest's rate)
    Pass          average R above 0 and t of 2.0 or more
    Fail          average R at or below 0; or, at 500 positions, below 0 with t of -2.0 or less
    Otherwise     keep running with the same rules

It never places a trade. (live_turtle.py runs the same rules on the demo account.)

Run (MT5 open on your demo account), e.g. once a week:
    py strategies/turtle_forward.py
"""

import hashlib
import json
from datetime import datetime

import numpy as np
import pandas as pd

import backtest as bt
import turtle as tu

OUT_DIR = bt.HERE / "results" / "test6_turtle"   # this test's reports and trade lists

LOCKED = {
    "strategy": "Turtle System 2, 4 ATR trailing stop, held overnight",
    "timeframe": "H1",
    "entry": 55,
    "atr": 20,
    "stop_atr": 2.0,
    "add_every_atr": 0.5,
    "max_units": 4,
    "trail_atr": 4.0,
    "overnight": True,
    "markets": ["gold", "brent", "btc"],
    "start_server_time": "2026-12-21 00:00",
    "costs": "recorded spread, $7/lot commission on metals only, MT5 swap",
    "decide_at_positions": 1000,
    "early_fail_at": 500,
    "locked_on": "2026-12-20",
}
EXPECTED_FINGERPRINT = "92b59af57a85"
CHECKPOINTS = (100, 250, 500, 750, 1000)


def fingerprint(rules):
    return hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()[:12]


def settings_from(rules):
    return dict(tu.SETTINGS, s2_entry=rules["entry"], atr=rules["atr"], stop_n=rules["stop_atr"],
                add_every_n=rules["add_every_atr"], max_units=rules["max_units"],
                trail_atr=rules["trail_atr"], intraday=not rules["overnight"])


def forward_positions(m1, s, start, comm, info, market):
    """Positions of the locked rules that open at or after start. Earlier candles (about two
    weeks) only warm up the ATR and the 55-hour channel; no position can open before start."""
    if m1 is None or not len(m1):
        return pd.DataFrame()
    h_index = tu.resample(m1, "1h").index
    p = int(h_index.searchsorted(start))
    if p >= len(h_index):
        return pd.DataFrame()
    if p < max(s["s2_entry"], s["s2_exit"], s["atr"]) + 1:
        raise SystemExit(f"{market}: not enough history before the start date")
    t, _ = tu.simulate(m1, "1h", s, 2, info, comm, trade_from=start)
    if t.empty:
        return t
    t = t[t["time"] >= start].copy()
    t["status"] = np.where(t["exit_reason"] == "end of data", "open", "closed")
    t.insert(0, "market", market)
    return t


def verdict(n, avg, tstat, rules):
    if n >= rules["early_fail_at"] and n < rules["decide_at_positions"] and avg < 0 and tstat <= -2.0:
        return f"FAIL (early): average R below 0 with t of {tstat:+.1f} at {n} positions."
    if n < rules["decide_at_positions"]:
        return f"Not decided yet: {n} of {rules['decide_at_positions']} closed positions."
    if avg <= 0:
        return "FAIL: average R at or below 0 after costs."
    if tstat >= 2.0:
        return "PASS: average R above 0 with t of 2.0 or more."
    return "NOT PROVEN: positive but t below 2.0 at the decision point. Keep running with the same rules."


def report(data, start=None, rules=LOCKED):
    """data: {market: (1-minute candles, commission per unit, MT5 symbol info)}"""
    fp = fingerprint(rules)
    start = pd.Timestamp(start or rules["start_server_time"])
    s = settings_from(rules)
    out = []
    def say(x=""):
        print(x)
        out.append(x)

    say(f"\nTURTLE FORWARD TEST, run {datetime.now():%d %b %Y %H:%M}")
    say(f"Rules locked on {rules['locked_on']}; fingerprint {fp}")
    if fp != EXPECTED_FINGERPRINT:
        say("  WARNING: the rules differ from the locked ones. This is NOT the pre-registered test.")
    say(f"{rules['strategy']}: {rules['entry']}-hour breakout, add every {rules['add_every_atr']:g} ATR up to "
        f"{rules['max_units']}, stop {rules['stop_atr']:g} ATR from the newest unit or {rules['trail_atr']:g} ATR trailing.")
    say(f"Test period: from {start:%d %b %Y %H:%M} (MT5 server time). Markets: "
        + ", ".join(tu.NAMES[m] for m in rules["markets"]))
    frames = []
    for market in rules["markets"]:
        if market not in data:
            say(f"  {tu.NAMES[market]}: no data this run")
            continue
        m1, comm, info = data[market]
        t = forward_positions(m1, s, start, comm, info, market)
        if len(t):
            frames.append(t)
    allt = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    closed = allt[allt["status"] == "closed"] if len(allt) else allt

    say()
    say("1. SCORECARD (closed positions, after costs)")
    say(f"  {'':<30}{'positions':>10}{'win':>6}{'avg R':>8}{'total R':>9}{'t':>7}")
    def row(name, t):
        if t is None or len(t) == 0:
            return f"  {name:<30}{0:>10}"
        x = t["r_net"]
        tt = x.mean() / x.std() * np.sqrt(len(x)) if len(x) > 1 and x.std() > 0 else float("nan")
        return f"  {name:<30}{len(t):>10}{(t['net'] > 0).mean():>6.0%}{x.mean():>+8.3f}{x.sum():>+9.1f}{tt:>+7.1f}"
    say(row("All markets (main measure)", closed))
    for market in rules["markets"]:
        sub = closed[closed["market"] == market] if len(closed) else closed
        say(row(f"  {tu.NAMES[market]}", sub))
    say("  Backtest for comparison: +0.16R a position (gold +0.33R, Brent +0.13R, Bitcoin +0.15R).")

    n = len(closed)
    avg = closed["r_net"].mean() if n else 0.0
    tstat = avg / closed["r_net"].std() * np.sqrt(n) if n > 1 and closed["r_net"].std() > 0 else 0.0
    say()
    say("2. DECISION")
    say("  " + verdict(n, avg, tstat, rules))
    nxt = next((c for c in CHECKPOINTS if c > n), None)
    if nxt:
        say(f"  Next checkpoint: {nxt} positions ({nxt - n} to go; the backtest averaged about 530 a year across the three).")

    say()
    say("3. OPEN POSITIONS (marked at the last price, not in the scorecard)")
    opens = allt[allt["status"] == "open"] if len(allt) else allt
    if not len(opens):
        say("  None.")
    for _, tr in opens.iterrows():
        side = "long" if tr["direction"] == 1 else "short"
        say(f"  {tu.NAMES[tr['market']]}: {side}, {tr['units']} unit(s) from {tr['time']:%d %b %H:%M} at {tr['entry']:g}; "
            f"now {tr['r_net']:+.2f}R")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if len(allt):
        a = allt.drop(columns="fills")
        a.round({k: 6 for k in a.select_dtypes("number").columns}).to_csv(
            OUT_DIR / "turtle_forward_log.csv", index=False)
    (OUT_DIR / "turtle_forward_report.txt").write_text("\n".join(out), encoding="utf-8")
    hist = OUT_DIR / "turtle_forward_history.csv"
    pd.DataFrame([{"run_at": f"{datetime.now():%Y-%m-%d %H:%M}", "fingerprint": fp, "closed": n,
                   "avg_r": round(avg, 4), "total_r": round(closed["r_net"].sum(), 2) if n else 0.0,
                   "t": round(tstat, 2), "open": len(opens)}]).to_csv(hist, mode="a", header=not hist.exists(), index=False)
    print("\nSaved: results/test6_turtle/turtle_forward_report.txt, results/test6_turtle/turtle_forward_log.csv, results/test6_turtle/turtle_forward_history.csv")
    return allt


def fetch_recent(market, rules=LOCKED):
    """1-minute candles from 15 days before the start date to now, straight from MT5 (not
    cached, so the backtests' saved history is never touched), plus commission and symbol info."""
    import mt5_test as mt
    start = pd.Timestamp(rules["start_server_time"]) - pd.Timedelta(days=15)
    count = int(max(30, (pd.Timestamp.now() - start).total_seconds() / 60) * 1.2) + 5000
    mt.connect()
    try:
        symbol, info = tu.sc.find_symbol(market)
        rates = mt.mt5.copy_rates_from_pos(symbol, mt.mt5.TIMEFRAME_M1, 0, count)
    finally:
        mt.mt5.shutdown()
    if rates is None or not len(rates):
        raise SystemExit(f"MT5 returned no 1-minute history for {symbol}")
    df = pd.DataFrame(rates)
    df.index = pd.to_datetime(df["time"], unit="s")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["spread_usd"] = df["spread"] * info.point
    pos = df.loc[df["spread_usd"] > 0, "spread_usd"]
    fill = float(pos.median()) if len(pos) else tu.SETTINGS["zero_spread_fill"]
    df["spread_usd"] = df["spread_usd"].mask(df["spread_usd"] <= 0, fill)
    df = df[df.index >= start][["open", "high", "low", "close", "spread_usd"]]
    print(f"  {tu.NAMES[market]}: {len(df):,} minute candles from {df.index[0]:%d %b %Y}")
    return df, tu.COMMISSION_PER_LOT[market] / info.trade_contract_size, info


if __name__ == "__main__":
    data = {}
    for market in LOCKED["markets"]:
        try:
            data[market] = fetch_recent(market)
        except SystemExit as e:
            print(f"  {market}: {e}")
    report(data)
