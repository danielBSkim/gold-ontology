"""Asia session strategy: gold's first hour after the daily reopen.

The finding behind it: on IC Markets gold, most of the decade's rise happened during Asian
trading hours, and the hour after the daily reopen (about 23:00 UK) was the strongest.
Research has found the same pattern: gold rising during eastern trading hours, often
linked to Asian physical demand.

Rules (fixed before testing; change them in SETTINGS):
    Nights   Monday to Thursday nights (the Sunday-night weekend reopen is shown apart).
    Entry    Buy 5 minutes after the daily reopen, once the reopen's wide spreads have
             settled. Timed from the reopen itself, so daylight-saving changes can't move it.
    Exit     Sell 60 minutes after the reopen (about 00:00 UK). Variant: hold 8 hours
             (about 07:00 UK, the London open).
    Costs    The spread recorded on the entry candle plus MT5 commission. Neither version is
             held over the daily rollover, so there is no swap.
    Sizing   Shown two ways: a fixed 1 oz a night, and sized by a HAR volatility forecast
             so that one forecast SD of the window's move risks the same amount every night.
Checks
    1. Gold, by year and by half.   2. Volatility sizing.
    3. China closed: Chinese New Year week and Golden Week, when Shanghai doesn't trade.
       If Asian demand drives the effect, it should weaken on those nights.
    4. Silver (XAGUSD) with the same rules, a market the rules were never tuned on.

It only READS price data from MT5. It never places a trade.

Run (MT5 open on your demo account; gold minute data comes from backtest.py's cache):
    py strategies/asia_session.py           gold and silver
    py strategies/asia_session.py refresh   re-download the minute data
"""

import sys
import time

import numpy as np
import pandas as pd

import backtest as bt

OUT_DIR = bt.HERE / "results" / "explorations"   # this test's reports and trade lists

SETTINGS = {
    "entry_delay_min": 5,           # minutes after the reopen
    "exit_after_min": 60,           # main version
    "exit_long_min": 480,           # variant: 8 hours, about the London open
    "nights": (1, 2, 3, 4),         # server weekday of the reopen: Tue-Fri = Mon-Thu nights UK
    "platform": "mt5",
    "account": "raw",
    "zero_spread_fill": 0.05,
    "ltf_bars": 3000000,
    "risk_per_sd_pct": 0.25,        # vol sizing: one forecast SD of the window costs this % of the account
    "account_size": 10000.0,
    "har_min_days": 250,
}

# Shanghai Gold Exchange closures (approximate): Chinese New Year week and National Day
# Golden Week. Dates are Chinese New Year's Day; the week is taken as the eve to day 6.
CHINESE_NEW_YEAR = ["2018-02-16", "2019-02-05", "2020-01-25", "2021-02-12", "2022-02-01",
                    "2023-01-22", "2024-02-10", "2025-01-29", "2026-02-17"]
SILVER = ["XAGUSD", "XAGUSD.a", "SILVER"]


# ======================================================================
# Data
# ======================================================================
def fetch_silver(settings, refresh=False):
    cache = bt.HERE / "data" / "mt5_silver_1m.pkl"
    if cache.exists() and not refresh and time.time() - cache.stat().st_mtime < 86400:
        df = pd.read_pickle(cache)
        print(f"Using cached silver minute candles ({len(df):,})")
        return bt.clean_history(df, 1, settings, "silver 1m"), None
    import mt5_test as mt
    print("Downloading silver minute candles from MT5 (can take a couple of minutes)...")
    mt.connect()
    try:
        for symbol in SILVER:
            if mt.mt5.symbol_info(symbol) is not None:
                break
        else:
            print("  Silver not found in MT5; skipping the silver check")
            return None, None
        mt.mt5.symbol_select(symbol, True)
        info = mt.mt5.symbol_info(symbol)
        rates = None
        for count in (settings["ltf_bars"], 2000000, 1000000, 500000, 200000):
            rates = mt.mt5.copy_rates_from_pos(symbol, mt.mt5.TIMEFRAME_M1, 0, count)
            if rates is not None and len(rates):
                break
    finally:
        mt.mt5.shutdown()
    if rates is None or not len(rates):
        print("  MT5 returned no silver history; skipping the silver check")
        return None, None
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
    return bt.clean_history(df, 1, {**settings, "zero_spread_fill": fill}, "silver 1m"), info


