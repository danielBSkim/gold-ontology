"""Squeeze breakout against the Turtle system (System 2, 4 ATR trail, overnight). Rules of both unchanged.
Reads files only; never places a trade.

    py strategies/squeeze_vs_turtle.py            compare on the same dates, markets and costs
    py strategies/squeeze_vs_turtle.py nasdaq     also run the Turtle rules on the Nasdaq (MT5 open, read only)

It needs the daily prices that "py strategies/system_lab.py fetch" saves in data/daily.

Gold, Bitcoin and Brent were picked for the squeeze AFTER seeing its results, so that version is
hindsight; the six-market version is the one that was really tested.
"""
import sys

import numpy as np
import pandas as pd

import system_lab as sl

THREE = ["gold", "btc", "brent"]
START = pd.Timestamp("2021-03-01")                      # the Turtle's Bitcoin history starts on 26 Feb 2021
data, rate, broker = sl.load()
cost = {m: sl.costs_for(m, d.index, rate, broker) for m, d in data.items()}

rows = []
for m, d in data.items():
    a, c = sl.atr(d), d["close"]
    for t0, t1, side, r in sl.squeeze(d, cost[m])[1]:
        i, j = d.index.get_loc(t0), d.index.get_loc(t1)
        why = "time" if j - i >= 40 else "target" if r > 0 else "stop"
        rows.append((m, t0, t1, side, r, 1.5 * a.iloc[i - 1] / d["open"].iloc[i], j - i, why))
sq = pd.DataFrame(rows, columns=["market", "start", "end", "side", "r", "stop", "hold", "why"])


def turtle_table(t, m=None):
    t = t[t["exit_reason"] != "end of data"].copy()
    if m:
        t["market"] = m
    risk = 2 * t["n"]
    nt = (t["exit_time"].dt.normalize() - t["time"].dt.normalize()).dt.days
    rt = t["market"].map({k: v[0] for k, v in cost.items()})
    fin = np.where(t["direction"] > 0, t["market"].map({k: v[1][-1] for k, v in cost.items()}),
                   t["market"].map({k: v[2][-1] for k, v in cost.items()}))
    same = t["r_gross"] - t["units"] * t["entry"] / risk * (rt + fin * nt / 365)
    return pd.DataFrame({"market": t["market"], "start": t["time"], "end": t["exit_time"], "side": t["direction"],
                         "r": same, "r_own": t["r_net"], "stop": risk / t["entry"],
                         "hold": (t["exit_time"] - t["time"]).dt.total_seconds() / 86400, "why": t["exit_reason"],
                         "units": t["units"]})


raw = pd.read_csv(sl.ROOT / "results" / "test6_turtle" / "turtle_trailing_trades.csv", parse_dates=["time", "exit_time"])
raw = raw[(raw["trail_atr"] == 4) & (raw["version"] == "overnight") & (raw["system"] == 2)]
tu = turtle_table(raw)


def monthly(t, lo, hi):
    ix = pd.period_range(lo, hi, freq="M")
    return t.groupby(t["end"].dt.to_period("M"))["r"].sum().reindex(ix, fill_value=0.0)


def summary(t, lo, hi=pd.Timestamp("2026-12-31")):
    t = t[(t["start"] >= lo) & (t["start"] < hi)].sort_values("end")
    r = t["r"].to_numpy()
    w, l = r[r > 0], r[r <= 0]
    cum = np.r_[0, r.cumsum()]
    streak = best = 0
    for x in r:
        streak = streak + 1 if x <= 0 else 0
        best = max(best, streak)
    m, yrs = monthly(t, lo, min(hi - pd.Timedelta(days=1), t["end"].max())), (min(hi, t["end"].max()) - lo).days / 365.25
    dd = (np.maximum.accumulate(cum) - cum).max()
    return {"trades": len(r), "per year": len(r) / yrs, "win rate %": 100 * len(w) / len(r), "avg win R": w.mean(),
            "avg loss R": l.mean(), "win/loss": w.mean() / -l.mean(), "break-even win %": 100 * -l.mean() / (w.mean() - l.mean()),
            "avg R": r.mean(), "t": r.mean() / r.std(ddof=1) * len(r) ** .5, "profit factor": w.sum() / -l.sum(),
            "total R": r.sum(), "max drawdown R": dd, "total/drawdown": r.sum() / dd,
            "monthly Sharpe": m.mean() / m.std() * 12 ** .5, "months up %": 100 * (m > 0).mean(),
            "losing streak": best, "best R": r.max(), "worst R": r.min(), "total less best 5": r.sum() - np.sort(r)[-5:].sum(),
            "median stop %": 100 * t["stop"].median(), "median hold days": t["hold"].median(),
            "mean hold days": t["hold"].mean(), "long avg R": t.loc[t.side > 0, "r"].mean(),
            "short avg R": t.loc[t.side < 0, "r"].mean()}


