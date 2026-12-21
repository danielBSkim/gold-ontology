"""Proper test of the TradingView Gold Driver Dashboard signal, in Python.

Rebuilds the exact net-pressure logic from gold_drivers.pine on ~2 years of
free hourly data (Yahoo Finance), then tests it HONESTLY:

  1. Split the history in half by date.
  2. FIRST HALF (in-sample): try many settings and pick the best one.
     Both ways of trading it are tried: "follow" (trade with the signal)
     and "fade" (trade against it, i.e. bet on a snap-back).
  3. SECOND HALF (out-of-sample): test that ONE chosen setting once,
     on data it has never seen. This is the result that counts.

Your TradingView default settings are also reported on both halves.

Run it with:   py strategies/signal_test.py
Options:       py strategies/signal_test.py --cost 0.25      your round-trip cost, $ per oz
               py strategies/signal_test.py --refresh         re-download the data
               py strategies/signal_test.py --help            all options
"""

import argparse
import itertools
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yfinance as yf

HERE = Path(__file__).resolve().parents[1]   # the project folder: data/ and results/test1_driver_signal/ live there
DATA_FILE = HERE / "data" / "hourly_prices.csv"
RESULTS_DIR = HERE / "results" / "test1_driver_signal"

GOLD = ("Gold", ["GC=F"])  # COMEX gold futures: tracks IC Markets XAUUSD closely
# (name, Yahoo symbols to try in order, is_yield) - mirrors the Pine indicator
DRIVERS = [
    ("US dollar", ["DX-Y.NYB", "DX=F"], False),
    ("US 10y yield", ["^TNX"], True),
    ("US 2y yield (Fed)", ["2YY=F"], True),
    ("S&P 500", ["^GSPC", "ES=F"], False),
    ("Oil", ["CL=F"], False),
    ("VIX", ["^VIX"], False),
    ("Bitcoin", ["BTC-USD"], False),
]

# Settings searched on the first half
GRID = {
    "corr_len": [50, 100, 200],
    "move_len": [4, 12, 24],
    "level": [0.3, 0.5, 0.75, 1.0],
    "horizon": [1, 4, 8],
}
MIN_SIGNALS = 30
WEAK_CORR = 0.10


# ---------------------------------------------------------------- data
def download_one(symbols):
    for sym in symbols:
        try:
            raw = yf.download(sym, period="730d", interval="1h",
                              auto_adjust=True, progress=False)
        except Exception as e:  # network or Yahoo error: try the next symbol
            print(f"    {sym}: failed ({e})")
            continue
        if raw is None or raw.empty:
            print(f"    {sym}: no data")
            continue
        close = raw["Close"]
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        close.index = pd.to_datetime(close.index, utc=True).tz_convert(None)
        return sym, close.dropna()
    return None, None


def load_data(refresh=False):
    """Hourly closes for gold and every driver, aligned to gold's bars.
    Cached in data/hourly_prices.csv for a day so reruns are instant."""
    if DATA_FILE.exists() and not refresh and time.time() - DATA_FILE.stat().st_mtime < 86400:
        print(f"Using cached data from {DATA_FILE.name} (run with --refresh to re-download)")
        return pd.read_csv(DATA_FILE, index_col=0, parse_dates=True)

    print("Downloading ~2 years of hourly data from Yahoo Finance...")
    sym, gold = download_one(GOLD[1])
    if gold is None:
        raise SystemExit("Could not download gold prices, so there is nothing to test.")
    print(f"  Gold: {sym}, {len(gold)} bars")
    df = pd.DataFrame({"Gold": gold})
    for name, symbols, _ in DRIVERS:
        sym, s = download_one(symbols)
        if s is None:
            print(f"  WARNING: no data for {name}, it will be left out")
            continue
        # Like TradingView: when a market is closed, carry its last price forward
        s = s[~s.index.duplicated()]
        aligned = s.reindex(s.index.union(df.index)).ffill().reindex(df.index)
        df[name] = aligned
        print(f"  {name}: {sym}, {s.notna().sum()} bars")
    DATA_FILE.parent.mkdir(exist_ok=True)
    df.to_csv(DATA_FILE)
    return df


# ---------------------------------------------------------------- the indicator
def net_pressure(df, corr_len, move_len):
    """Exactly the Pine indicator's net pressure, bar by bar."""
    gold_chg = df["Gold"].pct_change(fill_method=None) * 100
    contribs = []
    for name, _, is_yield in DRIVERS:
        if name not in df:
            continue
        x = df[name]
        if is_yield:
            chg = x.diff() * 100
            move = (x - x.shift(move_len)) * 100
        else:
            chg = x.pct_change(fill_method=None) * 100
            move = (x / x.shift(move_len) - 1) * 100
        corr = gold_chg.rolling(corr_len).corr(chg).replace([np.inf, -np.inf], np.nan)
        sd = move.rolling(corr_len).std(ddof=0)          # Pine's ta.stdev is the population sd
        z = (move / sd.where(sd > 0)).replace([np.inf, -np.inf], np.nan)
        # As in Pine: a weak or missing correlation counts as zero push
        strong = corr.abs() >= WEAK_CORR
        contribs.append(pd.Series(np.where(strong, z * corr, 0.0), index=df.index))
    return pd.concat(contribs, axis=1).mean(axis=1, skipna=True)