# ======================================================================
# Trades
# ======================================================================
def reopens(m1):
    """Time of the first candle after each daily break (a gap of 30+ minutes)."""
    t = m1.index
    gap = (t.to_series().diff() >= pd.Timedelta(minutes=30)).to_numpy() & np.isin(np.asarray(t.hour), (0, 1, 2))      # the daily break ends around 01:00 server time
    return t[gap]


def price_at(m1, when):
    """Close of the last candle starting before `when` (the price at that moment), and
    its spread. NaN if there's no candle in the 10 minutes before."""
    t = m1.index
    pos = t.searchsorted(when, side="left") - 1
    ok = (pos >= 0)
    pos = np.clip(pos, 0, len(t) - 1)
    stale = (when - t[pos]) > pd.Timedelta(minutes=10)
    px = m1["close"].to_numpy()[pos].astype(float)
    sp = m1["spread_usd"].to_numpy()[pos].astype(float)
    px[~ok | stale] = np.nan
    return px, sp


def night_trades(m1, s, commission_fn, exit_min, delay_min=None, nights=None):
    delay = s["entry_delay_min"] if delay_min is None else delay_min
    nights = s["nights"] if nights is None else nights
    ro = reopens(m1)
    wd = np.asarray(ro.weekday)
    keep = np.isin(wd, nights)
    ro = ro[keep]
    entry_t = ro + pd.Timedelta(minutes=delay)
    exit_t = ro + pd.Timedelta(minutes=exit_min)
    if delay == 0:
        pos = m1.index.searchsorted(ro)
        e_px = m1["open"].to_numpy()[pos].astype(float)
        e_sp = m1["spread_usd"].to_numpy()[pos].astype(float)
    else:
        e_px, e_sp = price_at(m1, entry_t)
    x_px, _ = price_at(m1, exit_t)
    t = pd.DataFrame({"reopen": ro, "entry": e_px, "exit": x_px, "spread": e_sp})
    t = t.dropna()
    t["cost"] = t["spread"] + np.array([commission_fn(p) for p in t["entry"]])
    t["gross_bp"] = np.log(t["exit"] / t["entry"]) * 1e4
    t["gross_usd"] = t["exit"] - t["entry"]
    t["net_usd"] = t["gross_usd"] - t["cost"]
    t["net_bp"] = t["net_usd"] / t["entry"] * 1e4
    return t.set_index("reopen")


