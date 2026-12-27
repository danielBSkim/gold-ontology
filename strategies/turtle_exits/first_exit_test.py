"""Can the 24-hour Turtle keep more of its big open profits? (private study, reads saved prices, never trades)

    py exit_test.py          needs MetaTrader 5 open: it reads contract details only

RULES, WRITTEN BEFORE THE FIRST RUN (23 Dec 2026)
Same entries, adds, 2 ATR stop, 4 ATR trailing stop and costs as the 24-hour system. Only the exit changes,
and only once the open profit of the full four-unit position has reached 8R. (8R: that is what a full
position hands back with the present trailing stop, so below it a trade can still end as a loss.)

    half     From 8R up, never give back more than half of the best open profit. The normal trailing stop
             still applies, and takes over by itself above about 16R.
    tight3   From 8R up, trail 3 ATR behind the best price instead of 4.
    tight2   From 8R up, trail 2 ATR behind the best price instead of 4.
    sell2    Sell two of the four units at 8R. The other two keep the present trailing stop.
    tp15     For comparison only: sell everything at 15R. Expected to cut off the big wins.

Stops move at the hourly close, as now. Orders fill at their level, or at the open after a gap.

Where it is judged
    A  gold, Bitcoin, Brent opened from 1 Jan 2023: the trades where the problem was noticed
    B  the same markets before 2023: not used to think of these ideas
    C  silver and the Nasdaq, whole history: not used to think of these ideas

An idea PASSES only if all of these hold against the present exit:
    1  higher total R in A, in B and in C
    2  higher monthly Sharpe in A, in B and in C
    3  higher total R in A+B with the higher spread assumption of the daily tests
    4  the 30 biggest wins in A+B add up to at least 90% of what they do now
"Problem trades" = best open profit of 8R or more, closed below +3R. Reported, not part of the pass rule.
Every idea is also run with 6R and 12R in place of 8R, only to see if the result depends on the exact
number. No version is picked from those. Overnight fees count every night held, for all versions (the
original code stops at four nights, which would favour long holds).
"""
import sys
import time
import types
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
sys.dont_write_bytecode = True

MAIN, EXTRA = ["gold", "btc", "brent"], ["silver", "us100"]
FIELDS = ("swap_mode", "swap_long", "swap_short", "point", "trade_contract_size", "swap_rollover3days")
HIGHER = {"gold": .0002, "btc": .0006, "brent": .0005}
SPLIT = pd.Timestamp("2023-01-01")
IDEAS = {"half": dict(lock=0.5), "tight3": dict(tight=3.0), "tight2": dict(tight=2.0), "sell2": dict(sell=2)}
VERSIONS = {"now": {}, **{f"{k}@{a}": dict(v, at=float(a)) for k, v in IDEAS.items() for a in (8, 6, 12)},
            "tp15": dict(sell=4, at=15.0)}


# ---------------------------------------------------------------- the simulator with exit options
def patched():
    """The repo's own simulator, with the exit options added. Every replacement must match exactly once."""
    src = (REPO / "turtle.py").read_text(encoding="utf-8")

    def rep(old, new):
        nonlocal src
        assert src.count(old) == 1, (src.count(old), old)
        src = src.replace(old, new)

    rep('            st["trail"] = st["best"] - st["d"] * trail_x * st["N0"]\n',
        '            st["trail"] = trail_level()\n')
    rep('    def end_candle(price):\n', '''    X = s.get("exit") or {}
    X_at, X_lock, X_tight, X_sell = X.get("at"), X.get("lock"), X.get("tight"), X.get("sell")

    def trail_level():
        d, N0, best, us = st["d"], st["N0"], st["best"], st["units"]
        lvl = best - d * trail_x * N0
        if (X_lock or X_tight) and len(us) == max_u:
            avg = sum(u[0] for u in us) / len(us)
            if len(us) * d * (best - avg) / (stop_n * N0) >= X_at:
                other = avg + X_lock * (best - avg) if X_lock else best - d * X_tight * N0
                lvl = max(lvl, other) if d == 1 else min(lvl, other)
        return lvl

    def sell_level():
        """Price where the full position is X_at R in profit, if units are still to be sold there."""
        us = st["units"]
        if not X_sell or st.get("sold") or len(us) < max_u:
            return None
        return sum(u[0] for u in us) / len(us) + st["d"] * X_at * stop_n * st["N0"] / len(us)

    def end_candle(price):
''')
    rep('''                cur = px
        # 5. best price since entry (for the trailing stop)
''', '''                cur = px
        if X_sell and st["d"] == sg:
            lvl = sell_level()
            if lvl is not None and sg * cur < sg * lvl <= sg * b:
                px = fill(lvl)
                st["best"] = max(st["best"], px) if sg == 1 else min(st["best"], px)
                if X_sell >= max_u:
                    close_out(k, px, "target")
                    flags["real_closed"] = True
                    return
                st["sold"] = (midx[k], px)
        # 5. best price since entry (for the trailing stop)
''')
    rep('                st["best"], st["trail"] = px, None\n',
        '                st["best"], st["trail"], st["sold"] = px, None, None\n')
    rep('''        d, units = st["d"], st["units"]
        trades.append(''', '''        d, units = st["d"], st["units"]
        sold = st.get("sold")
        ends = [sold if (sold and i < X_sell) else (midx[k], px) for i in range(len(units))]
        avg_ = sum(u[0] for u in units) / len(units)
        trades.append(''')
    rep('                           gross=sum(d * (px - u[0]) for u in units),\n',
        '                           gross=sum(d * (e[1] - u[0]) for u, e in zip(units, ends)), ends=[e[0] for e in ends],\n'
        '                           peak_r=len(units) * d * (st["best"] - avg_) / (stop_n * st["N0"]),\n')
    # the shortcut for quiet candles must not jump over the selling price
    rep('''        else:
            up, dn = min(eh[j], fh[j]), max(el[j], fl[j])
        if use_filter:
''', '''        else:
            up, dn = min(eh[j], fh[j]), max(el[j], fl[j])
        if X_sell and d != 0:
            lvl = sell_level()
            if lvl is not None:
                up, dn = (min(up, lvl), dn) if d == 1 else (up, max(dn, lvl))
        if use_filter:
''')
    m = types.ModuleType("turtle_exits")
    m.__file__ = str(REPO / "turtle.py")
    exec(compile(src, "turtle_exits", "exec"), m.__dict__)
    return m