def signal_moves(gold, pressure, level, horizon):
    """Gold's $ move over the next `horizon` bars after each FRESH signal,
    signed so that positive = the signal was right."""
    bull = (pressure > level) & (pressure.shift(1) <= level)
    bear = (pressure < -level) & (pressure.shift(1) >= -level)
    fwd = gold.shift(-horizon) - gold
    direction = pd.Series(0, index=gold.index).mask(bull, 1).mask(bear, -1)
    moves = (direction * fwd)[direction != 0].dropna()
    return moves, direction


def stats(moves, cost):
    n = len(moves)
    if n == 0:
        return {"signals": 0, "win_rate": np.nan, "avg_move": np.nan,
                "after_costs": np.nan, "t_stat": np.nan}
    avg = moves.mean()
    net = avg - cost
    sd = moves.std(ddof=1) if n > 1 else np.nan
    t = net / (sd / np.sqrt(n)) if n > 1 and sd > 0 else np.nan
    return {"signals": n, "win_rate": 100 * (moves > 0).mean(), "avg_move": avg,
            "after_costs": net, "t_stat": t}


def baseline(gold, horizon, start, end, cost):
    """Simply being long, sampled every `horizon` bars (no overlap)."""
    g = gold[(gold.index >= start) & (gold.index < end)]
    fwd = (g.shift(-horizon) - g).iloc[::horizon].dropna()
    return stats(fwd, cost)


# ---------------------------------------------------------------- report helpers
def fmt_row(label, s):
    if s["signals"] == 0:
        return f"  {label:<34} no signals"
    warn = "  (too few)" if s["signals"] < MIN_SIGNALS else ""
    t = "  n/a" if pd.isna(s["t_stat"]) else f"{s['t_stat']:>+5.1f}"
    return (f"  {label:<34} {s['signals']:>5}  {s['win_rate']:>5.0f}%  "
            f"${s['avg_move']:>+7.2f}  ${s['after_costs']:>+7.2f}  {t}{warn}")


HEADER = f"  {'':<34} {'n':>5}  {'win':>6}  {'avg':>8}  {'net':>8}  {'t':>5}"


