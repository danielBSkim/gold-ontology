"""Tick-by-tick check of the 5-tick strategy. Rules: results/test9_candle_continuation/TICK_RULES.md. READ ONLY: it asks MT5 for past prices and never sends an order.
Usage: py tick_test.py            (or: py tick_test.py selftest)"""
import sys, os, time, math
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); TICKS = os.path.join(HERE, "ticks")
WEEKS = [pd.Timestamp(y, m, 8) - pd.Timedelta(days=pd.Timestamp(y, m, 8).dayofweek) for y in (2025, 2026) for m in (1, 3, 5, 7, 9, 11)]

def simulate(tms, bid, ask, tf, trail, target, delay, quiet, trig=.20, stop=.50, fee=.07):
    """tms: milliseconds. Returns a list of (entry ms, net result in R). The stop and best price follow the side that closes the trade."""
    out = []; n = len(tms); size = tf * 60000; bar = -1; base = 0.0; blocked = -1; pos = 0; e = best = st = 0.0; t0 = 0; i = 0
    while i < n:
        t = tms[i]; b = bid[i]; k = t // size
        if k != bar: bar = k; base = b
        if pos == 0:
            if k != blocked and not quiet[i]:
                s = 1 if b >= base + trig - 1e-6 else (-1 if b <= base - trig + 1e-6 else 0)
                if s:
                    j = i
                    if delay:
                        while j < n - 1 and tms[j] < t + delay: j += 1
                    pos = s; e = ask[j] if s > 0 else bid[j]; best = bid[j] if s > 0 else ask[j]; st = e - s * stop; t0 = tms[j]; i = j
                    k2 = tms[j] // size
                    if k2 != bar: bar = k2; base = bid[j]
        else:
            x = b if pos > 0 else ask[i]
            if quiet[i]: out.append((t0, (pos * (x - e) - fee) / stop)); pos = 0; blocked = k
            elif target and pos * (x - e) >= target * stop - 1e-6: out.append((t0, (target * stop - fee) / stop)); pos = 0; blocked = k
            elif pos * (x - st) <= 1e-6:
                j = i
                if delay:
                    while j < n - 1 and tms[j] < t + delay: j += 1
                x = bid[j] if pos > 0 else ask[j]
                out.append((t0, (pos * (x - e) - fee) / stop)); pos = 0; i = j; k2 = tms[j] // size
                if k2 != bar: bar = k2; base = bid[j]
                blocked = k2
            elif trail and pos * (x - best) > 0:
                best = x
                if pos * (best - e) >= stop - 1e-6: st = best - pos * stop
        i += 1
    return out

EXITS = (("trail, no target", True, 0), ("trail, 3R target", True, 3), ("fixed 3R", False, 3))

def quiet_flags(tms):
    """MT5 stamps ticks in broker time, which is New York time plus 7 hours. True from 20:40 to 23:15 UK."""
    m = np.asarray(tms) // 60000; u, inv = np.unique(m, return_inverse=True)
    ny = pd.DatetimeIndex((u * 60000).astype("datetime64[ms]")) - pd.Timedelta(hours=7)
    uk = ny.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward").tz_convert("Europe/London")
    q = uk.hour * 60 + uk.minute; return ((q >= 1240) & (q < 1395))[inv]

def week(path):
    z = np.load(path); q = quiet_flags(z["t"]).tolist(); t, b, a = z["t"].tolist(), z["b"].tolist(), z["a"].tolist(); rows = []
    for tf in (1, 5, 15):
        for nm, tr, tg in EXITS:
            for lab, dl in (("instant", 0), ("realistic", 250)):
                for ms, r in simulate(t, b, a, tf, tr, tg, dl, q): rows.append((tf, nm, lab, ms, r))
    return pd.DataFrame(rows, columns=["candle", "exit", "fill", "ms", "R"])

def download():
    import MetaTrader5 as mt5
    if not mt5.initialize(): sys.exit(f"MT5 did not connect: {mt5.last_error()}")
    os.makedirs(TICKS, exist_ok=True); got = []
    for w in WEEKS:
        f = os.path.join(TICKS, f"xauusd_{w:%Y-%m-%d}.npz")
        if not os.path.exists(f):
            P = []
            for d in range(5):
                a = (w + pd.Timedelta(days=d)).tz_localize("UTC").to_pydatetime(); z = (w + pd.Timedelta(days=d + 1)).tz_localize("UTC").to_pydatetime()
                x = mt5.copy_ticks_range("XAUUSD", a, z, mt5.COPY_TICKS_INFO)
                if x is not None and len(x): P.append(x[["time_msc", "bid", "ask"]].copy())
                time.sleep(.2)
            if not P: print(f"{w:%Y-%m-%d}: no ticks in MT5"); continue
            x = np.concatenate(P); x = x[(x["bid"] > 0) & (x["ask"] > 0)]; x = x[np.argsort(x["time_msc"], kind="stable")]
            keep = np.r_[True, (np.diff(x["bid"]) != 0) | (np.diff(x["ask"]) != 0)]; x = x[keep]
            np.savez_compressed(f, t=x["time_msc"].astype(np.int64), b=x["bid"], a=x["ask"])
        z = np.load(f); sp = z["a"] - z["b"]; days = len(np.unique(z["t"] // 86400000)); got.append(f)
        print(f"{w:%Y-%m-%d}: {len(z['t']):>9,} price changes, {days} days, median spread ${np.median(sp):.2f}, price about ${np.median(z['b']):,.0f}", flush=True)
    mt5.shutdown(); return got

def report(r):
    r["year"] = pd.to_datetime(r.ms, unit="ms").dt.year; r["day"] = r.ms // 86400000; out = []
    for key, g in r.groupby(["year", "candle", "exit", "fill"]):
        d = g.groupby("day").R.sum(); w, q = g.R[g.R > 0], g.R[g.R <= 0]
        out.append((*key, len(g), len(g) / len(d), (g.R > 0).mean() * 100, w.mean() / -q.mean(), g.R.mean(), d.mean() / d.std() * math.sqrt(len(d)), (d > 0).mean() * 100))
    o = pd.DataFrame(out, columns=["year", "candle", "exit", "fill", "trades", "per_day", "win_pct", "win_loss", "avg_R", "t_by_day", "days_up_pct"])
    o.to_csv(os.path.join(HERE, "tick_results.csv"), index=False); print(o.round(3).to_string(index=False))

if __name__ == "__main__":
    pd.set_option("display.width", 200)
    if sys.argv[1:] == ["selftest"]:       # coin-flip ticks: every version should lose about the spread and commission, 0.24R
        g = np.random.default_rng(2); os.makedirs(TICKS + "_test", exist_ok=True); fs = []
        for k in range(4):
            n = 1_000_000; t = 1735776000000 + k * 7 * 86400000 + np.sort(g.integers(0, 5 * 86400000, n)); b = np.round(3000 + np.cumsum(g.choice([-.02, .02], n)), 2)
            f = os.path.join(TICKS + "_test", f"{k}.npz"); np.savez(f, t=t, b=b, a=np.round(b + .05, 2)); fs.append(f)
    else: fs = download()
    s = time.time()
    with ProcessPoolExecutor(max_workers=min(3, os.cpu_count() or 1)) as ex: r = pd.concat(ex.map(week, fs), ignore_index=True)
    report(r); print(f"done in {time.time() - s:.0f} s")
