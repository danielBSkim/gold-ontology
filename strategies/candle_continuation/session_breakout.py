"""Session-open breakout test. Rules: SESSION_BREAKOUT_RULES.md in results/test9_candle_continuation/. Never talks to MT5 or places a trade.
Usage: py session_breakout.py <1-minute gold pickle>     or     py session_breakout.py selftest"""
import sys
import numpy as np, pandas as pd
from numba import njit

@njit(cache=True)
def simulate(o, h, l, c, sess, k, cost, closing, width, best, confirm):
    """sess: session number (-1 outside), k: minutes since that session's open. Returns entry, exit, side, gross $, stop $, session."""
    out = []; pos = 0; e = st = tg = r = 0.0; i0 = 0; cur = -1; hi = lo = 0.0; seen = 0; did_l = did_s = False; pend = 0; ps = -1
    for i in range(len(o)):
        s = sess[i]
        if s != -1 and s != cur: cur = s; hi = -1e9; lo = 1e9; seen = 0; did_l = did_s = False; pend = 0
        if s != -1 and k[i] < width: hi = max(hi, h[i]); lo = min(lo, l[i]); seen += 1
        entered = False
        if pos != 0 and closing[i]: out.append((i0, i, pos, pos * (o[i] - e), r, ps)); pos = 0
        if pos == 0 and s != -1 and not closing[i] and width <= k[i] < width + 120 and seen >= width - 2 and hi - lo >= 10 * cost[i]:
            side = 0; px = 0.0
            if confirm:
                if pend != 0: side = pend; px = o[i]; pend = 0
                elif c[i] > hi and not did_l: pend = 1
                elif c[i] < lo and not did_s: pend = -1
                if side == 1 and px <= lo or side == -1 and px >= hi: side = 0
            else:
                up = h[i] > hi and not did_l; dn = l[i] < lo and not did_s
                if up and dn: side = 1 if o[i] - lo > hi - o[i] else -1      # nearer edge first; the stop then counts below
                elif up: side = 1
                elif dn: side = -1
                if side == 1: px = max(o[i], hi)
                if side == -1: px = min(o[i], lo)
            if side != 0:
                pos = side; e = px; st = lo if side == 1 else hi; r = abs(e - st); tg = e + side * 3 * r; i0 = i; ps = s; entered = True
                if side == 1: did_l = True
                else: did_s = True
        if pos != 0:
            if not entered and pos * (o[i] - st) <= 0: out.append((i0, i, pos, pos * (o[i] - e), r, ps)); pos = 0; continue
            hs = l[i] <= st if pos == 1 else h[i] >= st
            ht = h[i] >= tg if pos == 1 else l[i] <= tg
            if hs and entered and not confirm and best:       # the stop side may have been touched before the entry
                hs = c[i] <= st if pos == 1 else c[i] >= st
            if hs and ht: hs = not best
            if hs: out.append((i0, i, pos, -r, r, ps)); pos = 0
            elif ht: out.append((i0, i, pos, 3 * r, r, ps)); pos = 0
    return out

def prepare(d):
    d = d.reset_index(drop=True); u = d.utc.dt.tz_localize("UTC")
    uk = u.dt.tz_convert("Europe/London"); ny = u.dt.tz_convert("America/New_York")
    mu = (uk.dt.hour * 60 + uk.dt.minute).to_numpy(); mn = (ny.dt.hour * 60 + ny.dt.minute).to_numpy()
    day = (d.utc.dt.normalize() - pd.Timestamp("2000-01-01")).dt.days.to_numpy()
    sess = np.full(len(d), -1); k = np.zeros(len(d), int)
    a = (mu >= 480) & (mu < 480 + 180); sess[a] = day[a] * 2; k[a] = mu[a] - 480
    b = (mn >= 570) & (mn < 570 + 180); sess[b] = day[b] * 2 + 1; k[b] = mn[b] - 570
    return d, sess, k, (d.spread_usd.clip(lower=.05) + .10).to_numpy(), (mu >= 1240) | (mu < 60)

