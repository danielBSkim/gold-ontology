"""One-minute candle continuation test. Rules: RULES.md in results/test9_candle_continuation/. Never talks to MT5 or places a trade.
Usage: py candle_continuation.py <1-minute gold pickle>     or     py candle_continuation.py selftest"""
import sys
import numpy as np, pandas as pd
from numba import njit

@njit(cache=True)
def simulate(o, h, l, c, trig, stop, allow_l, allow_s, entry_ok, must_exit, rr, mode, flip):
    """mode 0 worst case, 1 best case, 2 middle guess. Returns entry index, exit index, gross $ and stop $."""
    out = []; pos = 0; e = r = 0.0; i0 = 0; eps = 1e-6
    for i in range(len(o)):
        up_first = (h[i] - o[i]) <= (o[i] - l[i])
        if pos != 0:
            if must_exit[i] or i - i0 > 1500:
                out.append((i0, i, pos * (o[i] - e), r)); pos = 0
            else:
                st = e - pos * r; tg = e + pos * rr * r
                if pos * (o[i] - st) <= eps: out.append((i0, i, pos * (o[i] - e), r)); pos = 0
                else:
                    hs = (l[i] <= st + eps) if pos > 0 else (h[i] >= st - eps)
                    ht = (h[i] >= tg - eps) if pos > 0 else (l[i] <= tg + eps)
                    if hs and ht:
                        win = mode == 1 or (mode == 2 and up_first == (pos > 0))
                        out.append((i0, i, rr * r if win else -r, r)); pos = 0
                    elif hs: out.append((i0, i, -r, r)); pos = 0
                    elif ht: out.append((i0, i, rr * r, r)); pos = 0
            continue                      # a candle in which a trade was open never starts another
        if not entry_ok[i] or np.isnan(stop[i]): continue
        t = trig[i]; R = stop[i]
        best_v = 0.0; best_state = 0; best_pos = 0; have = False
        up = h[i] >= o[i] + t - eps; dn = l[i] <= o[i] - t + eps
        for side in (1, -1):              # side = direction of the first trigger touched
            if side == 1 and not up: continue
            if side == -1 and not dn: continue
            if up and dn and mode == 2 and up_first != (side == 1): continue
            d = -side if flip else side
            if (d == 1 and not allow_l[i]) or (d == -1 and not allow_s[i]): continue
            en = o[i] + side * t; st = en - d * R; tg = en + d * rr * R
            hs = (l[i] <= st + eps) if d > 0 else (h[i] >= st - eps)
            ht = (h[i] >= tg - eps) if d > 0 else (l[i] <= tg + eps)
            if hs and ht: win = mode == 1 or (mode == 2 and up_first == (d > 0))
            else: win = ht
            state = 0 if not (hs or ht) else 1
            v = d * (c[i] - en) if state == 0 else (rr * R if win else -R)
            if not have or (mode == 1 and v > best_v) or (mode == 0 and v < best_v):
                have = True; best_v = v; best_state = state; best_pos = d; e_new = en
        if have:
            if best_state: out.append((i, i, best_v, R))
            else: pos = best_pos; e = e_new; r = R; i0 = i
    return out

def prepare(d):
    d = d.reset_index(drop=True)
    uk = d.utc.dt.tz_localize("UTC").dt.tz_convert("Europe/London")
    m = (uk.dt.hour * 60 + uk.dt.minute).to_numpy()
    quiet = (m >= 1240) & (m < 1395)
    gap = d.utc.diff().dt.total_seconds().to_numpy() > 3600 * 5
    rng = (d.high - d.low).rolling(60).mean().shift(1).to_numpy()
    tr = (d.close.shift(1) - d.close.shift(61)).to_numpy()
    cost = (d.spread_usd.clip(lower=.05) + .10).to_numpy()
    return d, m, quiet, quiet | gap, rng, tr, cost