# ======================================================================
# Volatility forecast (HAR) for sizing
# ======================================================================
def har_window_sd(m1, s, delay_min, exit_min):
    """Forecast SD (in bp) of the entry-to-exit window for each night, made only with
    data before that night: HAR on log daily realised variance from 15-minute returns,
    times the past average share of a day's variance that falls in the window."""
    m15 = m1["close"].resample("15min").last().dropna()
    r = np.log(m15).diff().dropna()
    rv = (r ** 2).groupby(r.index.normalize()).sum()
    rv = rv[rv > 0]
    lrv = np.log(rv)
    X = pd.DataFrame({"d": lrv, "w": lrv.rolling(5).mean(), "m": lrv.rolling(22).mean()})
    # forecast for day D uses days up to D-1
    feats = X.shift(1)
    data = pd.concat([lrv.rename("y"), feats], axis=1).dropna()
    fc = pd.Series(np.nan, index=data.index)
    resid_var = pd.Series(np.nan, index=data.index)
    for i in range(s["har_min_days"], len(data), 22):
        tr = data.iloc[:i]
        Z = np.column_stack([np.ones(len(tr)), tr[["d", "w", "m"]]])
        b, *_ = np.linalg.lstsq(Z, tr["y"], rcond=None)
        res = tr["y"] - Z @ b
        te = data.iloc[i:i + 22]
        fc.iloc[i:i + 22] = np.column_stack([np.ones(len(te)), te[["d", "w", "m"]]]) @ b
        resid_var.iloc[i:i + 22] = res.var()
    rv_hat = np.exp(fc + resid_var / 2)                       # bias-corrected daily variance
    # share of each day's variance that falls inside the trading window
    ro = reopens(m1)
    lo, hi = ro + pd.Timedelta(minutes=delay_min), ro + pd.Timedelta(minutes=exit_min)
    csum = np.r_[0.0, np.cumsum(r.to_numpy() ** 2)]
    ia, ib = r.index.searchsorted(lo, side="left"), r.index.searchsorted(hi, side="left")
    win = pd.Series(csum[ib] - csum[ia], index=ro.normalize())
    win = win[~win.index.duplicated(keep="last")]
    share = (win / rv.reindex(win.index)).replace([np.inf, -np.inf], np.nan)
    share_past = share.expanding(min_periods=60).median().shift(1)   # only past nights
    sd_bp = np.sqrt(rv_hat.reindex(share_past.index) * share_past) * 1e4
    actual_bp = np.sqrt(win) * 1e4
    return sd_bp, actual_bp, (fc, data["y"])


# ======================================================================
# Report helpers
# ======================================================================
def nsum(t, col="net_bp"):
    x = t[col].dropna().to_numpy()
    if len(x) < 2:
        return dict(n=len(x))
    sd = x.std(ddof=1)
    per_year = len(x) / max((t.index[-1] - t.index[0]).days / 365.25, 1 / 12)
    return dict(n=len(x), win=(x > 0).mean(), avg=x.mean(), t=x.mean() / sd * np.sqrt(len(x)),
                sharpe=x.mean() / sd * np.sqrt(per_year), usd=t["net_usd"].mean() if "net_usd" in t else np.nan)


HEAD = f"  {'':<46}{'nights':>7}{'win':>6}{'avg bp':>9}{'avg $/oz':>10}{'t':>7}{'Sharpe':>8}"


def nfmt(name, r):
    if r.get("n", 0) < 2:
        return f"  {name:<46}{r.get('n', 0):>7}  (too few)"
    flag = "  (too few)" if r["n"] < 30 else ""
    usd = f"{r['usd']:>+10.2f}" if np.isfinite(r.get("usd", np.nan)) else f"{'':>10}"
    return f"  {name:<46}{r['n']:>7}{r['win']:>6.0%}{r['avg']:>+9.2f}{usd}{r['t']:>+7.1f}{r['sharpe']:>+8.2f}{flag}"


def in_china_holiday(dates):
    d = pd.DatetimeIndex(dates).normalize()
    mask = np.zeros(len(d), dtype=bool)
    for cny in CHINESE_NEW_YEAR:
        c = pd.Timestamp(cny)
        mask |= (d >= c - pd.Timedelta(days=1)) & (d <= c + pd.Timedelta(days=6))
    for y in range(2015, 2031):
        mask |= (d >= pd.Timestamp(f"{y}-10-01")) & (d <= pd.Timestamp(f"{y}-10-07"))
    return mask


