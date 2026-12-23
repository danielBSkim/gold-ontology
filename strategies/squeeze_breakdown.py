"""Where does the squeeze breakout's profit come from? Rules unchanged.
Reads the files in data/daily/ only.

    py strategies/squeeze_breakdown.py

Fixed before running: the profit counts as spread out if, from 2020, at least 4 of 6 markets
and 5 of 7 years made money, and the total is still positive without the best market.
"""
import numpy as np
import pandas as pd

import system_lab as sl

data, rate, broker = sl.load()
rows, daily = [], {}
for m, d in data.items():
    pnl, trades = sl.squeeze(d, sl.costs_for(m, d.index, rate, broker))
    daily[m] = pnl
    rows += [(m, a, "long" if s == 1 else "short", r) for a, _, s, r in trades]
t = pd.DataFrame(rows, columns=["market", "start", "side", "r"])
t["year"] = t["start"].dt.year
t["period"] = np.where(t["start"] >= sl.SPLIT, "2020 on", "before")


def table(x, by):
    g = x.groupby(by)["r"]
    out = pd.DataFrame({"trades": g.size(), "hit": g.apply(lambda r: (r > 0).mean()),
                        "avg_R": g.mean(), "total_R": g.sum()})
    print(out.round(2).to_string(), "\n")


def sharpe(ms):
    p = pd.concat([daily[m] for m in ms], axis=1).fillna(0).sum(axis=1)
    p = p[p.index >= sl.SPLIT]
    return p.mean() / p.std() * np.sqrt(252)


late = t[t["period"] == "2020 on"]
table(t, ["period", "market"])
table(t, ["period", "side"])
table(late, ["market", "side"])
table(late, "year")
print("From 2020, leaving out one market at a time:")
for m in data:
    ms = [k for k in data if k != m]
    print(f"  without {m:7s} Sharpe {sharpe(ms):5.2f}   total {late[late.market != m].r.sum():6.1f}R")
top = late["r"].nlargest(5)
print(f"All: Sharpe {sharpe(list(data)):.2f}, total {late.r.sum():.1f}R; five best trades {top.sum():.1f}R")
bm, by = late.groupby("market").r.sum(), late.groupby("year").r.sum()
ok = (bm > 0).sum() >= 4 and (by > 0).sum() >= 5 and late.r.sum() - bm.max() > 0
print(f"Markets up: {(bm > 0).sum()} of {len(bm)}. Years up: {(by > 0).sum()} of {len(by)}. "
      f"Spread out: {'YES' if ok else 'NO'}")
