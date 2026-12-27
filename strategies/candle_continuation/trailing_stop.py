"""Trailing stop test. Rules: TRAILING_RULES.md in results/test9_candle_continuation/. Never talks to MT5 or places a trade.
Usage: py trailing_stop.py <1-minute gold pickle>"""
import sys, os
import numpy as np, pandas as pd
from numba import njit
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "session-breakout")]
import candle_continuation as cc, session_breakout as sb

@njit(cache=True)
def simulate(o, h, l, c, buy, sell, stop_l, stop_s, ok, closing, group, order, trail, target):
    """buy/sell: price that opens a trade in candle i (nan = none); stop_l/stop_s: starting stop distance in $.
    group: -1, or a session number allowing one buy and one sell each. order: 0 nearer end first, 1 farther first,
    2 best for the trade first, 3 worst first. target in R (0 = none). Each candle is walked open, end, end, close."""
    out = []; pos = 0; e = r = peak = 0.0; i0 = 0; cur = -1; dl = ds = False; pts = np.zeros(4)
    for i in range(len(o)):
        if group[i] != -1 and group[i] != cur: cur = group[i]; dl = ds = False
        if pos != 0 and closing[i]: out.append((i0, i, pos * (o[i] - e), r)); pos = 0
        fresh = pos == 0
        near = (h[i] - o[i]) <= (o[i] - l[i])
        hf = near if order == 0 else (not near)
        if order >= 2: hf = near if pos == 0 else ((pos > 0) == (order == 2))
        pts[0] = o[i]; pts[1] = h[i] if hf else l[i]; pts[2] = l[i] if hf else h[i]; pts[3] = c[i]
        if pos != 0:                                    # opened beyond the stop
            st = e - pos * r
            if trail and pos * (peak - e) >= r - 1e-9: st = peak - pos * r
            if pos * (o[i] - st) <= 0: out.append((i0, i, pos * (o[i] - e), r)); pos = 0; continue
        done = False
        for g in range(3):
            p, q = pts[g], pts[g + 1]
            if pos == 0 and fresh and not done and ok[i]:
                bl = buy[i] if not (group[i] != -1 and dl) else np.nan
                se = sell[i] if not (group[i] != -1 and ds) else np.nan
                if max(p, q) >= bl - 1e-9 and stop_l[i] > 0: pos = 1; e = max(bl, o[i]) if g == 0 else bl; r = stop_l[i] + (e - bl); dl = True
                elif min(p, q) <= se + 1e-9 and stop_s[i] > 0: pos = -1; e = min(se, o[i]) if g == 0 else se; r = stop_s[i] + (se - e); ds = True
                if pos != 0: i0 = i; peak = e; p = e; fresh = False
            if pos != 0:
                if pos * (q - p) > 0:
                    if target > 0 and pos * (q - e) >= target * r - 1e-9: out.append((i0, i, target * r, r)); pos = 0; done = True
                    elif pos * (q - peak) > 0: peak = q
                else:
                    st = e - pos * r
                    if trail and pos * (peak - e) >= r - 1e-9: st = peak - pos * r
                    if pos * (q - st) <= 1e-9: out.append((i0, i, pos * (st - e), r)); pos = 0; done = True
    return out

EXITS = {"fixed 3R": (False, 3.0), "T1 trail, no target": (True, 0.0), "T2 trail, 3R target": (True, 3.0)}

def cases(q):
    """yields name, frame, cost, days, args for simulate"""
    d, m, quiet, mx, rng, tr, cost = cc.prepare(q); n = len(d); V = cc.versions(rng, tr, m, quiet)
    days = pd.DatetimeIndex(d.utc.dt.normalize().unique()); days = days[days.dayofweek < 5]
    p = [d[x].to_numpy(float) for x in ("open", "high", "low", "close")]
    for k in "ABCF":
        tg, st, al, as_, ok, _ = V[k]; st = np.nan_to_num(st)
        yield k, d, cost, days, (*p, np.where(al, p[0] + tg, np.nan), np.where(as_, p[0] - tg, np.nan), st, st, ok & (st > 0), mx, np.full(n, -1))
    d2, sess, k, cost2, closing = sb.prepare(q)
    x = pd.DataFrame(dict(s=sess, k=k, h=d2.high, l=d2.low)); w = x[(x.s != -1) & (x.k < 15)].groupby("s").agg(h=("h", "max"), l=("l", "min"), n=("h", "size"))
    hi = x.s.map(w.h).to_numpy(float); lo = x.s.map(w.l).to_numpy(float); cnt = x.s.map(w.n).fillna(0).to_numpy()
    ok = (sess != -1) & (k >= 15) & (k < 135) & (cnt >= 13) & (hi - lo >= 10 * cost2) & ~closing
    R = np.nan_to_num(hi - lo)
    yield "M", d2, cost2, days, (*p, hi + .01, lo - .01, R + .01, R + .01, ok, closing, sess)

if __name__ == "__main__":
    pd.set_option("display.width", 220); rows = []
    d = pd.read_pickle(sys.argv[1]); d = d[(d[["open", "high", "low", "close"]] > 0).all(axis=1)].drop_duplicates("utc", keep="last").sort_values("utc")
    d = d[(d.utc >= "2018-07-01") & (d.utc < "2025-01-01")]          # 2025 onwards stays sealed
    g = np.random.default_rng(5); n = 250_000                           # coin-flip market of similar candle size
    s = 2000 + np.cumsum(g.choice([-.01, .01], (n, 1500)).astype(np.float32).ravel().astype(float)).reshape(n, 1500)
    u = pd.DataFrame({"t": pd.date_range("2018-07-02", periods=2 * n, freq="min")}).t; u = u[u.dt.dayofweek < 5].iloc[:n]
    f = pd.DataFrame(dict(open=np.r_[2000, s[:-1, -1]], high=s.max(1), low=s.min(1), close=s[:, -1], spread_usd=.05, utc=u.to_numpy()))
    f["high"] = f[["high", "open"]].max(axis=1); f["low"] = f[["low", "open"]].min(axis=1)
    for nm, q in (("coin flip", f), ("design 2018-23", d[d.utc < "2024-01-01"]), ("check 2024", d[d.utc >= "2024-01-01"])):
        for k, dd, cost, days, a in cases(q):
            for ex, (tr, tg) in EXITS.items():
                S = [cc.stats(simulate(*a, order, tr, tg), dd, cost, days) for order in range(4)]
                nets = [z["net"] for z in S]; z = S[0]
                rows.append(dict(period=nm, version=k, exit=ex, per_day=z["per_day"], hit=z["hit"], payoff=z["payoff"], gross=z["gross"], cost=z["cost"],
                                 net=z["net"], net_low=min(nets), net_high=max(nets), sharpe=z["sharpe"], t=z["t"], day_pct=z["day_pct"]))
    r = pd.DataFrame(rows); r.to_csv("trailing_results.csv", index=False); print(r.round(3).to_string(index=False))