def run(gold, s, contract_size=100.0, silver=None, silver_contract=5000.0):
    import mt5_test as mt
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    def say(line=""):
        print(line)
        out.append(line)

    comm = lambda px: mt.commission_per_oz(px, s["platform"], s["account"], contract_size)
    d0, x1, x8 = s["entry_delay_min"], s["exit_after_min"], s["exit_long_min"]
    main = night_trades(gold, s, comm, x1)
    long8 = night_trades(gold, s, comm, x8)
    if main.empty:
        say("No reopen nights found.")
        return
    split = main.index[0] + (main.index[-1] - main.index[0]) / 2

    say(f"\nASIA SESSION STRATEGY on IC Markets gold, {main.index[0]:%d %b %Y} to {main.index[-1]:%d %b %Y}")
    say(f"Rules: buy {d0} min after the daily reopen (about 23:{d0:02d} UK), sell {x1} min after it; "
        "Monday to Thursday nights.")
    say("Costs: recorded spread on the entry candle + MT5 commission. No swap (not held over the rollover).")
    say("Columns: nights traded, win rate, average return after costs (bp and $/oz at 1 oz), t-stat,")
    say("annualised Sharpe ratio (average / SD x sqrt(nights a year)).")
    say()
    say("1. GOLD")
    say(HEAD)
    say(nfmt("Main rule (reopen +5 min to +60 min)", nsum(main)))
    gross = main.assign(net_bp=main["gross_bp"], net_usd=main["gross_usd"])
    say(nfmt("  same, before costs", nsum(gross)))
    say(nfmt(f"  first half (to {split:%b %Y})", nsum(main[main.index < split])))
    say(nfmt("  second half", nsum(main[main.index >= split])))
    say(nfmt(f"Variant: hold {x8 // 60} hours (to about 07:00 UK)", nsum(long8)))
    say(nfmt("Buy at the reopen itself (spread artefact check)", nsum(night_trades(gold, s, comm, x1, delay_min=0))))
    say(nfmt("Sunday-night reopens only (weekend gap)", nsum(night_trades(gold, s, comm, x1, nights=(0,)))))
    say(f"  Average cost {main['cost'].mean():.2f} $/oz a night ({(main['cost'] / main['entry'] * 1e4).mean():.2f} bp).")
    say(" By year (main rule):")
    for y, g in main.groupby(main.index.year):
        say(nfmt(str(y), nsum(g)))
    say(" By night of the week (main rule):")
    names = {1: "Monday night", 2: "Tuesday night", 3: "Wednesday night", 4: "Thursday night"}
    for wd, g in main.groupby(main.index.weekday):
        say(nfmt(names.get(wd, str(wd)), nsum(g)))

    say()
    say("2. VOLATILITY SIZING (HAR forecast, made each night only from earlier data)")
    sd_bp, actual_bp, (fc, y) = har_window_sd(gold, s, d0, x1)
    sd_by_night = sd_bp[~sd_bp.index.duplicated(keep="last")]
    m = main.assign(sd_fc=sd_by_night.reindex(main.index.normalize()).to_numpy()).dropna(subset=["sd_fc", "net_bp"])
    okv = fc.notna()
    say(f"  Daily volatility forecast vs actual: correlation {np.corrcoef(fc[okv], y[okv])[0, 1]:.2f} on unseen days.")
    a = pd.concat([sd_bp.rename("f"), actual_bp.rename("a")], axis=1).dropna()
    if len(a) > 30:
        say(f"  Window SD forecast vs the window's actual move size: correlation {np.corrcoef(np.log(a['f']), np.log(a['a'] + 1e-9))[0, 1]:.2f}")
    if len(m):
        m["risk_units"] = m["net_bp"] / m["sd_fc"]               # profit per night in forecast SDs
        acct, risk = s["account_size"], s["risk_per_sd_pct"] / 100
        m["oz"] = (acct * risk) / (m["sd_fc"] / 1e4 * m["entry"])
        m["pnl_sized"] = m["oz"] * m["net_usd"]
        say(HEAD)
        say(nfmt("Fixed 1 oz a night (same nights)", nsum(m)))
        say(nfmt("Sized by forecast volatility (in forecast SDs)", nsum(m.assign(net_bp=m["risk_units"], net_usd=np.nan))))
        say(f"  With a {acct:,.0f} account risking {s['risk_per_sd_pct']}% per forecast SD: average "
            f"{m['oz'].median():.2f} oz a night (from {m['oz'].quantile(0.05):.2f} in busy markets to "
            f"{m['oz'].quantile(0.95):.2f} in calm ones), total profit {m['pnl_sized'].sum():+,.0f}, "
            f"worst night {m['pnl_sized'].min():+,.0f}, worst drawdown "
            f"{(m['pnl_sized'].cumsum() - m['pnl_sized'].cumsum().cummax()).min():+,.0f}.")
        say(" Sized version by year (profit in forecast SDs per night):")
        for y_, g in m.groupby(m.index.year):
            say(nfmt(str(y_), nsum(g.assign(net_bp=g["risk_units"], net_usd=np.nan))))

    say()
    say("3. WHEN CHINA IS CLOSED (Chinese New Year week and Golden Week)")
    say("   If Asian demand drives the effect, these nights should be weaker.")
    hol = in_china_holiday(main.index)
    say(HEAD)
    say(nfmt("Shanghai closed", nsum(main[hol])))
    say(nfmt("Shanghai open", nsum(main[~hol])))
    if hol.sum() >= 5:
        a_, b_ = main.loc[hol, "net_bp"], main.loc[~hol, "net_bp"]
        tdiff = (a_.mean() - b_.mean()) / np.sqrt(a_.var() / len(a_) + b_.var() / len(b_))
        say(f"  Difference {a_.mean() - b_.mean():+.2f} bp (t {tdiff:+.1f}). Few nights fall in these weeks, so")
        say("  only a large difference would be convincing.")

    if silver is not None and len(silver):
        say()
        say("4. SILVER, SAME RULES (a market the rules were never tuned on)")
        scomm = lambda px: mt.commission_per_oz(px, s["platform"], s["account"], silver_contract)
        sm = night_trades(silver, s, scomm, x1)
        say(HEAD)
        say(nfmt("Silver, main rule", nsum(sm)))
        say(nfmt("  same, before costs", nsum(sm.assign(net_bp=sm["gross_bp"], net_usd=sm["gross_usd"]))))
        say(nfmt(f"Silver, hold {x8 // 60} hours", nsum(night_trades(silver, s, scomm, x8))))
        say(" By year (silver, main rule):")
        for y_, g in sm.groupby(sm.index.year):
            say(nfmt(str(y_), nsum(g)))
        sm.round(4).to_csv(OUT_DIR / "asia_silver_trades.csv")

    main.round(4).to_csv(OUT_DIR / "asia_gold_trades.csv")
    plot(main, m if len(m) else None, OUT_DIR / "asia_equity.png")
    (OUT_DIR / "asia_report.txt").write_text("\n".join(out), encoding="utf-8")
    print("\nSaved: results/explorations/asia_report.txt, asia_gold_trades.csv, asia_equity.png")
    return main


def plot(main, sized, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(main.index, main["net_bp"].cumsum(), color="#257de0", linewidth=1.6, label="Gold, 1 oz a night (cumulative bp after costs)")
    ax.axhline(0, color="#c2c2c2", linewidth=0.8)
    ax.set_title("Asia session strategy: buy 5 min after the daily reopen, sell 1 hour after it", loc="left", fontsize=11)
    ax.set_ylabel("Cumulative return after costs (bp)")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#e7e7e7")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    refresh = "refresh" in [a.lower() for a in sys.argv[1:]]
    gold = bt.fetch_ltf("1m", {**bt.SETTINGS, **SETTINGS}, refresh)
    silver, sinfo = fetch_silver(SETTINGS, refresh)
    import mt5_test as mt
    mt.connect()
    try:
        symbol, info = mt.find_gold()
    finally:
        mt.mt5.shutdown()
    run(gold, SETTINGS, info.trade_contract_size, silver,
        sinfo.trade_contract_size if sinfo is not None else 5000.0)