def trades(d, version, best):
    d, sess, k, cost, closing = prepare(d)
    p = [d[x].to_numpy(float) for x in ("open", "high", "low", "close")]
    t = pd.DataFrame(simulate(*p, sess, k, cost, closing, 30 if version == "W" else 15, best, version == "K"),
                     columns=["i", "j", "side", "gross", "risk", "sess"])
    t["utc"] = d.utc.to_numpy()[t.i]; t["cost"] = cost[t.i]; t["ny"] = t.sess % 2
    t["mins"] = (d.utc.to_numpy()[t.j] - d.utc.to_numpy()[t.i]) / np.timedelta64(1, "m")
    days = pd.DatetimeIndex(d.utc.dt.normalize().unique())
    return t, days[days.dayofweek < 5]

def stats(t, days, ck=1.0):
    R = (t.gross - ck * t.cost) / t.risk
    x = R.groupby(t.utc.dt.normalize()).sum().reindex(days, fill_value=0); eq = x.cumsum(); w, q = R[R > 0], R[R <= 0]
    return dict(trades=len(R), per_day=len(R) / len(days), hit=(R > 0).mean() * 100, payoff=w.mean() / -q.mean(),
                gross=(t.gross / t.risk).mean(), cost=(t.cost / t.risk).mean(), net=R.mean(), sharpe=x.mean() / x.std() * 252**.5,
                t=x.mean() / x.std() * len(x)**.5, drawdown_R=(eq.cummax() - eq).max(), risk_usd=t.risk.median())

if __name__ == "__main__":
    pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
    if sys.argv[1] == "selftest":
        g = np.random.default_rng(3); P = []; days = pd.bdate_range("2010-01-01", periods=2500)
        for a in days:                                   # coin-flip prices, 07:00 to 21:00 UTC
            s = 2000 + np.cumsum(g.choice([-.02, .02], 840 * 200)).reshape(840, 200)
            P.append(pd.DataFrame(dict(open=np.r_[2000, s[:-1, -1]], high=s.max(1), low=s.min(1), close=s[:, -1], spread_usd=.05, utc=pd.date_range(a + pd.Timedelta("7h"), periods=840, freq="min"))))
        d = pd.concat(P); d["high"] = d[["high", "open"]].max(axis=1); d["low"] = d[["low", "open"]].min(axis=1)
        for v in "MKW":
            for b in (False, True):
                t, dd = trades(d, v, b); g_ = t.gross / t.risk; print(v, "best " if b else "worst", len(t), "gross %.3f +- %.3f" % (g_.mean(), g_.std() / len(t)**.5))
        sys.exit()
    d = pd.read_pickle(sys.argv[1]); d = d[(d[["open", "high", "low", "close"]] > 0).all(axis=1)].drop_duplicates("utc", keep="last").sort_values("utc")
    d = d[d.utc < "2025-01-01"]                          # 2025 onwards stays sealed
    rows = []
    for nm, q in (("design 2018-23", d[(d.utc >= "2018-07-01") & (d.utc < "2024-01-01")]), ("check 2024", d[d.utc >= "2024-01-01"])):
        for v in "MKW":
            for b in (False, True):
                t, days = trades(q, v, b)
                for ck in (1.0, 1.5): rows.append(dict(period=nm, version=v, case="best" if b else "worst", costs=ck, **stats(t, days, ck)))
            t, days = trades(q, v, False); R = (t.gross - t.cost) / t.risk
            print(nm, v, "by year", R.groupby(t.utc.dt.year).sum().round(1).to_dict(), "| London %.3f, New York %.3f" % (R[t.ny == 0].mean(), R[t.ny == 1].mean()),
                  "| buys %.3f, sells %.3f" % (R[t.side == 1].mean(), R[t.side == -1].mean()), "| median minutes", t.mins.median())
    r = pd.DataFrame(rows); r.to_csv("results.csv", index=False); print(r.round(3).to_string(index=False))
