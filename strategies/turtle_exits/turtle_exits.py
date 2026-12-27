"""24-hour Turtle: does a different exit keep more profit when a trade turns back?

Rules, ideas and pass marks were fixed first in RULES.md (same folder). Reads saved MT5 prices only; never trades.
    py turtle_exits.py          (MetaTrader 5 open, for the fee settings)
"""
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
FIELDS = ("swap_mode", "swap_long", "swap_short", "point", "trade_contract_size", "swap_rollover3days")
MAIN, EXTRA = ["gold", "btc", "brent"], ["silver", "us100"]
CUT = pd.Timestamp("2023-01-01")
IDEAS = {"Current": {}, "Break-even": dict(be=3.0), "Keep half": dict(lock_at=8.0, lock=.5), "Closer stop": dict(trail=3.0),
         "Sell half early": dict(part=8.0), "Stall": dict(stall=24, stall_trail=2.0)}
NEAR = {"Break-even at 2 ATR": dict(be=2.0), "Break-even at 4 ATR": dict(be=4.0),
        "Keep half from 6R": dict(lock_at=6.0, lock=.5), "Keep half from 12R": dict(lock_at=12.0, lock=.5),
        "Keep a third from 8R": dict(lock_at=8.0, lock=1 / 3), "Keep two thirds from 8R": dict(lock_at=8.0, lock=2 / 3),
        "Stop 2.5 ATR": dict(trail=2.5), "Stop 5 ATR": dict(trail=5.0),
        "Sell half at 6R": dict(part=6.0), "Sell half at 12R": dict(part=12.0),
        "Stall 12 hours": dict(stall=12, stall_trail=2.0), "Stall 48 hours": dict(stall=48, stall_trail=2.0)}


