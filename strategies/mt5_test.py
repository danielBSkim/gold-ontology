"""Gold signal test on IC Markets' own data, with REAL trading costs (via MT5).

What it does (it only READS data - it never places a trade):
  1. Connects to your open MetaTrader 5 terminal (log into your IC Markets
     demo account first; this script never needs your password).
  2. Downloads IC Markets' XAUUSD history: hourly bars for the test, and
     5-minute bars to map the spread across the UK day.
  3. COST PROFILE: the real XAUUSD spread by time of day (UK time), so you
     can see when gold is cheap to trade and how wide it gets around 13:30.
  4. SIGNAL TEST: the same honest test as signal_test.py (choose settings on
     the first half, test once on the unseen second half), but on IC Markets'
     prices, charging every trade the spread recorded at that moment plus
     your commission.

The driver data (dollar, yields, S&P, oil, VIX, Bitcoin) still comes from
Yahoo Finance via signal_test.py, because IC Markets doesn't offer yields.

Setup (once):   py -m pip install MetaTrader5
Run:            py strategies/mt5_test.py
Options:        py strategies/mt5_test.py --platform mt5        if you'll place trades in MT5
                py strategies/mt5_test.py --account standard    for a Standard (no commission) account
                py strategies/mt5_test.py --slippage 0.10       extra $/oz per trade for slippage
                py strategies/mt5_test.py --help
"""

import argparse
import itertools
from datetime import date, timedelta
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import signal_test as st   # reuses the indicator logic and the Yahoo driver data

try:
    import MetaTrader5 as mt5
except ImportError:
    raise SystemExit("The MetaTrader5 package isn't installed. Run:  py -m pip install MetaTrader5")

HERE = Path(__file__).resolve().parents[1]   # the project folder: data/ and results/test1_driver_signal/ live there
RESULTS_DIR = HERE / "results" / "test1_driver_signal"
GOLD_CANDIDATES = ["XAUUSD", "XAUUSD.a", "XAUUSD+", "GOLD"]


# ---------------------------------------------------------------- MT5 connection
def connect():
    if not mt5.initialize():
        raise SystemExit("Could not connect to MetaTrader 5. Open MT5, log into your IC Markets "
                         f"demo account, then run this again. (MT5 error: {mt5.last_error()})")
    acc = mt5.account_info()
    if acc is None:
        raise SystemExit("MT5 is open but not logged in. Log into your IC Markets demo account first.")
    kind = "DEMO" if acc.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO else "LIVE"
    print(f"Connected to MT5: server {acc.server}, {kind} account, currency {acc.currency}")
    if kind == "LIVE":
        print("  Note: this is a live account. This script only reads price data and never trades.")
    return acc


def find_gold():
    for name in GOLD_CANDIDATES:
        if mt5.symbol_info(name) is not None:
            break
    else:
        found = mt5.symbols_get("*XAU*") or ()
        if not found:
            raise SystemExit("Couldn't find a gold symbol (XAUUSD) on this MT5 server.")
        name = found[0].name
    mt5.symbol_select(name, True)
    info = mt5.symbol_info(name)
    print(f"Gold symbol: {name} (contract size {info.trade_contract_size:g} oz, "
          f"price step {info.point:g})")
    return name, info


def us_dst(d):
    """True when US daylight saving time is in force on date d."""
    march = date(d.year, 3, 8)
    march += timedelta(days=(6 - march.weekday()) % 7)      # second Sunday in March
    nov = date(d.year, 11, 1)
    nov += timedelta(days=(6 - nov.weekday()) % 7)          # first Sunday in November
    return march <= d < nov


def server_to_utc(times, fixed_offset=None):
    """IC Markets server time is UTC+2, or UTC+3 while US daylight saving is in force."""
    if fixed_offset is not None:
        return times - pd.Timedelta(hours=fixed_offset)
    dates = pd.Series(times.date, index=times)
    offsets = dates.map(lambda d: 3 if us_dst(d) else 2).to_numpy()
    return times - pd.to_timedelta(offsets, unit="h")


