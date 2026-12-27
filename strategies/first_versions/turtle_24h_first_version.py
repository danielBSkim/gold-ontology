"""Turtle backtest: enter on a break of the last 24 hours' high/low instead of the last 55.

Only the entry length changes. Same prices, 2 ATR stop, adds, 4 ATR trail, costs and swap.
Backtest only: it reads saved prices and MT5's contract details, and never sends an order.

    py turtle_24h.py
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "strategies"))
import backtest as bt          # noqa: E402
import mt5_test as mt          # noqa: E402
import ote_scalper as sc       # noqa: E402
import quant_lab as ql         # noqa: E402
import turtle as tt            # noqa: E402

FILES = {"gold": "mt5_xauusd_1m.pkl", "btc": "mt5_btc_1m.pkl", "brent": "mt5_brent_1m.pkl"}
SAME = pd.Timestamp("2021-03-01")                 # from here all three markets have data
OUT = HERE / "results"


def load(market):
    """The saved candles, cleaned the way turtle.py cleans them, but never re-downloaded."""
    df = pd.read_pickle(REPO / "data" / FILES[market])
    s = {**bt.SETTINGS, **tt.SETTINGS}
    if market != "gold":
        nonzero = df.loc[df["spread_usd"] > 0, "spread_usd"]
        s["zero_spread_fill"] = float(nonzero.median())
    return tt.prepare_m1(bt.clean_history(df, 1, s, "1m"), tt.SETTINGS)


def swap_every_night(t, info):
    """ql.swap_cost stops after 4 nights; this charges every night by the same rule."""
    u = t[["direction", "exit_time", "fills"]].explode("fills")
    start = pd.DatetimeIndex([f[0] for f in u["fills"]])
    end, px = pd.DatetimeIndex(u["exit_time"]), np.array([f[1] for f in u["fills"]])
    d = u["direction"].to_numpy()
    per = np.where(d > 0, sc.swap_per_oz(info, 1.0, 1), sc.swap_per_oz(info, 1.0, -1))
    if info.swap_mode in (5, 6):
        per = per * px
    triple, base = (info.swap_rollover3days - 1) % 7, start.normalize()

    def nights(limit):
        n = np.zeros(len(u))
        for k in range(1, limit + 1):
            day = base + pd.Timedelta(days=k)
            wd = np.asarray((day - pd.Timedelta(days=1)).weekday)
            n += np.asarray(day <= end) * np.where(wd <= 4, np.where(wd == triple, 3, 1), 0)
        return per * n

    assert np.allclose(nights(4), ql.swap_cost(start, end, d, px, info)), "swap rule differs from the original"
    return pd.Series(nights(int((end - base).days.max()) + 1), u.index).groupby(level=0).sum()


def summary(t, col="r_net"):
    t = t.sort_values("exit_time")
    r = t[col].to_numpy()
    w, l = r[r > 0], r[r <= 0]
    cum = np.r_[0, r.cumsum()]
    m = t.groupby(t["exit_time"].dt.to_period("M"))[col].sum()
    m = m.reindex(pd.period_range(t["time"].min(), t["exit_time"].max(), freq="M"), fill_value=0)
    yrs = (t["exit_time"].max() - t["time"].min()).days / 365.25
    dd = (np.maximum.accumulate(cum) - cum).max()
    return {"trades": len(r), "per year": len(r) / yrs, "win rate %": 100 * len(w) / len(r), "avg win R": w.mean(),
            "avg loss R": l.mean(), "win/loss (RR)": w.mean() / -l.mean(), "avg R": r.mean(),
            "t": r.mean() / r.std(ddof=1) * len(r) ** .5, "profit factor": w.sum() / -l.sum(), "total R": r.sum(),
            "R per year": r.sum() / yrs, "max drawdown R": dd, "monthly Sharpe": m.mean() / m.std() * 12 ** .5,
            "best 5 trades R": np.sort(r)[-5:].sum(), "median hours held": (t["exit_time"] - t["time"]).dt.total_seconds().median() / 3600,
            "avg units": t["units"].mean(), "long avg R": t.loc[t.direction > 0, col].mean(),
            "short avg R": t.loc[t.direction < 0, col].mean(),
            "trading cost R": (t["cost"] / (2 * t["n"])).sum(), "avg R, every night charged": t["r_full"].mean()}


def side_by_side(t, title):
    print(f"\n{title}")
    print(pd.DataFrame({f"{n}-hour": summary(t[t.entry_hours == n]) for n in (55, 24)}).round(3).to_string())


def main():
    mt.connect()
    try:
        info = {m: sc.find_symbol(m)[1] for m in FILES}
    finally:
        mt.mt5.shutdown()
    pub = pd.read_csv(REPO / "results" / "test6_turtle" / "turtle_trailing_trades.csv")
    pub = pub[(pub.trail_atr == 4) & (pub.version == "overnight") & (pub.system == 2)]
    parts = []
    for m in FILES:
        t0, m1 = time.time(), load(m)
        comm = tt.COMMISSION_PER_LOT[m] / info[m].trade_contract_size
        for n in (55, 24):
            s = dict(tt.SETTINGS, trail_atr=4.0, intraday=False, s2_entry=n)
            t, _ = tt.simulate(m1, "1h", s, 2, info[m], comm)
            if n == 55:
                p = pub[pub.market == m]
                ok = len(p) == len(t) and np.allclose(p["r_gross"], t["r_gross"], atol=2e-4)
                print(f"{m}: 55-hour run matches the published trades: {ok} ({len(t)} trades, published avg "
                      f"{p.r_net.mean():+.3f}R, now {t.r_net.mean():+.3f}R)", flush=True)
            t = t[t["exit_reason"] != "end of data"].copy()
            t["r_full"] = (t["gross"] - t["cost"] + swap_every_night(t, info[m])) / (2 * t["n"])
            parts.append(t.assign(market=m, entry_hours=n).drop(columns="fills"))
        print(f"  {m}: {m1.index[0]:%d %b %Y} to {m1.index[-1]:%d %b %Y}, {time.time() - t0:.0f}s", flush=True)
        del m1
    a = pd.concat(parts, ignore_index=True)
    OUT.mkdir(exist_ok=True)
    a.round(4).to_csv(OUT / "turtle_24h_trades.csv", index=False)

    same = a[a["time"] >= SAME]
    side_by_side(same, "ALL THREE MARKETS, from 1 Mar 2021")
    for m in FILES:
        side_by_side(a[a.market == m], f"{m.upper()}, all its history")
    print("\nTOTAL R BY YEAR, all three from 1 Mar 2021")
    print(same.pivot_table(index=same["time"].dt.year, columns="entry_hours", values="r_net", aggfunc="sum")[[55, 24]].round(1).to_string())
    print("\nTOTAL R BY MARKET, from 1 Mar 2021")
    print(same.pivot_table(index="market", columns="entry_hours", values="r_net", aggfunc="sum")[[55, 24]].round(1).to_string())
    d = same.pivot_table(index=same["exit_time"].dt.to_period("M"), columns="entry_hours", values="r_net", aggfunc="sum").fillna(0)
    d = d[24] - d[55]
    print(f"\n24-hour minus 55-hour, by month: {d.mean():+.2f}R a month, t {d.mean() / d.std() * len(d) ** .5:+.2f}, "
          f"24-hour better in {100 * (d > 0).mean():.0f}% of {len(d)} months")
    before = a[a["time"] < SAME]
    print("\nGOLD AND BRENT BEFORE 1 Mar 2021 (avg R, total R)")
    print(before[before.market != "btc"].groupby(["market", "entry_hours"])["r_net"].agg(["size", "mean", "sum"]).round(3).to_string())


if __name__ == "__main__":
    main()