def versions(rng, tr, m, quiet):
    n = len(m); yes = np.ones(n, bool); S = np.maximum(3 * rng, 1.5); us = (m >= 780) & (m < 1020)
    f = lambda x: np.full(n, x)
    return {"A": (f(.02), f(.05), yes, yes, ~quiet, False), "B": (f(.20), f(.50), yes, yes, ~quiet, False),
            "C": (.4*S, S, yes, yes, ~quiet, False), "D": (.4*S, S, tr > 0, tr < 0, ~quiet, False),
            "E": (.4*S, S, yes, yes, ~quiet & us, False), "F": (.4*S, S, tr > 0, tr < 0, ~quiet & us, False),
            "G": (.4*S, S, yes, yes, ~quiet, True)}

def stats(tr, d, cost, days, ck=1.0):
    a = np.array(tr); i = a[:, 0].astype(int); R = (a[:, 2] - ck * cost[i]) / a[:, 3]
    day = d.utc.dt.normalize().to_numpy()[i]
    x = pd.Series(R).groupby(day).sum().reindex(days, fill_value=0)
    w, q = R[R > 0], R[R <= 0]
    return dict(per_day=len(R)/len(days), hit=(R > 0).mean()*100, payoff=w.mean()/-q.mean() if len(w) else np.nan,
                gross=(a[:, 2]/a[:, 3]).mean(), cost=(cost[i]/a[:, 3]).mean(), net=R.mean(),
                sharpe=x.mean()/x.std()*252**.5, t=x.mean()/x.std()*len(x)**.5, day_pct=x.mean()*.1)

def run(d, which="ABCDEFG"):
    d, m, quiet, mx, rng, tr, cost = prepare(d); V = versions(rng, tr, m, quiet)
    p = [d[k].to_numpy(float) for k in ("open", "high", "low", "close")]
    days = pd.DatetimeIndex(d.utc.dt.normalize().unique()); days = days[days.dayofweek < 5]; rows = []
    for k in which:
        tg, st, al, as_, ok, fl = V[k]
        for mode, nm in enumerate(("worst", "best", "middle")):
            t = simulate(*p, tg, st, al, as_, ok, mx, 3.0, mode, fl)
            for ck in (1.0, 1.5): rows.append(dict(version=k, case=nm, costs=ck, **stats(t, d, cost, days, ck)))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    pd.set_option("display.width", 200)
    if sys.argv[1] == "selftest":
        # a pure coin-flip market: before costs the true average must sit between the worst and best cases
        g = np.random.default_rng(1); n = 300_000; s = np.cumsum(g.choice([-.01, .01], (n, 1200)).astype(np.float32).ravel().astype(np.float64)) + 2000
        s = s.reshape(n, 1200); d = pd.DataFrame(dict(open=s[:, 0], high=s.max(1), low=s.min(1), close=s[:, -1], spread_usd=.05))
        d["utc"] = pd.date_range("2020-01-01", periods=n, freq="min")
        r = run(d); print(r[r.costs == 1][["version", "case", "per_day", "gross"]].round(3).to_string(index=False)); sys.exit()
    d = pd.read_pickle(sys.argv[1]); d = d[(d[["open","high","low","close"]] > 0).all(axis=1)].drop_duplicates("utc", keep="last").sort_values("utc")
    d = d[d.utc < "2025-01-01"]           # 2025 onwards stays sealed
    parts = []
    for nm, q in (("design 2018-2023", d[(d.utc >= "2018-07-01") & (d.utc < "2024-01-01")]), ("check 2024", d[d.utc >= "2024-01-01"])):
        r = run(q); r.insert(0, "period", nm); parts.append(r)
    r = pd.concat(parts); r.to_csv("results.csv", index=False); print(r[r.costs == 1].round(3).to_string(index=False))
    print(r[(r.costs == 1.5) & (r.case == "best")][["period","version","net","sharpe"]].round(3).to_string(index=False))