def verdict(s):
    if s["signals"] < MIN_SIGNALS:
        return "TOO FEW SIGNALS to judge."
    if s["after_costs"] > 0 and s["t_stat"] > 2:
        return "PASSED: profitable after costs on unseen data, and unlikely to be luck. Worth testing on a demo account."
    if s["after_costs"] > 0:
        return "PROMISING BUT UNPROVEN: profitable after costs on unseen data, but it could still be luck (t below 2)."
    return "FAILED: it lost money on unseen data, so the first-half result was most likely luck."


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cost", type=float, default=0.30, help="round-trip cost per oz in $ (spread + commission)")
    ap.add_argument("--corr-len", type=int, default=100, help="your TradingView correlation window")
    ap.add_argument("--move-len", type=int, default=12, help="your TradingView move lookback")
    ap.add_argument("--level", type=float, default=0.5, help="your TradingView signal level")
    ap.add_argument("--horizon", type=int, default=4, help="your TradingView look-ahead (bars)")
    ap.add_argument("--refresh", action="store_true", help="re-download the data")
    args = ap.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    df = load_data(args.refresh)
    gold = df["Gold"]
    split = df.index[len(df) // 2]
    first, second = (df.index[0], split), (split, df.index[-1] + pd.Timedelta(hours=1))
    in_half = lambda m, half: m[(m.index >= half[0]) & (m.index < half[1])]

    out = []
    say = lambda line="": (print(line), out.append(line))
    say()
    say(f"Data: {df.index[0]:%d %b %Y} to {df.index[-1]:%d %b %Y}, {len(df)} hourly bars, "
        f"drivers: {', '.join(c for c in df.columns if c != 'Gold')}")
    say(f"First half (in-sample):      {first[0]:%d %b %Y} to {split:%d %b %Y}")
    say(f"Second half (out-of-sample): {split:%d %b %Y} to {df.index[-1]:%d %b %Y}")
    say(f"Cost per trade: ${args.cost:.2f}/oz.  n = signals, win = win rate, avg = $ move in "
        f"the signal's favour, net = after costs, t = |t| > 2 unlikely to be luck")

    # ---- 1. your TradingView settings, both halves
    say()
    say(f"1. YOUR TRADINGVIEW SETTINGS (corr {args.corr_len}, move {args.move_len}, "
        f"level {args.level}, look-ahead {args.horizon} bars)")
    p = net_pressure(df, args.corr_len, args.move_len)
    moves, direction = signal_moves(gold, p, args.level, args.horizon)
    for half_name, half in (("First half", first), ("Second half", second)):
        m = in_half(moves, half)
        d = in_half(direction, half)
        bull = m[d.reindex(m.index) == 1]
        bear = m[d.reindex(m.index) == -1]
        say(f" {half_name}:")
        say(HEADER)
        say(fmt_row("Bullish signals (follow)", stats(bull, args.cost)))
        say(fmt_row("Bearish signals (follow)", stats(bear, args.cost)))
        say(fmt_row("All signals, follow", stats(m, args.cost)))
        say(fmt_row("All signals, fade (snap-back)", stats(-m, args.cost)))
        say(fmt_row("Baseline: always long", baseline(gold, args.horizon, half[0], half[1], args.cost)))

    # ---- 2. search settings on the first half only
    say()
    combos = list(itertools.product(GRID["corr_len"], GRID["move_len"], GRID["level"],
                                    GRID["horizon"], ("follow", "fade")))
    say(f"2. SEARCHING {len(combos)} SETTINGS ON THE FIRST HALF ONLY...")
    cache, rows = {}, []
    for corr_len, move_len, level, horizon, mode in combos:
        key = (corr_len, move_len)
        if key not in cache:
            cache[key] = net_pressure(df, corr_len, move_len)
        m, _ = signal_moves(gold, cache[key], level, horizon)
        m = in_half(m, first)
        s = stats(m if mode == "follow" else -m, args.cost)
        rows.append({"corr_len": corr_len, "move_len": move_len, "level": level,
                     "horizon": horizon, "mode": mode, **s})
    grid = pd.DataFrame(rows)
    grid.to_csv(RESULTS_DIR / "signal_test_grid.csv", index=False)
    ok = grid[grid["signals"] >= MIN_SIGNALS].sort_values("t_stat", ascending=False)
    if ok.empty:
        say("  No setting produced enough signals. Try a lower --level.")
        return
    say(f"  Top 5 of {len(ok)} settings with {MIN_SIGNALS}+ signals (first half):")
    for _, r in ok.head(5).iterrows():
        label = f"corr {r.corr_len}, move {r.move_len}, lvl {r.level}, h {r.horizon}, {r['mode']}"
        say(fmt_row(label, r))
    n_good = int((ok["t_stat"] > 2).sum())
    say(f"  {n_good} of {len(ok)} settings had t > 2 on the first half. With this many tries,")
    say(f"  roughly {max(1, round(0.025 * len(ok)))} would look that good by pure luck.")

    # ---- 3. the out-of-sample test
    best = ok.iloc[0]
    say()
    say("3. OUT-OF-SAMPLE TEST: the single best first-half setting, run once on the second half")
    bp = cache[(best.corr_len, best.move_len)]
    bm, _ = signal_moves(gold, bp, best.level, int(best.horizon))
    sign = 1 if best["mode"] == "follow" else -1
    test_stats = stats(sign * in_half(bm, second), args.cost)
    label = (f"corr {best.corr_len}, move {best.move_len}, lvl {best.level}, "
             f"h {int(best.horizon)}, {best['mode']}")
    say(HEADER)
    say(fmt_row("First half (chosen here)", best))
    say(fmt_row("Second half (never seen)", test_stats))
    say(fmt_row("Baseline: always long, 2nd half",
                baseline(gold, int(best.horizon), second[0], second[1], args.cost)))
    say(f"  Setting: {label}")
    say()
    say(f"VERDICT: {verdict(test_stats)}")

    (RESULTS_DIR / "signal_test_report.txt").write_text("\n".join(out), encoding="utf-8")

    # ---- chart: cumulative $ per oz after costs, chosen setting vs your settings
    fig, ax = plt.subplots(figsize=(11, 5))
    for series, name, colour in (
        (sign * bm - args.cost, f"Best first-half setting ({best['mode']})", "#257de0"),
        (moves - args.cost, "Your TradingView settings (follow)", "#f47230"),
    ):
        cum = series.cumsum()
        ax.plot(cum.index, cum.values, color=colour, linewidth=2, label=name)
        ax.annotate(name, (cum.index[-1], cum.values[-1]), xytext=(6, 0),
                    textcoords="offset points", color="#191919", fontsize=9, va="center")
    ax.axvline(split, color="#878787", linestyle="--", linewidth=1)
    ax.text(split, ax.get_ylim()[1], "  second half: never seen when choosing",
            color="#666666", fontsize=9, va="top")
    ax.axhline(0, color="#c2c2c2", linewidth=1)
    ax.set_title("Cumulative gain per ounce after costs, one trade per signal", loc="left",
                 fontsize=12, color="#191919")
    ax.set_ylabel("$ per oz", color="#666666")
    ax.grid(axis="y", color="#e7e7e7", linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#c2c2c2")
    ax.tick_params(colors="#666666")
    fig.tight_layout()
    fig.subplots_adjust(right=0.78)
    fig.savefig(RESULTS_DIR / "signal_test_equity.png", dpi=150, facecolor="white")
    plt.close(fig)
    print("\nSaved: results/test1_driver_signal/signal_test_report.txt, results/test1_driver_signal/signal_test_grid.csv, "
          "results/test1_driver_signal/signal_test_equity.png")


if __name__ == "__main__":
    main()
