"""Turtle test: enter on a break of the last 24 hourly candles instead of 55.

    py strategies/turtle_entry_hours.py      (MetaTrader 5 open and logged in)

Everything else stays as in the live bot: ATR 20, stop 2 ATR, add every 0.5 ATR up to 4 units,
4 ATR trailing stop, held overnight. Gold, Bitcoin, Brent. It only reads prices, never trades.

Fixed before running:
    Main comparison   24 against 55, positions opened from 1 Mar 2021 (all three markets have data), after costs
    "24 is better"    only if its average R, profit factor and monthly Sharpe are all higher, AND its average R
                      is higher in both halves (Mar 2021 to Dec 2023, Jan 2024 on)
    Context only      36 and 80 hours, to see whether the result changes smoothly. No version is picked from them.
"""
import contextlib
import io
import time
from multiprocessing import Pool
from types import SimpleNamespace

import numpy as np
import pandas as pd

MARKETS, ENTRIES = ["gold", "btc", "brent"], [24, 36, 55, 80]
START, HALF = pd.Timestamp("2021-03-01"), pd.Timestamp("2024-01-01")
FIELDS = ("swap_mode", "swap_long", "swap_short", "point", "trade_contract_size", "swap_rollover3days")
HIGHER = {"gold": .0002, "btc": .0006, "brent": .0005}      # round-trip cost floor of the daily tests


def one(job):
    import turtle as tt
    market, m1, comm, info = job
    out = []
    for n in ENTRIES:
        s = dict(tt.SETTINGS, trail_atr=4.0, intraday=False, s2_entry=n)
        t, _ = tt.simulate(m1, "1h", s, 2, SimpleNamespace(**info), comm)
        out.append(t[t["exit_reason"] != "end of data"].assign(entry_hours=n, market=market).drop(columns="fills"))
    return pd.concat(out)


def row(t, col="r_net"):
    t = t.sort_values("exit_time")
    r = t[col].to_numpy()
    w, l = r[r > 0], r[r <= 0]
    c = np.r_[0, r.cumsum()]
    dd = (np.maximum.accumulate(c) - c).max()
    m = t.groupby(t["exit_time"].dt.to_period("M"))[col].sum()
    m = m.reindex(pd.period_range(t["time"].min(), t["exit_time"].max(), freq="M"), fill_value=0.0)
    s = k = 0
    for x in r:
        s = s + 1 if x <= 0 else 0
        k = max(k, s)
    return {"trades": len(r), "per year": len(r) / ((t["exit_time"].max() - t["time"].min()).days / 365.25),
            "win %": 100 * len(w) / len(r), "avg win": w.mean(), "avg loss": l.mean(), "win/loss": -w.mean() / l.mean(),
            "avg R": r.mean(), "t": r.mean() / r.std(ddof=1) * len(r) ** .5, "profit factor": -w.sum() / l.sum(),
            "total R": r.sum(), "max DD": dd, "total/DD": r.sum() / dd, "monthly Sharpe": m.mean() / m.std() * 12 ** .5,
            "losing streak": k, "median hours": (t["exit_time"] - t["time"]).dt.total_seconds().median() / 3600,
            "long avg": t.loc[t["direction"] > 0, col].mean(), "short avg": t.loc[t["direction"] < 0, col].mean(),
            "less best 5": r.sum() - np.sort(r)[-5:].sum()}


def table(groups, col="r_net"):
    return pd.DataFrame({k: row(v, col) for k, v in groups.items()}).round(3).to_string()


def main(jobs):
    with Pool(3) as p:
        t = pd.concat(p.map(one, jobs), ignore_index=True)
    risk = 2 * t["n"]
    t["r_high"] = (t["gross"] + t["swap"]) / risk - t["units"] * t["entry"] / risk * t["market"].map(HIGHER)
    a = t[t["time"] >= START]
    by = lambda x: {n: x[x["entry_hours"] == n] for n in ENTRIES}
    print("A. FROM 1 MAR 2021, ALL THREE MARKETS, recorded costs\n" + table(by(a)))
    print("\nB. SAME, with the higher spread assumption of the daily tests\n" + table(by(a), "r_high"))
    print("\nC. EACH MARKET'S FULL HISTORY\n" + table(by(t)))
    print("\nD. AVERAGE R by half\n" + pd.DataFrame({n: {"Mar 2021 to 2023": x[x["time"] < HALF]["r_net"].mean(),
          "2024 on": x[x["time"] >= HALF]["r_net"].mean()} for n, x in by(a).items()}).round(3).to_string())
    for k in ("market", a["time"].dt.year.rename("year")):
        g = a.groupby([k, "entry_hours"])["r_net"].agg(["size", "mean", "sum"]).unstack().round(2)
        print("\nE.", g.to_string())
    x, y = row(by(a)[24]), row(by(a)[55])
    h = [by(a)[24][q(by(a)[24]["time"])]["r_net"].mean() > by(a)[55][q(by(a)[55]["time"])]["r_net"].mean()
         for q in (lambda s: s < HALF, lambda s: s >= HALF)]
    ok = [x[k] > y[k] for k in ("avg R", "profit factor", "monthly Sharpe")] + h
    print("\n24 higher on avg R, profit factor, Sharpe, first half, second half:", [bool(v) for v in ok],
          "->", "24 IS BETTER" if all(ok) else "NOT SHOWN TO BE BETTER")
    print("\nF. MONTHLY R by exit month: 24, 55\n" + a[a["entry_hours"].isin([24, 55])].groupby(
          [a["exit_time"].dt.strftime("%Y-%m"), "entry_hours"])["r_net"].sum().unstack().fillna(0).round(1).to_csv())


if __name__ == "__main__":
    import turtle as tt
    clock, time.time = time.time, lambda: 0.0               # use the saved candles whatever their age: no download
    jobs = []
    for m in MARKETS:
        m1, comm, info = tt.load_market(m, tt.SETTINGS)
        print(f"{m}: {len(m1):,} minute candles, {m1.index[0]:%d %b %Y} to {m1.index[-1]:%d %b %Y}")
        jobs.append((m, m1, comm, {k: getattr(info, k) for k in FIELDS}))
    time.time = clock
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        for m, m1, _, _ in jobs:
            print(f"{m}: IC Markets 1-minute candles, {m1.index[0]:%d %b %Y} to {m1.index[-1]:%d %b %Y}")
        print()
        main(jobs)
    print(text.getvalue())
    (tt.OUT_DIR / "turtle_entry_hours_report.txt").write_text(text.getvalue(), encoding="utf-8")