def simulate(m1, df, eh, el, nv, comm, be=None, lock_at=None, lock=.5, trail=4.0, part=None, stall=None, stall_trail=2.0):
    """Same order handling as turtle.simulate (System 2, overnight), with the exit rules above added.
    be, trail and stall_trail are in ATR; lock_at and part are open profit in R of the whole position."""
    H, L = df["high"].to_numpy().tolist(), df["low"].to_numpy().tolist()
    first = m1.index.searchsorted(df.index)
    last = np.r_[first[1:], len(m1)].tolist()
    first = first.tolist()
    mo, mh, ml, mc, msp = (m1[k].to_numpy().tolist() for k in ("open", "high", "low", "close", "spread_usd"))
    low_first = (np.random.default_rng(0).random(len(m1)) < .5).tolist()
    midx, inf, trades = m1.index, float("inf"), []
    P = SimpleNamespace(d=0, u=[], N=0., stop=0., nxt=0., best=0., trail=None, xnow=False, sold=False, bar=0, pt=None)

    def close_units(k, px, n):
        out, P.u = P.u[:n], P.u[n:]
        P.done += [(p, t, sp, px, midx[k]) for p, t, sp in out]

    def close_out(k, px, why):
        close_units(k, px, len(P.u))
        g = [P.d * (x - p) for p, _, _, x, _ in P.done]
        a = [p for p, *_ in P.done]
        trades.append(dict(time=P.done[0][1], exit_time=midx[k], direction=P.d, units=len(a), entry=P.first, exit=px, n=P.N,
                           gross=sum(g), cost=sum(sp + comm for _, _, sp, _, _ in P.done), legs=P.done, exit_reason=why,
                           peak=sum(P.d * (P.best - p) for p in a) / (2 * P.N)))
        P.d, P.u, P.xnow = 0, [], False

    def lvl():
        if P.trail is None:
            return P.stop
        return max(P.stop, P.trail) if P.d == 1 else min(P.stop, P.trail)

    def target():
        """Price at which the open profit of a full position reaches `part` R."""
        P.pt = None
        if part and len(P.u) == 4 and not P.sold:
            P.pt = sum(p for p, _, _ in P.u) / 4 + P.d * part * 2 * P.N / 4

    def step(a, b, gap, j, k, N, fl):
        if a == b:
            return
        sg = 1 if b > a else -1
        fill = lambda v: b if gap else v
        cur = a
        if P.d == -sg:
            v = lvl()
            if sg * a < sg * v <= sg * b:
                close_out(k, fill(v), "stop" if v == P.stop else "trailing stop")
                fl[0] = True
                return
        if P.d == 0 and not fl[0]:
            v = eh[j] if sg == 1 else el[j]
            if v == v and sg * a <= sg * v < sg * b:
                px = fill(v)
                fl[1] = True
                P.d, P.N, P.u, P.done, P.first = sg, N, [(px, midx[k], msp[k])], [], px
                P.stop, P.best, P.trail, P.xnow, P.sold, P.bar, P.pt = px - sg * 2 * N, px, None, False, False, j, None
                P.nxt = px + sg * .5 * N
                cur = px
        if P.d == sg:
            while len(P.u) + len(P.done) < 4 and sg * cur < sg * P.nxt <= sg * b:
                px = fill(P.nxt)
                fl[1] = True
                P.u.append((px, midx[k], msp[k]))
                P.stop, P.nxt, cur = px - sg * 2 * P.N, px + sg * .5 * P.N, px
                target()
            if P.pt is not None and sg * P.pt <= sg * b:
                close_units(k, b if gap and sg * a < sg * P.pt else P.pt, 2)
                P.sold, P.pt = True, None
        if P.d and P.d * b > P.d * P.best:
            P.best, P.bar = b, j

    def end_candle(price, j):
        if not P.d:
            return
        d, n = P.d, P.N
        w = stall_trail if stall and j - P.bar >= stall else trail
        new = [P.best - d * w * n]
        a = [p for p, _, _ in P.u] + [x[0] for x in P.done]
        avg = sum(a) / len(a)
        if be and d * (P.best - P.first) >= be * n:
            new.append(avg)
        if lock_at and d * (P.best - avg) * len(a) / (2 * n) >= lock_at:
            new.append(avg + lock * (P.best - avg))
        if P.trail is not None:
            new.append(P.trail)
        P.trail = max(new) if d == 1 else min(new)
        if d * price <= d * lvl():
            P.xnow = True

    start = 25
    prev = mc[first[start] - 1]
    for j in range(start, len(df)):
        N = nv[j]
        if N != N or N <= 0:
            prev = mc[last[j] - 1]
            continue
        up, dn = inf, -inf
        if P.d == 1:
            dn = lvl()
            up = P.nxt if len(P.u) + len(P.done) < 4 else (P.pt if P.pt is not None else inf)
        elif P.d == -1:
            up = lvl()
            dn = P.nxt if len(P.u) + len(P.done) < 4 else (P.pt if P.pt is not None else -inf)
        else:
            up, dn = eh[j], el[j]
        if H[j] < up and L[j] > dn and not P.xnow:
            prev = mc[last[j] - 1]
            if P.d:
                b = H[j] if P.d == 1 else L[j]
                if P.d * b > P.d * P.best:
                    P.best, P.bar = b, j
                end_candle(prev, j)
            continue
        fl = [False, False]
        for k in range(first[j], last[j]):
            o_, h_, l_, c_ = mo[k], mh[k], ml[k], mc[k]
            if P.xnow:
                P.xnow = False
                if P.d:
                    close_out(k, o_, "trailing stop")
                    fl[0] = True
            step(prev, o_, True, j, k, N, fl)
            for x, y in (((o_, l_), (l_, h_), (h_, c_)) if low_first[k] else ((o_, h_), (h_, l_), (l_, c_))):
                step(x, y, False, j, k, N, fl)
            if fl[1] and P.d:
                v = lvl()
                if (P.d == 1 and l_ <= v) or (P.d == -1 and h_ >= v):
                    close_out(k, v, "stop (same minute)")
                    fl[0] = True
            fl[1] = False
            prev = c_
        end_candle(prev, j)
    if P.d:
        close_out(len(mc) - 1, mc[-1], "end of data")
    return pd.DataFrame(trades)