def nights(start, end, triple_py):
    """Swap nights between two server times: Monday to Friday nights, one of them counted three times."""
    a, b = pd.DatetimeIndex(start).normalize(), pd.DatetimeIndex(end).normalize()
    total = np.zeros(len(a))
    for k in range(int((b - a).days.max()) + 1 if len(a) else 0):
        day = a + pd.Timedelta(days=k)
        wd = np.asarray(day.weekday)
        total += np.asarray(day < b) * np.where(wd <= 4, np.where(wd == triple_py, 3, 1), 0)
    return total


def full_swap(t, info):
    import ote_scalper as sc
    long_, short_ = sc.swap_per_oz(info, 1.0, 1), sc.swap_per_oz(info, 1.0, -1)
    u = t[["direction", "fills", "ends"]].explode(["fills", "ends"])
    if long_ is None or short_ is None:
        return np.zeros(len(t))
    per = np.where(u["direction"] > 0, long_, short_)
    if info.swap_mode in (5, 6):
        per = per * np.array([f[1] for f in u["fills"]])
    n = nights([f[0] for f in u["fills"]], u["ends"], (info.swap_rollover3days - 1) % 7)
    return pd.Series(per * n, index=u.index).groupby(level=0).sum()


def job(a):
    market, name, comm, info = a
    import turtle as tt
    te, info = patched(), SimpleNamespace(**info)
    m1 = pd.read_pickle(OUT / f"_m1_{market}.pkl")
    s = dict(tt.SETTINGS, trail_atr=4.0, intraday=False, s2_entry=24)
    t, _ = te.simulate(m1, "1h", dict(s, exit=VERSIONS[name]), 2, info, comm)
    same = None
    if name == "now":                       # proof: without an option, identical to the repo's simulator
        o, _ = tt.simulate(m1, "1h", s, 2, info, comm)
        cols = ["time", "exit_time", "direction", "units", "entry", "exit", "gross", "cost", "swap", "net", "r_net"]
        same = len(o) == len(t) and all((o[c].to_numpy() == t[c].to_numpy()).all() for c in cols)
    t = t[t["exit_reason"] != "end of data"].copy()
    risk = 2 * t["n"]
    t["r_old_fee"] = t["r_net"]
    t["swap"] = full_swap(t, info)
    t["r"] = (t["gross"] - t["cost"] + t["swap"]) / risk
    t["r_high"] = (t["gross"] + t["swap"]) / risk - t["units"] * t["entry"] / risk * HIGHER.get(market, np.nan)
    return t.drop(columns=["fills", "ends"]).assign(market=market, version=name), (market, same)


