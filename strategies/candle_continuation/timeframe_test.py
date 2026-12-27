"""5-minute and 15-minute candle continuation. Rules: results/test9_candle_continuation/TIMEFRAME_RULES.md. Never talks to MT5 or places a trade.
Usage: py timeframe_test.py <1-minute gold pickle>"""
import sys, os
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import candle_continuation as cc

@njit(cache=True, nogil=True)
def simulate(o, h, l, c, bar, base, trig, stop, ok, closing, order, trail, target):
    """bar: number of the 5 or 15-minute candle; base: its open. order 0 nearer end first, 1 farther, 2 best for the trade, 3 worst."""
    out = []; pos = 0; e = r = peak = 0.0; i0 = 0; blocked = -1; pts = np.zeros(4)
    for i in range(len(o)):
        if pos != 0 and closing[i]: out.append((i0, i, pos * (o[i] - e), r)); pos = 0; blocked = bar[i]
        near = (h[i] - o[i]) <= (o[i] - l[i]); hf = near if order == 0 else not near
        if order >= 2: hf = near if pos == 0 else ((pos > 0) == (order == 2))
        pts[0] = o[i]; pts[1] = h[i] if hf else l[i]; pts[2] = l[i] if hf else h[i]; pts[3] = c[i]
        if pos != 0:
            st = e - pos * r
            if trail and pos * (peak - e) >= r - 1e-9: st = peak - pos * r
            if pos * (o[i] - st) <= 0: out.append((i0, i, pos * (o[i] - e), r)); pos = 0; blocked = bar[i]; continue
        for g in range(3):
            p, q = pts[g], pts[g + 1]
            if pos == 0 and ok[i] and bar[i] != blocked:
                b, s = base[i] + trig[i], base[i] - trig[i]
                if max(p, q) >= b - 1e-9: pos = 1; e = max(b, o[i]) if g == 0 else b
                elif min(p, q) <= s + 1e-9: pos = -1; e = min(s, o[i]) if g == 0 else s
                if pos != 0: i0 = i; r = stop[i]; peak = e; p = e; blocked = bar[i]
            if pos != 0:
                if pos * (q - p) > 0:
                    if target > 0 and pos * (q - e) >= target * r - 1e-9: out.append((i0, i, target * r, r)); pos = 0; blocked = bar[i]
                    elif pos * (q - peak) > 0: peak = q
                else:
                    st = e - pos * r
                    if trail and pos * (peak - e) >= r - 1e-9: st = peak - pos * r
                    if pos * (q - st) <= 1e-9: out.append((i0, i, pos * (st - e), r)); pos = 0; blocked = bar[i]
    return out

EXITS = {"T1 trail": (True, 0.0), "T2 trail+3R": (True, 3.0), "fixed 3R": (False, 3.0)}

def coin(d):
    """coin-flip prices with the same candle sizes as d; the true average before costs is zero"""
    g = np.random.default_rng(7); sig = ((d.high - d.low) / 1.6).to_numpy(); last = 2000.; P = []
    for a in range(0, len(d), 20000):
        x = g.choice(np.array([-1, 1], np.float32), (len(sig[a:a+20000]), 400)) * (sig[a:a+20000, None] / 20).astype(np.float32)
        s = last + np.cumsum(x.ravel().astype(float)).reshape(x.shape); op = np.r_[last, s[:-1, -1]]; last = s[-1, -1]
        P.append(np.c_[op, np.maximum(op, s.max(1)), np.minimum(op, s.min(1)), s[:, -1]])
    f = pd.DataFrame(np.concatenate(P), columns=["open", "high", "low", "close"]); f["spread_usd"] = d.spread_usd.to_numpy(); f["utc"] = d.utc.to_numpy()
    return f

def one(nm, q, tf):
    d, m, quiet, mx, _, _, cost = cc.prepare(q); b = d.utc.dt.floor(f"{tf}min"); bar = (b != b.shift()).cumsum().to_numpy()
    G = d.groupby(bar); base = G.open.transform("first").to_numpy(); rg = (G.high.max() - G.low.min()).rolling(60).mean().shift(1)
    sc = pd.Series(bar).map(rg).to_numpy(float); p = [d[x].to_numpy(float) for x in ("open", "high", "low", "close")]
    days = pd.DatetimeIndex(d.utc.dt.normalize().unique()); days = days[days.dayofweek < 5]; rows = []
    for dist, st in (("same ticks", np.full(len(d), .5)), ("scaled", np.nan_to_num(sc))):
        for ex, (tr, tg) in EXITS.items():
            T = [simulate(*p, bar, base, .4 * st, st, ~quiet & (st > 0), mx, k, tr, tg) for k in range(4)]
            S = [cc.stats(t, d, cost, days) for t in T]; H = [cc.stats(t, d, cost, days, 1.5)["net"] for t in T]; z = S[0]; a = np.array(T[0])
            yr = pd.Series((a[:, 2] - cost[a[:, 0].astype(int)]) / a[:, 3]).groupby(d.utc.dt.year.to_numpy()[a[:, 0].astype(int)]).mean().round(3).to_dict()
            rows.append(dict(period=nm, candle=tf, distances=dist, exit=ex, trades=len(a), stop=np.median(a[:, 3]), **{x: z[x] for x in ("per_day", "hit", "payoff", "gross", "cost", "net")},
                             net_low=min(s["net"] for s in S), net_high=max(s["net"] for s in S), net_cost150=min(H), sharpe=z["sharpe"], t=z["t"], day_pct=z["day_pct"], by_year=yr))
    return rows

if __name__ == "__main__":
    pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40)
    d = pd.read_pickle(sys.argv[1]); d = d[(d[["open", "high", "low", "close"]] > 0).all(axis=1)].drop_duplicates("utc", keep="last").sort_values("utc")
    d = d[(d.utc >= "2018-07-01") & (d.utc < "2025-01-01")]                # 2025 onwards stays sealed
    A, B = d[d.utc < "2024-01-01"], d[d.utc >= "2024-01-01"]
    jobs = [(n, q, tf) for n, q in (("coin flip", coin(B)), ("design 2018-23", A), ("check 2024", B)) for tf in (5, 15)]
    with ThreadPoolExecutor(4) as ex: r = pd.DataFrame([x for y in ex.map(lambda j: one(*j), jobs) for x in y])
    r.to_csv("timeframe_results.csv", index=False); print(r.drop(columns="by_year").round(3).to_string(index=False))
    for x in r[(r.period != "coin flip") & (r.distances == "scaled")].itertuples(): print(x.period, x.candle, x.exit, x.by_year)