def nights(a, b, triple):
    """Charged nights between two times, every night counted (weekday nights, triple on one of them)."""
    d0 = a.to_numpy().astype("datetime64[D]").astype(int)
    d1 = b.to_numpy().astype("datetime64[D]").astype(int)
    days = np.arange(d0.min(), d1.max() + 1)
    wd = (days + 3) % 7                                  # 1 Jan 1970 was a Thursday (3)
    c = np.r_[0, np.where(wd <= 4, np.where(wd == triple, 3, 1), 0).cumsum()]
    return c[d1 - days[0]] - c[d0 - days[0]]


def finish(t, info):
    import ote_scalper as sc
    legs = t[["direction", "legs"]].explode("legs")
    x = pd.DataFrame(legs["legs"].tolist(), index=legs.index, columns=["p", "t", "sp", "x", "xt"])
    per = np.where(legs["direction"] > 0, sc.swap_per_oz(info, 1., 1), sc.swap_per_oz(info, 1., -1))
    if info.swap_mode in (5, 6):
        per = per * x["p"].to_numpy()
    n = nights(x["t"], x["xt"], (info.swap_rollover3days - 1) % 7)
    t["swap"] = pd.Series(per * n, index=x.index).groupby(level=0).sum()
    t["r"] = (t["gross"] - t["cost"] + t["swap"]) / (2 * t["n"])
    return t[t["exit_reason"] != "end of data"].drop(columns="legs")


G = {}


def load(job):
    import turtle as tt
    m, m1, comm, info = job
    df = tt.resample(m1, "1h")
    eh, el = (x.to_numpy().tolist() for x in tt.channels(df, 24))
    G[m] = (m1, df, eh, el, tt.turtle_n(df, 20).shift(1).to_numpy().tolist(), comm, SimpleNamespace(**info))


def one(a):
    m, name, kw = a
    *x, info = G[m]
    return finish(simulate(*x, **kw), info).assign(market=m, idea=name)


def init(jobs):
    for j in jobs:
        load(j)


def row(t):
    t = t.sort_values("exit_time")
    r = t["r"].to_numpy()
    c = np.r_[0, r.cumsum()]
    m = t.groupby(t["exit_time"].dt.to_period("M"))["r"].sum()
    m = m.reindex(pd.period_range(t["time"].min(), t["exit_time"].max(), freq="M"), fill_value=0.)
    big = r >= 20
    slip = (t["peak"] >= 5) & (t["r"] < 3)
    return {"trades": len(r), "win %": 100 * (r > 0).mean(), "avg win": r[r > 0].mean(), "avg loss": r[r <= 0].mean(),
            "avg R": r.mean(), "total R": r.sum(), "profit factor": -r[r > 0].sum() / r[r <= 0].sum(),
            "monthly Sharpe": m.mean() / m.std() * 12 ** .5, "max drop R": (np.maximum.accumulate(c) - c).max(),
            "t": r.mean() / r.std(ddof=1) * len(r) ** .5, "20R+ wins": big.sum(), "20R+ total": r[big].sum(),
            "slipped away": slip.sum(), "slipped avg R": t.loc[slip, "r"].mean()}


def table(x, names):
    return pd.DataFrame({n: row(x[x["idea"] == n]) for n in names}).round(2).T.to_string()


def check_base(jobs):
    """The new simulator with the current exit must give exactly turtle.simulate's trades."""
    import turtle as tt
    for m, m1, comm, info in jobs:
        s = dict(tt.SETTINGS, trail_atr=4.0, intraday=False, s2_entry=24)
        a, _ = tt.simulate(m1, "1h", s, 2, SimpleNamespace(**info), comm)
        *x, _ = G[m]
        b = simulate(*x)
        same = len(a) == len(b) and all(np.allclose(a[c].astype(float), b[c].astype(float), rtol=1e-9) for c in ("entry", "exit", "gross", "cost", "n", "units")) \
            and (a["time"].to_numpy() == b["time"].to_numpy()).all() and (a["exit_time"].to_numpy() == b["exit_time"].to_numpy()).all()
        print(f"  {m}: {len(a)} and {len(b)} trades, identical: {same}", flush=True)
        if not same:
            raise SystemExit("The simulators differ. Stopping.")