def fetch_bars(symbol, timeframe, count, point, fixed_offset):
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
    if rates is None or len(rates) == 0:
        raise SystemExit(f"MT5 returned no {symbol} history ({mt5.last_error()}). Open a {symbol} "
                         "chart in MT5, scroll back to load history, then try again.")
    df = pd.DataFrame(rates)
    server_time = pd.to_datetime(df["time"], unit="s")
    df.index = server_to_utc(pd.DatetimeIndex(server_time), fixed_offset)
    df["spread_usd"] = df["spread"] * point
    # On clock-change days the conversion can produce one repeated hour: keep the latest bar
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df[["open", "high", "low", "close", "spread_usd"]]


# ---------------------------------------------------------------- costs
def commission_per_oz(price, platform, account, contract_size):
    """Round-trip commission in $ per ounce."""
    if account == "standard":
        return 0.0 * price
    if platform == "tradingview":          # Raw via TradingView/cTrader: $3 per $100k per side
        return 2 * 3.0 / 100_000 * price
    return 7.0 / contract_size + 0.0 * price  # Raw via MT5: $7 per lot round turn


def stats_real(moves, costs):
    """Like signal_test.stats, but each trade pays its own real cost."""
    moves = moves.dropna()
    costs = costs.reindex(moves.index)
    n = len(moves)
    if n == 0:
        return {"signals": 0, "win_rate": np.nan, "avg_move": np.nan,
                "after_costs": np.nan, "t_stat": np.nan, "avg_cost": np.nan}
    net = moves - costs
    sd = net.std(ddof=1) if n > 1 else np.nan
    t = net.mean() / (sd / np.sqrt(n)) if n > 1 and sd > 0 else np.nan
    return {"signals": n, "win_rate": 100 * (moves > 0).mean(), "avg_move": moves.mean(),
            "after_costs": net.mean(), "t_stat": t, "avg_cost": costs.mean()}


def baseline_real(gold, cost, horizon, half):
    g = gold[(gold.index >= half[0]) & (gold.index < half[1])]
    fwd = (g.shift(-horizon) - g).iloc[::horizon].dropna()
    return stats_real(fwd, cost)


