"""How does gold trade after US data releases? (IC Markets data via MT5)

US economic data comes out at fixed New York times:
    08:30  CPI, jobs report (NFP), PPI, retail sales, jobless claims
    10:00  ISM surveys, JOLTS, consumer sentiment
    14:00  FOMC decisions (with the press conference after), Fed minutes
A release shows up as an unusually big 5-minute move at exactly that time,
so this script finds the events FROM THE PRICE DATA: on each day it measures
gold's move in the first 5 minutes after each slot and compares it with the
usual size of that slot's move. A move at least Z times the usual size counts
as an event. Every detected event is saved, so you can check them against a
news calendar.

The question: after the first few minutes, does gold CARRY ON in the same
direction (follow) or SNAP BACK (fade)? Every trade pays the real IC Markets
spread at entry, your commission, and extra slippage for news conditions.

The same honest test as before:
  A. A TEXTBOOK RULE fixed before looking at any data
     (08:30, wait 5 minutes, follow the move, hold 60 minutes, Z >= 2).
  B. A search of 216 rules on the FIRST HALF only.
  C. The best of those, run ONCE on the unseen SECOND HALF.

Run:        py strategies/event_test.py
Options:    py strategies/event_test.py --platform mt5     if you'd trade in MT5
            py strategies/event_test.py --slippage 0.20    news slippage, $ per oz (default 0.10)
            py strategies/event_test.py --help
"""

import argparse
import itertools
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import mt5_test as mt      # MT5 connection, time conversion, costs
import signal_test as st   # report formatting and verdict

HERE = Path(__file__).resolve().parents[1]   # the project folder: data/ and results/test2_news_events/ live there
RESULTS_DIR = HERE / "results" / "test2_news_events"

SLOTS = {"08:30": "CPI, jobs, PPI, retail sales, claims",
         "10:00": "ISM, JOLTS, consumer sentiment",
         "14:00": "FOMC decisions, Fed minutes"}
WINDOWS = [5, 10, 15]          # minutes to wait after the release before entering
HOLDS = [15, 30, 60, 120]      # minutes to hold the trade
Z_LEVELS = [1.5, 2.0, 3.0]     # how unusual the first 5-minute move must be
TEXTBOOK = {"slot": "08:30", "window": 5, "hold": 60, "z": 2.0, "mode": "follow"}
PATH_OFFSETS = list(range(-30, 125, 5))   # minutes around the release, for the chart
Z_LOOKBACK = 60                # past days used to judge a slot's "usual" move


# ---------------------------------------------------------------- events
def build_events(m5):
    """One row per (day, slot): the reaction, forward moves and entry costs."""
    et_index = m5.index.tz_localize("UTC").tz_convert("America/New_York")
    pos = {ts: i for i, ts in enumerate(et_index)}
    close = m5["close"].to_numpy()
    spread = m5["spread_usd"].to_numpy()
    five = pd.Timedelta(minutes=5)

    rows = []
    for day in sorted(set(et_index.date)):
        if pd.Timestamp(day).weekday() >= 5:
            continue
        for slot in SLOTS:
            t0 = pd.Timestamp(f"{day} {slot}", tz="America/New_York")
            pre = pos.get(t0 - five)                 # bar that closes as the release hits
            if pre is None:
                continue
            row = {"time_et": t0, "slot": slot, "pre_price": close[pre]}
            for w in WINDOWS:
                last = pos.get(t0 + pd.Timedelta(minutes=w) - five)   # last bar of the window
                row[f"react_{w}"] = close[last] - close[pre] if last is not None else np.nan
                row[f"entry_{w}"] = close[last] if last is not None else np.nan
                row[f"spread_{w}"] = spread[last] if last is not None else np.nan
                for h in HOLDS:
                    ex = pos.get(t0 + pd.Timedelta(minutes=w + h) - five) if last is not None else None
                    row[f"fwd_{w}_{h}"] = close[ex] - close[last] if ex is not None else np.nan
            for off in PATH_OFFSETS:
                p = pos.get(t0 + pd.Timedelta(minutes=off) - five)
                row[f"path_{off}"] = close[p] - close[pre] if p is not None else np.nan
            rows.append(row)

    ev = pd.DataFrame(rows)
    if ev.empty:
        raise SystemExit("No release slots found in the data. Load more M5 history in MT5.")
    # How unusual was the first 5-minute move, versus that slot's recent typical move?
    ev = ev.sort_values("time_et")
    ev["abs5"] = ev["react_5"].abs()
    typical = (ev.groupby("slot")["abs5"]
                 .transform(lambda s: s.shift(1).rolling(Z_LOOKBACK, min_periods=20).median()))
    ev["z"] = ev["abs5"] / typical.where(typical > 0)
    ev.index = ev["time_et"].dt.tz_convert("UTC").dt.tz_localize(None)
    return ev