def main(jobs, extra):
    init(jobs + extra)
    print("0. NEW SIMULATOR AGAINST THE PUBLISHED ONE, current exit", flush=True)
    check_base(jobs)
    names = list(IDEAS)
    work = [(j[0], n, kw) for n, kw in {**IDEAS, **NEAR}.items() for j in jobs]
    with Pool(3, init, (jobs,)) as p:
        t = pd.concat(p.map(one, work, chunksize=1), ignore_index=True)
    d, c = t[t["time"] >= CUT], t[t["time"] < CUT]
    print("\n1. CHOOSE: gold, Bitcoin, Brent, opened from 2023\n" + table(d, names))
    R = {n: row(d[d["idea"] == n]) for n in names}
    b = R["Current"]
    ok = [n for n in names[1:] if R[n]["total R"] > b["total R"] and R[n]["20R+ total"] >= .9 * b["20R+ total"]]
    pick = max(ok, key=lambda n: R[n]["monthly Sharpe"]) if ok else None
    print("\nTotal R by market\n" + d[d["idea"].isin(names)].pivot_table(index="idea", columns="market", values="r", aggfunc="sum").loc[names].round(0).to_string())
    print("\nTotal R by year\n" + d[d["idea"].isin(names)].pivot_table(index="idea", columns=d["time"].dt.year, values="r", aggfunc="sum").loc[names].round(0).to_string())
    print(f"\nQualified: {ok or 'none'}. PICK: {pick}")
    print("\nNearby settings, context only\n" + table(d, list(NEAR)))
    if pick:
        two = ["Current", pick]
        print(f"\n2. CHECK {pick}: same markets, opened before 2023\n" + table(c, two))
        a, z = row(c[c["idea"] == "Current"]), row(c[c["idea"] == pick])
        g = c[c["idea"].isin(two)].pivot_table(index="idea", columns="market", values="r", aggfunc="sum").loc[two]
        print("\nTotal R by market\n" + g.round(0).to_string())
        wins = int((g.loc[pick] > g.loc["Current"]).sum())
        good = z["total R"] > a["total R"] and z["monthly Sharpe"] > a["monthly Sharpe"] and wins >= 2
        print(f"\nHigher total: {z['total R'] > a['total R']}, higher Sharpe: {z['monthly Sharpe'] > a['monthly Sharpe']}, markets better: {wins} of 3 -> {'PASS' if good else 'FAIL'}")
        m = [t[t["idea"] == n].groupby(t["exit_time"].dt.to_period("M"))["r"].sum() for n in two]
        for nm, q in (("from 2023", lambda i: i >= pd.Period("2023-01")), ("before 2023", lambda i: i < pd.Period("2023-01"))):
            x = m[1].sub(m[0], fill_value=0)
            x = x[q(x.index)]
            print(f"  Monthly difference {nm}: {x.mean():+.2f}R a month, t {x.mean() / x.std() * len(x) ** .5:+.1f}")
        e = pd.concat([one((j[0], n, IDEAS[n])) for j in extra for n in two])
        for j in extra:
            print(f"\nSecond look, {j[0]}, full history\n" + table(e[e["market"] == j[0]], two))
    t.drop(columns=["entry", "exit"]).to_csv(HERE / "exit_trades.csv", index=False)


if __name__ == "__main__":
    import turtle as tt
    clock, time.time = time.time, lambda: 0.0            # use the saved candles whatever their age: no download
    jobs = []
    for m in MAIN + EXTRA:
        m1, comm, info = tt.load_market(m, tt.SETTINGS)
        print(f"{m}: {len(m1):,} minute candles, {m1.index[0]:%d %b %Y} to {m1.index[-1]:%d %b %Y}", flush=True)
        jobs.append((m, m1, comm, {k: getattr(info, k) for k in FIELDS}))
    time.time = clock
    main(jobs[:3], jobs[3:])
