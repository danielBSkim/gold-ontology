"""55-hour Turtle backtest trades opened from 1 Jan 2023, and the facts for the report.

    py trades55.py      (MetaTrader 5 open: contract details only. Reads saved prices, never trades.)

Same settings as the live 55-hour bot and strategies/turtle_entry_hours.py. The trades come from the repo's own
simulator; turtle_exits.py (already proven identical to it) only adds each trade's best open profit.
"""
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(OUT.parents[1]), str(OUT.parents[1] / "turtle_exits")]
MARKETS, CUT = ["gold", "btc", "brent"], pd.Timestamp("2023-01-01")


def one(job):
    import turtle as tt
    import turtle_exits as te
    m, comm, info = job
    info = SimpleNamespace(**info)
    m1 = pd.read_pickle(OUT / f"_m1_{m}.pkl")
    s = dict(tt.SETTINGS, trail_atr=4.0, intraday=False, s2_entry=55)
    a, _ = tt.simulate(m1, "1h", s, 2, info, comm)
    df = tt.resample(m1, "1h")
    eh, el = (x.to_numpy().tolist() for x in tt.channels(df, 55))
    b = te.simulate(m1, df, eh, el, tt.turtle_n(df, 20).shift(1).to_numpy().tolist(), comm)
    assert len(a) == len(b) and (a["time"].to_numpy() == b["time"].to_numpy()).all() \
        and (a["exit_time"].to_numpy() == b["exit_time"].to_numpy()).all() and np.allclose(a["gross"], b["gross"], rtol=1e-9), m
    a["peak"] = b["peak"]
    df[["open", "high", "low", "close"]].loc["2022-12-01":].to_pickle(OUT / f"h1_{m}.pkl")
    return a.assign(market=m)


def main():
    import turtle as tt
    import turtle_exits as te
    clock, jobs = time.time, []
    for m in MARKETS:
        time.time = lambda: 0.0
        try:
            m1, comm, info = tt.load_market(m, tt.SETTINGS)
        finally:
            time.time = clock
        m1.to_pickle(OUT / f"_m1_{m}.pkl")
        jobs.append((m, comm, {k: getattr(info, k) for k in te.FIELDS}))
        del m1
    try:
        with Pool(3) as p:
            full = pd.concat(p.map(one, jobs), ignore_index=True)
    finally:
        for m in MARKETS:
            (OUT / f"_m1_{m}.pkl").unlink(missing_ok=True)
    print("Simulators agree on all three markets.")
    real = full[full["exit_reason"] != "end of data"]
    c = real[real["time"] >= "2021-03-01"]["r_net"]
    print(f"Check from 1 Mar 2021: {len(c)} trades, avg {c.mean():.3f}R, total {c.sum():.1f}R (published: 3150, 0.136, 427.0)")
    t = real[real["time"] >= CUT].sort_values(["time", "market"]).reset_index(drop=True)
    print("Still open at the end, left out:", int(((full["exit_reason"] == "end of data") & (full["time"] >= CUT)).sum()))
    t.to_pickle(OUT / "trades.pkl")
    facts(t)


def facts(t):
    r, pr = t["r_net"], print
    f = lambda g: pd.Series({"trades": len(g), "won": (g.r_net > 0).sum(), "win%": 100 * (g.r_net > 0).mean(), "avg win": g.r_net[g.r_net > 0].mean(),
                             "avg loss": g.r_net[g.r_net <= 0].mean(), "avg": g.r_net.mean(), "total": g.r_net.sum()})
    pr("\nBY MARKET\n", pd.DataFrame({**{k: f(g) for k, g in t.groupby("market")}, "all": f(t)}).T.round(3).to_string())
    pr("\nYEAR x MARKET\n", t.pivot_table(index=t.time.dt.year.rename("year"), columns="market", values="r_net", aggfunc="sum").round(1).to_string())
    pr("t-stat", round(r.mean() / r.std() * len(r) ** .5, 2))
    pr("first, last", t.time.min(), t.time.max())
    bins = [-1e9, -3, -2, -1, 0, 5, 10, 20, 30, 1e9]
    pr("\nSIZE\n", r.groupby(pd.cut(r, bins)).agg(["size", "sum"]).round(0).to_string())
    w, l = t[r > 0], t[r <= 0]
    hrs = lambda x: (x.exit_time - x.time).dt.total_seconds() / 3600
    pr("\nunits: wins with 4", (w.units == 4).sum(), "of", len(w), "| trades <4 units", (t.units < 4).sum(), "of which won", ((t.units < 4) & (r > 0)).sum())
    pr("one-unit losses", (l.units == 1).sum(), "avg", l[l.units == 1].r_net.mean().round(2), "| four-unit losses", (l.units == 4).sum(), "median", l[l.units == 4].r_net.median().round(2))
    pr("median hours loss/win", hrs(l).median().round(1), hrs(w).median().round(1), "| losses closed within 24h %", round(100 * (hrs(l) <= 24).mean(), 1))
    pr("median win", w.r_net.median().round(2), "median peak of wins", w.peak.median().round(2))
    for k in (5, 8, 10):
        q = t[t.peak >= k]
        pr(f"peak >= {k}R: {len(q)}, won {100 * (q.r_net > 0).mean():.1f}%, closed below +3R: {(q.r_net < 3).sum()}")
    top = np.sort(r)[::-1]
    pr("total", r.sum().round(1), "without best 10/20/30", [round(r.sum() - top[:k].sum(), 1) for k in (10, 20, 30)], "best 20 sum", top[:20].sum().round(1))
    pr("long/short", t.groupby("direction").r_net.agg(["size", "sum", "mean"]).round(2).to_string())
    pr("long/short by market\n", t.pivot_table(index="market", columns="direction", values="r_net", aggfunc="sum").round(1).to_string())
    pr("\nworst 6\n", t.nsmallest(6, "r_net")[["market", "time", "exit_time", "direction", "units", "r_net", "peak", "exit_reason"]].to_string())
    pr("\nbest 6\n", t.nlargest(6, "r_net")[["market", "time", "exit_time", "direction", "units", "r_net", "peak"]].to_string())
    x = t.sort_values("exit_time")
    run = best = 0
    for v in x.r_net:
        run = run + 1 if v <= 0 else 0
        best = max(best, run)
    c = np.r_[0, x.r_net.cumsum()]
    dd = np.maximum.accumulate(c) - c
    e = dd.argmax()
    s = c[:e + 1].argmax()
    pr("\nlongest losing run", best, "| max fall", dd.max().round(1), "from", x.exit_time.iloc[max(s - 1, 0)], "to", x.exit_time.iloc[e - 1])
    n = (t.exit_time.dt.normalize() - t.time.dt.normalize()).dt.days
    pr("held over more than 4 nights", (n > 4).sum())
    high = {"gold": .0002, "btc": .0006, "brent": .0005}
    risk = 2 * t.n
    rh = (t.gross + t.swap) / risk - t.units * t.entry / risk * t.market.map(high)
    pr("higher spread assumption: avg", rh.mean().round(3), "total", rh.sum().round(1))
    m = x.groupby(x.exit_time.dt.to_period("M")).r_net.sum()
    pr("months up", (m > 0).sum(), "of", len(m), "best", m.idxmax(), m.max().round(1), "worst", m.idxmin(), m.min().round(1))
    for k in MARKETS:
        h = pd.read_pickle(OUT / f"h1_{k}.pkl").loc["2023":]
        pr(k, "price change since Jan 2023 %", round(100 * (h.close.iloc[-1] / h.open.iloc[0] - 1)))


if __name__ == "__main__":
    main()