sq3, tu3 = sq[sq.market.isin(THREE)], tu[tu.market.isin(THREE)]
s0, s20, old = START, pd.Timestamp("2020-01-01"), pd.Timestamp("1990-01-01")
own = tu3.assign(r=tu3["r_own"])
print("A. SAME DATES (from 1 Mar 2021), SAME COSTS")
print(pd.DataFrame({"squeeze 3 mkts": summary(sq3, s0), "squeeze 6 mkts": summary(sq, s0), "turtle 3 mkts": summary(tu3, s0),
                    "turtle own costs": summary(own, s0)}).round(2).to_string())
print("\nB. SQUEEZE, OTHER PERIODS (3 markets are hindsight)")
print(pd.DataFrame({"3 mkts 2020 on": summary(sq3, s20), "6 mkts 2020 on": summary(sq, s20),
                    "3 mkts before 2020": summary(sq3[sq3.start < s20], sq3.start.min(), s20),
                    "6 mkts before 2020": summary(sq[sq.start < s20], sq.start.min(), s20)}).round(2).to_string())
for lab, ms in (("3 markets", THREE), ("6 markets", list(data))):
    p = pd.concat([sl.squeeze(data[m], cost[m])[0] for m in ms], axis=1).fillna(0)
    p = p[p.index.dayofweek < 5].sum(axis=1)
    print(f"daily Sharpe, squeeze {lab}: from 2020 {sl.stats(p, [(p.index[-1], 0, 0, 1.)], start=s20)['sharpe']:.2f}, "
          f"before {sl.stats(p, [(p.index[0], 0, 0, 1.)], end=s20)['sharpe']:.2f}")
print("\nC. BY MARKET AND BY YEAR, from 1 Mar 2021, same costs: trades, win %, avg R, total R")
for lab, t in (("squeeze", sq3), ("turtle", tu3)):
    x = t[t.start >= s0]
    for by in ("market", x["start"].dt.year.rename("year"), "why", "side"):
        g = x.groupby(by)["r"]
        print(lab, "\n" + pd.DataFrame({"n": g.size(), "win": g.apply(lambda r: 100 * (r > 0).mean()), "avg": g.mean(),
                                        "total": g.sum()}).round(2).to_string())
x = tu3[tu3.start >= s0]
print("turtle units:", x.units.value_counts(normalize=True).round(2).to_dict(),
      "| round trip and yearly fees:", {m: (round(cost[m][0], 5), round(float(cost[m][1][-1]), 3), round(float(cost[m][2][-1]), 3)) for m in THREE},
      "| measured round trip before the floor:", {m: round(broker.get(m, {}).get("round_trip", 0), 6) for m in THREE})
print("\nD. MONTHLY R by exit month: squeeze3, squeeze6, turtle3 (same costs)")
mm = pd.DataFrame({"s3": monthly(sq3[sq3.start >= s0], s0, "2026-12-31"), "s6": monthly(sq[sq.start >= s0], s0, "2026-12-31"),
                   "t3": monthly(x, s0, "2026-12-31")}).round(2)
print(mm.to_csv())
print("E. ALL SQUEEZE TRADES, 3 markets, from 1 Mar 2021")
print(sq3[sq3.start >= s0].sort_values("start").round(3).to_csv(index=False))
if "nasdaq" in sys.argv:
    import turtle as tt
    m1, comm, info = tt.load_market("us100", tt.SETTINGS)
    t, _ = tt.simulate(m1, "1h", dict(tt.SETTINGS, trail_atr=4.0, intraday=False), 2, info, comm)
    n = turtle_table(t, "us100")
    print("F. TURTLE ON THE NASDAQ, from", n.start.min())
    print(pd.DataFrame({"same costs": summary(n, s0), "own costs": summary(n.assign(r=n["r_own"]), s0)}).round(2).to_string())
    y = n[n.start >= s0].groupby(n["start"].dt.year)["r"]
    print(pd.DataFrame({"n": y.size(), "avg": y.mean(), "total": y.sum()}).round(2).to_string())
    k = pd.concat([x, n[n.start >= s0]])
    print("turtle with all four markets, same costs:\n" + pd.Series(summary(k, s0)).round(2).to_string())