def rule_trades(ev, slot, window, hold, zmin, mode, commission, slippage, contract):
    """Signed $ move and real cost for every trade a rule would have taken."""
    e = ev[(ev["slot"] == slot) & (ev["z"] >= zmin)]
    direction = np.sign(e[f"react_{window}"])
    e = e[direction != 0]
    direction = direction[direction != 0]
    sign = 1 if mode == "follow" else -1
    moves = (sign * direction * e[f"fwd_{window}_{hold}"]).dropna()
    costs = (e[f"spread_{window}"] + mt.commission_per_oz(e[f"entry_{window}"], commission[0],
                                                          commission[1], contract) + slippage)
    return moves, costs


# ---------------------------------------------------------------- chart
def plot_paths(ev, split, out_path):
    e = ev[(ev["slot"] == "08:30") & (ev["z"] >= 2.0)].copy()
    d = np.sign(e["react_5"])
    e = e[d != 0]
    d = d[d != 0]
    cols = [f"path_{o}" for o in PATH_OFFSETS]
    signed = e[cols].mul(d, axis=0)
    fig, ax = plt.subplots(figsize=(11, 5))
    for mask, name, colour in ((signed.index < split, "First half", "#257de0"),
                               (signed.index >= split, "Second half", "#f47230")):
        part = signed[mask]
        if len(part) == 0:
            continue
        mean = part.mean()
        ax.plot(PATH_OFFSETS, mean.values, color=colour, linewidth=2)
        ax.annotate(f"{name} ({len(part)} events)", (PATH_OFFSETS[-1], mean.values[-1]),
                    xytext=(6, 0), textcoords="offset points", color="#191919",
                    fontsize=9, va="center")
    ax.axhline(0, color="#c2c2c2", linewidth=1)
    ax.axvline(0, color="#878787", linewidth=1, linestyle="--")
    ax.axvline(5, color="#878787", linewidth=1, linestyle=":")
    ax.set_title("Gold after big 08:30 New York releases, in the direction of the first "
                 "5-minute move", loc="left", fontsize=12, color="#191919")
    ax.set_xlabel("Minutes from release (dashed: release, dotted: first 5 minutes done)",
                  color="#666666")
    ax.set_ylabel("$ per oz from pre-release price", color="#666666")
    ax.grid(axis="y", color="#e7e7e7", linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#c2c2c2")
    ax.tick_params(colors="#666666")
    fig.tight_layout()
    fig.subplots_adjust(right=0.80)
    fig.savefig(out_path, dpi=150, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", choices=["tradingview", "mt5"], default="tradingview")
    ap.add_argument("--account", choices=["raw", "standard"], default="raw")
    ap.add_argument("--slippage", type=float, default=0.10,
                    help="extra $/oz per trade for news conditions (default 0.10)")
    ap.add_argument("--server-offset", type=int, default=None)
    ap.add_argument("--m5-bars", type=int, default=300000, help="how many 5-minute bars to request")
    args = ap.parse_args()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    out = []
    def say(line=""):
        print(line)
        out.append(line)

    mt.connect()
    try:
        symbol, info = mt.find_gold()
        m5 = None
        # MT5 can refuse a request bigger than the history it holds: step down until it works
        for count in sorted({args.m5_bars, 200000, 100000, 80000, 50000}, reverse=True):
            if count > args.m5_bars:
                continue
            try:
                m5 = mt.fetch_bars(symbol, mt.mt5.TIMEFRAME_M5, count, info.point, args.server_offset)
                break
            except SystemExit:
                print(f"  MT5 couldn't supply {count} five-minute bars, trying fewer...")
        if m5 is None:
            raise SystemExit("MT5 returned no 5-minute history. Open an XAUUSD M5 chart in MT5, "
                             "press Home a few times, then run again.")
    finally:
        mt.mt5.shutdown()
    commission = (args.platform, args.account)
    contract = info.trade_contract_size

    ev = build_events(m5)
    split = m5.index[len(m5) // 2]
    say(f"\nIC Markets {symbol} 5-minute data: {m5.index[0]:%d %b %Y} to {m5.index[-1]:%d %b %Y}")
    say(f"First half until {split:%d %b %Y}, second half after. Costs: {args.account} account via "
        f"{args.platform}, real spread at entry + commission + ${args.slippage:.2f} news slippage.")

    # ---- what was detected
    say()
    say("1. DETECTED RELEASES (first 5-minute move at least 2x that slot's usual size)")
    for slot, what in SLOTS.items():
        e = ev[(ev["slot"] == slot) & (ev["z"] >= 2)]
        quiet = ev[(ev["slot"] == slot) & (ev["z"] < 1)]
        say(f"  {slot} New York ({what}): {len(e)} events, typical first-5-minute move "
            f"${e['abs5'].median():.2f} vs ${quiet['abs5'].median():.2f} on quiet days")
    big = ev[ev["z"] >= 2].copy()
    big["time_uk"] = big["time_et"].dt.tz_convert("Europe/London").dt.strftime("%Y-%m-%d %H:%M")
    big["time_ny"] = big["time_et"].dt.strftime("%Y-%m-%d %H:%M")
    big[["time_ny", "time_uk", "slot", "react_5", "z"]].round(2).to_csv(
        RESULTS_DIR / "event_list.csv", index=False)
    say("  Full list saved to results/test2_news_events/event_list.csv - check a few against a news calendar.")

    # ---- what usually happens next (description only)
    say()
    say("2. WHAT GOLD DID NEXT, after big 08:30 moves (z >= 2), whole period, before costs")
    say("   $ per oz in the direction of the first move: + means it carried on, - means it snapped back")
    say(f"   {'wait':<8}" + "".join(f"{'hold ' + str(h) + 'm':>16}" for h in HOLDS))
    for w in WINDOWS:
        cells = []
        for h in HOLDS:
            m, _ = rule_trades(ev, "08:30", w, h, 2.0, "follow", commission, 0, contract)
            if len(m) > 1:
                t = m.mean() / (m.std(ddof=1) / np.sqrt(len(m)))
                cells.append(f"${m.mean():+6.2f} (t{t:+.1f})")
            else:
                cells.append("n/a")
        say(f"   {str(w) + 'm':<8}" + "".join(f"{c:>16}" for c in cells))
    say("   This table describes the whole period. Don't pick settings from it: that's what")
    say("   the first-half / second-half test below is for.")

    in_half = lambda s, a, b: s[(s.index >= a) & (s.index < b)]
    end = m5.index[-1] + pd.Timedelta(minutes=5)

    def evaluate(rule, a, b):
        m, c = rule_trades(ev, rule["slot"], rule["window"], rule["hold"], rule["z"],
                           rule["mode"], commission, args.slippage, contract)
        return mt.stats_real(in_half(m, a, b), c)

    def row(label, s):
        line = st.fmt_row(label, s)
        if s["signals"] and pd.notna(s.get("avg_cost", np.nan)):
            line += f"   cost ${s['avg_cost']:.2f}"
        return line

    # ---- A. textbook rule
    say()
    say("A. TEXTBOOK RULE, fixed in advance: 08:30, wait 5 min, FOLLOW the move, hold 60 min, z >= 2")
    say(st.HEADER)
    say(row("First half", evaluate(TEXTBOOK, m5.index[0], split)))
    say(row("Second half", evaluate(TEXTBOOK, split, end)))
    say(row("Whole period", evaluate(TEXTBOOK, m5.index[0], end)))

    # ---- B. search on first half
    combos = list(itertools.product(SLOTS, WINDOWS, HOLDS, Z_LEVELS, ("follow", "fade")))
    say()
    say(f"B. SEARCHING {len(combos)} RULES ON THE FIRST HALF ONLY...")
    rows = []
    for slot, w, h, z, mode in combos:
        rule = {"slot": slot, "window": w, "hold": h, "z": z, "mode": mode}
        rows.append({**rule, **evaluate(rule, m5.index[0], split)})
    grid = pd.DataFrame(rows)
    grid.to_csv(RESULTS_DIR / "event_test_grid.csv", index=False)
    min_n = 20
    ok = grid[grid["signals"] >= min_n].sort_values("t_stat", ascending=False)
    if ok.empty:
        say(f"  No rule had {min_n}+ trades in the first half. Load more M5 history in MT5 "
            "(press Home on an XAUUSD M5 chart) and run again.")
    else:
        say(f"  Top 5 of {len(ok)} rules with {min_n}+ trades (first half):")
        for _, r in ok.head(5).iterrows():
            say(row(f"{r.slot}, wait {r.window}m, hold {r.hold}m, z{r.z}, {r['mode']}", r))
        say(f"  {int((ok['t_stat'] > 2).sum())} of {len(ok)} rules had t > 2; roughly "
            f"{max(1, round(0.025 * len(ok)))} would by pure luck.")

        # ---- C. out-of-sample
        best = ok.iloc[0]
        rule = {k: best[k] for k in ("slot", "window", "hold", "z", "mode")}
        test = evaluate(rule, split, end)
        say()
        say("C. OUT-OF-SAMPLE TEST: the best first-half rule, run once on the unseen second half")
        say(st.HEADER)
        say(row("First half (chosen here)", best))
        say(row("Second half (never seen)", test))
        say(f"  Rule: {best.slot} New York, wait {best.window} min, {best['mode']} the move, "
            f"hold {best.hold} min, z >= {best.z}")
        say()
        say(f"VERDICT: {st.verdict(test)}")

    plot_paths(ev, split, RESULTS_DIR / "event_paths.png")
    (RESULTS_DIR / "event_test_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/test2_news_events/event_test_report.txt, results/test2_news_events/event_test_grid.csv, "
          "results/test2_news_events/event_list.csv, results/test2_news_events/event_paths.png")


if __name__ == "__main__":
    main()