# ---------------------------------------------------------------- report
def row(t, col="r"):
    t = t.sort_values("exit_time")
    r = t[col].to_numpy()
    c = np.r_[0, r.cumsum()]
    m = t.groupby(t["exit_time"].dt.to_period("M"))[col].sum()
    m = m.reindex(pd.period_range(t["exit_time"].min(), t["exit_time"].max(), freq="M"), fill_value=0.0)
    high = t["peak_r"] >= 8
    return {"trades": len(r), "win %": 100 * (r > 0).mean(), "avg R": r.mean(), "total R": r.sum(),
            "avg win": r[r > 0].mean(), "max DD": (np.maximum.accumulate(c) - c).max(),
            "monthly Sharpe": m.mean() / m.std() * 12 ** .5, "best 30": np.sort(r)[-30:].sum(), "best": r.max(),
            "wins over 20R": int((r > 20).sum()), "reached 8R": int(high.sum()),
            "problem trades": int((high & (t[col] < 3)).sum()), "avg R of those at 8R": r[high.to_numpy()].mean()}


def main():
    import turtle as tt
    clock, jobs, infos = time.time, [], {}
    for m in MAIN + EXTRA:
        time.time = lambda: 0.0             # use the saved candles whatever their age: no download
        try:
            m1, comm, info = tt.load_market(m, tt.SETTINGS)
        finally:
            time.time = clock
        m1.to_pickle(OUT / f"_m1_{m}.pkl")
        infos[m] = {k: getattr(info, k) for k in FIELDS}
        print(f"{m}: {len(m1):,} candles {m1.index[0]:%d %b %Y} to {m1.index[-1]:%d %b %Y}, commission {comm}, {infos[m]}")
        jobs += [(m, v, comm, infos[m]) for v in VERSIONS]
        del m1
    try:
        with Pool(5, maxtasksperchild=4) as p:
            res = p.map(job, jobs, chunksize=1)
    finally:
        for m in MAIN + EXTRA:
            (OUT / f"_m1_{m}.pkl").unlink(missing_ok=True)
    print("\nIdentical to the original simulator:", {m: s for _, (m, s) in res if s is not None})
    t = pd.concat([x for x, _ in res], ignore_index=True)
    t.to_pickle(OUT / "exit_trades.pkl")
    main_, c = t[t["market"].isin(MAIN)], t[t["market"].isin(EXTRA)]
    now = main_[main_["version"] == "now"]
    print("Check, original fee rule: from 2023", now[now.time >= SPLIT]["r_old_fee"].agg(["size", "mean", "sum"]).round(3).to_dict())
    parts = {"A. 2023 ON": main_[main_["time"] >= SPLIT], "B. BEFORE 2023": main_[main_["time"] < SPLIT],
             "C. SILVER AND NASDAQ": c, "A+B, HIGHER SPREAD": main_, "A+B": main_}
    pd.set_option("display.width", 250)
    tabs = {}
    for k, x in parts.items():
        col = "r_high" if "HIGHER" in k else "r"
        tabs[k] = pd.DataFrame({v: row(x[x["version"] == v], col) for v in VERSIONS}).T
        print(f"\n{k}\n{tabs[k].round(2).to_string()}")
    print("\nTOTAL R BY MARKET\n" + t.pivot_table(index="version", columns="market", values="r", aggfunc="sum")
          .reindex(VERSIONS).round(0).to_string())
    print("\nTOTAL R BY YEAR OPENED, gold, Bitcoin, Brent\n" + main_.assign(y=main_["time"].dt.year).pivot_table(
        index="version", columns="y", values="r", aggfunc="sum").reindex(VERSIONS).round(0).to_string())
    print("\nPASS RULE")
    for v in VERSIONS:
        if v == "now":
            continue
        g = lambda k, f: tabs[k].loc[v, f] > tabs[k].loc["now", f]
        abc = list(parts)[:3]
        keep = tabs["A+B"].loc[v, "best 30"] / tabs["A+B"].loc["now", "best 30"]
        ok = [all(g(k, "total R") for k in abc), all(g(k, "monthly Sharpe") for k in abc),
              g("A+B, HIGHER SPREAD", "total R"), keep >= .9]
        tag = "" if v.endswith("@8") else "   (context only)"
        print(f"  {v:<10} total R {ok[0]!s:<6} Sharpe {ok[1]!s:<6} higher spread {ok[2]!s:<6} keeps big wins {ok[3]!s:<6}"
              f"({keep:.0%})  -> {'PASS' if all(ok) else 'FAIL'}{tag}")
    print("\nHOW SURE? Change in total R against now, A+B, months resampled 10,000 times (95% range)")
    rng = np.random.default_rng(0)
    months = main_.assign(m=main_["exit_time"].dt.to_period("M")).pivot_table(
        index="m", columns="version", values="r", aggfunc="sum").fillna(0)
    for v in VERSIONS:
        if v != "now":
            d = (months[v] - months["now"]).to_numpy()
            b = d[rng.integers(0, len(d), (10000, len(d)))].sum(1)
            print(f"  {v:<10} {d.sum():+7.0f}R   {np.percentile(b, 2.5):+7.0f} to {np.percentile(b, 97.5):+7.0f}")


if __name__ == "__main__":
    main()