# ---------------------------------------------------------------- report: cost profile
def cost_profile(m5, commission_now, say):
    uk = m5.copy()
    uk.index = uk.index.tz_localize("UTC").tz_convert("Europe/London")
    slot = uk.index.hour * 60 + (uk.index.minute // 15) * 15
    prof = uk.groupby(slot)["spread_usd"].agg(median="median", p90=lambda s: s.quantile(0.9),
                                              bars="count")
    prof.index = [f"{m // 60:02d}:{m % 60:02d}" for m in prof.index]
    prof.to_csv(RESULTS_DIR / "mt5_spread_by_time.csv", index_label="uk_time")

    busy = prof[(prof.index >= "08:00") & (prof.index < "17:00")]
    say()
    say(f"1. REAL XAUUSD SPREAD BY UK TIME ({m5.index[0]:%d %b %Y} to {m5.index[-1]:%d %b %Y}, "
        f"5-minute bars)")
    say(f"  Typical spread, London and New York hours (08:00-17:00): ${busy['median'].median():.2f}")
    say(f"  Typical spread, whole day:                               ${prof['median'].median():.2f}")
    say(f"  Your commission (round trip, at today's price):          ${commission_now:.2f}")
    say(f"  So a typical round trip in busy hours costs about:       "
        f"${busy['median'].median() + commission_now:.2f} per oz")
    say("  Most expensive times (median spread, 90% of the time below):")
    for t, r in prof.sort_values("median", ascending=False).head(5).iterrows():
        say(f"    {t}   ${r['median']:.2f}   (up to ${r['p90']:.2f})")
    say("  Around the 13:30 US data window:")
    for t in ("13:15", "13:30", "13:45"):
        if t in prof.index:
            say(f"    {t}   ${prof.loc[t, 'median']:.2f}   (up to ${prof.loc[t, 'p90']:.2f})")

    fig, ax = plt.subplots(figsize=(12, 4.5))
    x = np.arange(len(prof))
    ax.bar(x, prof["median"], width=0.8, color="#257de0", label="Median spread")
    ax.plot(x, prof["p90"], color="#f47230", linewidth=2, label="90th percentile")
    ax.set_xticks(x[::8])
    ax.set_xticklabels(prof.index[::8])
    ax.set_title("IC Markets XAUUSD spread by time of day (UK time)", loc="left",
                 fontsize=12, color="#191919")
    ax.set_ylabel("$ per oz", color="#666666")
    ax.grid(axis="y", color="#e7e7e7", linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#c2c2c2")
    ax.tick_params(colors="#666666")
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "mt5_spread_by_time.png", dpi=150, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", choices=["tradingview", "mt5"], default="tradingview",
                    help="where you'll place trades (sets the commission)")
    ap.add_argument("--account", choices=["raw", "standard"], default="raw")
    ap.add_argument("--slippage", type=float, default=0.0, help="extra $/oz per trade")
    ap.add_argument("--server-offset", type=int, default=None,
                    help="force the MT5 server's UTC offset in hours (default: automatic)")
    ap.add_argument("--corr-len", type=int, default=100)
    ap.add_argument("--move-len", type=int, default=12)
    ap.add_argument("--level", type=float, default=0.5)
    ap.add_argument("--horizon", type=int, default=4)
    ap.add_argument("--refresh", action="store_true", help="re-download the Yahoo driver data")
    args = ap.parse_args()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    out = []
    def say(line=""):
        print(line)
        out.append(line)

    connect()
    try:
        symbol, info = find_gold()
        h1 = fetch_bars(symbol, mt5.TIMEFRAME_H1, 30000, info.point, args.server_offset)
        m5 = fetch_bars(symbol, mt5.TIMEFRAME_M5, 80000, info.point, args.server_offset)
    finally:
        mt5.shutdown()
    print(f"IC Markets {symbol}: {len(h1)} hourly bars from {h1.index[0]:%d %b %Y}, "
          f"{len(m5)} five-minute bars from {m5.index[0]:%d %b %Y}")

    price_now = h1["close"].iloc[-1]
    comm_now = commission_per_oz(price_now, args.platform, args.account, info.trade_contract_size)
    say(f"\nCosts: {args.account} account, trading through {args.platform}, "
        f"slippage ${args.slippage:.2f}/oz. All $ figures are per ounce.")
    cost_profile(m5, comm_now, say)

    # ---- align IC Markets gold with the Yahoo drivers
    yahoo = st.load_data(args.refresh)
    start = max(yahoo.index[0], h1.index[0])
    end = min(yahoo.index[-1], h1.index[-1])
    h1 = h1[(h1.index >= start) & (h1.index <= end)]
    drivers = yahoo.drop(columns=["Gold"])
    drivers = drivers.reindex(drivers.index.union(h1.index)).ffill().reindex(h1.index)
    df = drivers.copy()
    df.insert(0, "Gold", h1["close"])
    if len(df) < 2000:
        raise SystemExit(f"IC Markets and Yahoo data only overlap for {len(df)} hourly bars, too few "
                         "to test. In MT5, open an XAUUSD H1 chart and scroll back to load more history.")

    # Check the time conversion: IC Markets gold should line up with Yahoo gold at shift 0
    ic_ret = h1["close"].pct_change(fill_method=None)
    yh = yahoo["Gold"].reindex(yahoo.index.union(h1.index)).ffill().reindex(h1.index)
    yh_ret = yh.pct_change(fill_method=None)
    lags = {k: ic_ret.corr(yh_ret.shift(k)) for k in range(-3, 4)}
    best_lag = max(lags, key=lambda k: lags[k] if pd.notna(lags[k]) else -1)
    say()
    say(f"2. DATA CHECK: IC Markets vs Yahoo gold, hourly moves correlate {lags[0]:.2f} at the "
        f"same hour")
    if best_lag != 0:
        if args.server_offset is not None:
            hint = f"--server-offset {args.server_offset + best_lag}"
        else:
            hint = f"--server-offset {2 + best_lag}  (or {3 + best_lag} in US summer time)"
        say(f"  WARNING: they line up best when shifted by {best_lag} hour(s), so the server time "
            f"conversion is off. Run again with  {hint}")

    gold = df["Gold"]
    cost = (h1["spread_usd"] + commission_per_oz(gold, args.platform, args.account,
                                                info.trade_contract_size) + args.slippage)
    split = df.index[len(df) // 2]
    first, second = (df.index[0], split), (split, df.index[-1] + pd.Timedelta(hours=1))
    in_half = lambda s, half: s[(s.index >= half[0]) & (s.index < half[1])]
    say(f"  Test period: {df.index[0]:%d %b %Y} to {df.index[-1]:%d %b %Y} ({len(df)} hourly bars)")
    say(f"  First half {first[0]:%d %b %Y} - {split:%d %b %Y}, second half {split:%d %b %Y} - "
        f"{df.index[-1]:%d %b %Y}")
    say(f"  Average real cost per trade over the period: ${cost.mean():.2f} "
        f"(spread ${h1['spread_usd'].mean():.2f} + commission + slippage)")

    def row(label, s):
        line = st.fmt_row(label, s)
        if s["signals"] and pd.notna(s.get("avg_cost", np.nan)):
            line += f"   cost ${s['avg_cost']:.2f}"
        return line

    # ---- your TradingView settings
    say()
    say(f"3. YOUR TRADINGVIEW SETTINGS ON IC MARKETS DATA (corr {args.corr_len}, move "
        f"{args.move_len}, level {args.level}, look-ahead {args.horizon} bars)")
    p = st.net_pressure(df, args.corr_len, args.move_len)
    moves, direction = st.signal_moves(gold, p, args.level, args.horizon)
    for name, half in (("First half", first), ("Second half", second)):
        m = in_half(moves, half)
        d = direction.reindex(m.index)
        say(f" {name}:")
        say(st.HEADER)
        say(row("Bullish signals (follow)", stats_real(m[d == 1], cost)))
        say(row("Bearish signals (follow)", stats_real(m[d == -1], cost)))
        say(row("All signals, follow", stats_real(m, cost)))
        say(row("All signals, fade (snap-back)", stats_real(-m, cost)))
        say(row("Baseline: always long", baseline_real(gold, cost, args.horizon, half)))

    # ---- search on the first half only
    combos = list(itertools.product(st.GRID["corr_len"], st.GRID["move_len"], st.GRID["level"],
                                    st.GRID["horizon"], ("follow", "fade")))
    say()
    say(f"4. SEARCHING {len(combos)} SETTINGS ON THE FIRST HALF ONLY...")
    cache, rows = {}, []
    for corr_len, move_len, level, horizon, mode in combos:
        if (corr_len, move_len) not in cache:
            cache[(corr_len, move_len)] = st.net_pressure(df, corr_len, move_len)
        m, _ = st.signal_moves(gold, cache[(corr_len, move_len)], level, horizon)
        m = in_half(m, first)
        s = stats_real(m if mode == "follow" else -m, cost)
        rows.append({"corr_len": corr_len, "move_len": move_len, "level": level,
                     "horizon": horizon, "mode": mode, **s})
    grid = pd.DataFrame(rows)
    grid.to_csv(RESULTS_DIR / "mt5_test_grid.csv", index=False)
    ok = grid[grid["signals"] >= st.MIN_SIGNALS].sort_values("t_stat", ascending=False)
    if ok.empty:
        say("  No setting produced enough signals on the first half.")
    else:
        say(f"  Top 5 of {len(ok)} settings with {st.MIN_SIGNALS}+ signals (first half):")
        for _, r in ok.head(5).iterrows():
            say(row(f"corr {r.corr_len}, move {r.move_len}, lvl {r.level}, h {r.horizon}, "
                    f"{r['mode']}", r))
        n_good = int((ok["t_stat"] > 2).sum())
        say(f"  {n_good} of {len(ok)} settings had t > 2; roughly "
            f"{max(1, round(0.025 * len(ok)))} would by pure luck.")

        best = ok.iloc[0]
        sign = 1 if best["mode"] == "follow" else -1
        bm, _ = st.signal_moves(gold, cache[(best.corr_len, best.move_len)], best.level,
                                int(best.horizon))
        test = stats_real(sign * in_half(bm, second), cost)
        say()
        say("5. OUT-OF-SAMPLE TEST: best first-half setting, run once on the unseen second half")
        say(st.HEADER)
        say(row("First half (chosen here)", best))
        say(row("Second half (never seen)", test))
        say(row("Baseline: always long, 2nd half",
                baseline_real(gold, cost, int(best.horizon), second)))
        say(f"  Setting: corr {best.corr_len}, move {best.move_len}, lvl {best.level}, "
            f"h {int(best.horizon)}, {best['mode']}")
        say()
        say(f"VERDICT: {st.verdict(test)}")

    (RESULTS_DIR / "mt5_test_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/test1_driver_signal/mt5_test_report.txt, results/test1_driver_signal/mt5_test_grid.csv, "
          "results/test1_driver_signal/mt5_spread_by_time.png, results/test1_driver_signal/mt5_spread_by_time.csv")


if __name__ == "__main__":
    main()
