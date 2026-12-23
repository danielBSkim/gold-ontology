"""Test 7: six candidate trading systems on daily candles.
Rules and pass marks, fixed before testing: results/test7_system_search/RULES.md

It only READS prices. It never places a trade.

    py strategies/system_lab.py fetch      download daily candles and costs from MetaTrader 5 (MT5 open)
    py strategies/system_lab.py            run the tests on the files in data/daily/
    py strategies/system_lab.py selftest   check the simulator on made-up prices
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]   # the project folder: data/ and results/ live there
DATA = ROOT / "data" / "daily"              # broker prices: never uploaded
OUT_DIR = ROOT / "results" / "test7_system_search"
SPLIT = pd.Timestamp("2020-01-01")
MARKETS = ["gold", "silver", "brent", "btc", "us500", "us100"]
SYMBOLS = {"gold": ["XAUUSD"], "silver": ["XAGUSD"], "brent": ["XBRUSD"], "btc": ["BTCUSD"],
           "us500": ["US500"], "us100": ["USTEC"]}
# Fallback costs: round trip (spread + commission + slippage) and yearly financing markup
COST = {"gold": .0004, "silver": .0015, "brent": .0010, "btc": .0012, "us500": .0003, "us100": .0003}
MARKUP = {"gold": .025, "silver": .03, "brent": .03, "btc": .15, "us500": .025, "us100": .025}
MARKS = {"sharpe": 1.0, "t": 2.4, "hit": .45, "payoff": 1.5}


# ---------------------------------------------------------------- data
def fetch():
    import MetaTrader5 as mt5
    if not mt5.initialize():
        sys.exit("Could not connect. Open MetaTrader 5, log in, and run this again.")
    DATA.mkdir(parents=True, exist_ok=True)
    costs = {}
    try:
        for m, names in SYMBOLS.items():
            sym = next((n for n in names if mt5.symbol_info(n)), None)
            if not sym:
                print(f"{m}: not found")
                continue
            mt5.symbol_select(sym, True)
            info = mt5.symbol_info(sym)
            r = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_D1, 0, 10000)
            if r is None or not len(r):
                print(f"{m}: no history")
                continue
            df = pd.DataFrame(r)[:-1]                       # drop today's unfinished candle
            df["date"] = pd.to_datetime(df["time"], unit="s")
            df[["date", "open", "high", "low", "close"]].to_csv(DATA / f"{m}.csv", index=False)
            px = df["close"].iloc[-1]
            comm = 7 / (info.trade_contract_size * px) if m in ("gold", "silver") else 0
            sp = df["spread"][df["spread"] > 0].tail(500).median() * info.point / px
            costs[m] = {"round_trip": float(2 * (0 if np.isnan(sp) else sp) + comm),
                        "swap_mode": info.swap_mode, "swap_long": info.swap_long,
                        "swap_short": info.swap_short, "contract": info.trade_contract_size, "point": info.point, "price": float(px)}
            print(f"{m}: {len(df):,} days, {df['date'].iloc[0]:%d %b %Y} to {df['date'].iloc[-1]:%d %b %Y}")
    finally:
        mt5.shutdown()
    (DATA / "costs.json").write_text(json.dumps(costs, indent=1))


def load():
    data = {}
    for m in MARKETS:
        f = DATA / f"{m}.csv"
        if f.exists():
            d = pd.read_csv(f, parse_dates=["date"]).set_index("date").sort_index().astype(float)
            d = d[(d > 0).all(axis=1)]
            d = d[(d.index.dayofweek < 5) & ~d.index.duplicated()]
            d["high"] = d[["open", "high", "low", "close"]].max(axis=1)
            d["low"] = d[["open", "high", "low", "close"]].min(axis=1)
            data[m] = d
    f = DATA / "rate.csv"                                   # US 3-month rate, percent
    rate = pd.read_csv(f, parse_dates=["date"]).set_index("date")["close"] / 100 if f.exists() else None
    f = DATA / "costs.json"
    return data, rate, json.loads(f.read_text()) if f.exists() else {}


def costs_for(m, idx, rate, broker):
    """Round-trip cost, and yearly financing paid by longs and by shorts (fractions of value)."""
    r = rate.reindex(idx, method="ffill").fillna(.02).to_numpy() if rate is not None else np.full(len(idx), .03)
    rt, lo, sh = COST[m], r + MARKUP[m], MARKUP[m] - r
    b = broker.get(m)
    if b:
        rt = max(b["round_trip"], COST[m] / 2)              # recorded spreads are often zero: keep a floor
        k = {1: b["point"], 2: 1 / b.get("contract", 1), 3: 1 / b.get("contract", 1)}.get(b["swap_mode"])
        k = k / b["price"] * 365 if k else .01 if b["swap_mode"] in (5, 6) else None
        if k and m != "brent":                              # Brent's swap swings with the oil curve: see RULES.md
            lo, sh = np.full(len(idx), -b["swap_long"] * k), np.full(len(idx), -b["swap_short"] * k)
    lo, sh = np.maximum(lo, 0), np.maximum(sh, 0)           # nobody is ever paid to hold
    return rt, lo, sh


# ---------------------------------------------------------------- indicators
def atr(d, n=20):
    p = d["close"].shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - p).abs(), (d["low"] - p).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(c, n=2):
    x = c.diff()
    up = x.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-x.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 * up / (up + dn).replace(0, np.nan)


def nights(idx):
    return np.r_[0, np.diff(idx.values).astype("timedelta64[D]").astype(float)]


# ---------------------------------------------------------------- simulators
def run_trades(d, entry, stop_atr, target_atr=None, max_days=None, exit_sig=None, cost=(0, None, None)):
    """entry: +1/-1/0 known at each close, filled next open. One position at a time, 1R risked.
    Returns daily profit in R, and a list of trades in R."""
    o, h, l, c = (d[k].to_numpy() for k in ("open", "high", "low", "close"))
    a, e = atr(d).to_numpy(), entry.to_numpy()
    x = exit_sig.to_numpy() if exit_sig is not None else np.zeros(len(d), bool)
    rt, lo, sh = cost
    lo = np.zeros(len(d)) if lo is None else lo
    sh = np.zeros(len(d)) if sh is None else sh
    nt, pnl, trades = nights(d.index), np.zeros(len(d)), []
    pos = 0
    for i in range(1, len(d)):
        if pos:                                             # held overnight
            fin = (lo if pos == 1 else sh)[i] * nt[i] / 365 * c[i - 1] / risk
            tot -= fin
            pnl[i] -= fin
        px, ref = None, c[i - 1]
        if pos and (x[i - 1] or (max_days and i - i0 >= max_days)):
            px = o[i]
        elif not pos and e[i - 1] and a[i - 1] > 0:
            pos, i0, ent, risk, tot = int(e[i - 1]), i, o[i], stop_atr * a[i - 1], 0.0
            stop = ent - pos * risk
            tgt = ent + pos * target_atr * a[i - 1] if target_atr else None
            ref = ent
            tot -= rt * ent / risk
            pnl[i] -= rt * ent / risk
        if not pos:
            continue
        if px is None:
            worst, best = (l[i], h[i]) if pos == 1 else (h[i], l[i])
            if pos * (o[i] - stop) <= 0:
                px = o[i]
            elif pos * (worst - stop) <= 0:
                px = stop
            elif tgt is not None and pos * (best - tgt) >= 0:
                px = o[i] if pos * (o[i] - tgt) > 0 else tgt
        g = pos * ((c[i] if px is None else px) - ref) / risk
        tot += g
        pnl[i] += g
        if px is not None:
            trades.append((d.index[i0], d.index[i], pos, tot))
            pos = 0
    return pd.Series(pnl, d.index), trades


def run_weights(d, w, cost):
    """w: position (fraction of account) known at each close, moved to at the next open."""
    rt, lo, sh = cost
    o, c = d["open"], d["close"]
    p1 = w.shift(1).fillna(0)                               # held from today's open
    p0 = w.shift(2).fillna(0)                               # held overnight into today
    fin = np.where(p0 > 0, lo, sh) * p0.abs() * nights(d.index) / 365
    net = p0 * (o / c.shift() - 1).fillna(0) + p1 * (c / o - 1) - fin - (p1 - p0).abs() * rt / 2
    sg = np.sign(p1)
    trades = []
    for _, g in net[sg != 0].groupby((sg != sg.shift()).cumsum()[sg != 0]):
        trades.append((g.index[0], g.index[-1], int(sg[g.index[0]]), g.sum()))
    return net, trades


# ---------------------------------------------------------------- the six systems
def trend(d, cost):
    c = d["close"]
    s = sum(np.sign(c - c.shift(n)) for n in (21, 63, 252)) / 3
    vol = c.pct_change().rolling(60).std() * np.sqrt(252)
    w = (s * .10 / vol).where(c.shift(252).notna())
    wk = d.index.to_series().dt.isocalendar().week
    return run_weights(d, w.where(wk != wk.shift()).ffill().fillna(0), cost)


def dip(d, cost):
    c = d["close"]
    e = ((c > c.rolling(200).mean()) & (rsi(c) < 10)).astype(int)
    return run_trades(d, e, 3, exit_sig=c > c.rolling(5).mean(), cost=cost)


def pullback(d, cost):
    c = d["close"]
    s50, s200, r = c.rolling(50).mean(), c.rolling(200).mean(), rsi(c)
    e = ((c > s200) & (s50 > s200) & (r < 10)).astype(int) - ((c < s200) & (s50 < s200) & (r > 90)).astype(int)
    return run_trades(d, e, 1.5, 3, 20, cost=cost)


def squeeze(d, cost):
    c = d["close"]
    s200, bw = c.rolling(200).mean(), c.rolling(20).std() / c.rolling(20).mean()
    tight = (bw.rolling(126).rank(pct=True) <= .2).shift(1, fill_value=False)
    hi, lo = d["high"].rolling(20).max().shift(), d["low"].rolling(20).min().shift()
    e = (tight & (c > hi) & (c > s200)).astype(int) - (tight & (c < lo) & (c < s200)).astype(int)
    return run_trades(d, e, 1.5, 4.5, 40, cost=cost)


def pair(d1, d2, c1, c2):
    ix = d1.index.intersection(d2.index)
    pos = [d1.index.get_indexer(ix), d2.index.get_indexer(ix)]
    d1, d2 = d1.loc[ix], d2.loc[ix]
    r = np.log(d1["close"] / d2["close"])
    z = ((r - r.rolling(60).mean()) / r.rolling(60).std()).to_numpy()
    w, p, k, wait = np.zeros(len(z)), 0, 0, False
    for i, v in enumerate(z):
        if v != v:
            continue
        if p:
            k += 1
            if p * v >= 0 or abs(v) > 3.5 or k >= 40:       # p=+1 was entered at z < -2
                wait, p = p * v < 0, 0
        elif wait:                                          # after giving up, wait for |z| < 1
            wait = abs(v) >= 1
        elif 2 < abs(v) <= 3.5:
            p, k = -int(np.sign(v)), 0
        w[i] = p
    w = pd.Series(w, ix)
    cut = lambda c, q: (c[0], c[1][q], c[2][q])
    n1, _ = run_weights(d1, w, cut(c1, pos[0]))
    n2, _ = run_weights(d2, -w, cut(c2, pos[1]))
    net, sg, trades = n1 + n2, w.shift(1).fillna(0), []
    # include the exit day (overnight move to the open plus exit cost)
    ch = (sg != sg.shift()).cumsum()
    for _, g in net[sg != 0].groupby(ch[sg != 0]):
        j = min(ix.get_loc(g.index[-1]) + 1, len(ix) - 1)
        extra = net.iloc[j] if sg.iloc[j] == 0 else 0
        trades.append((g.index[0], ix[j], int(sg[g.index[0]]), g.sum() + extra))
    return net, trades


def portfolio(parts):
    p = pd.concat([x[0] for x in parts], axis=1).sort_index()
    p = p[p.index.dayofweek < 5].fillna(0)
    return p.sum(axis=1), sorted(t for x in parts for t in x[1])


def scaled(p):
    v = p.rolling(126).std().shift(1)
    return (p * .01 / v.where(v > 0)).fillna(0)


def run_all(data, rate, broker):
    cost = {m: costs_for(m, d.index, rate, broker) for m, d in data.items()}
    f = lambda fn, ms: portfolio([fn(data[m], cost[m]) for m in ms if m in data])
    out = {"Trend": f(trend, MARKETS), "Index dip": f(dip, ["us500", "us100"]),
           "Trend pullback 2R": f(pullback, MARKETS), "Squeeze breakout 3R": f(squeeze, MARKETS)}
    prs = [pair(data[a], data[b], cost[a], cost[b]) for a, b in (("gold", "silver"), ("us100", "us500"))
           if a in data and b in data]
    if prs:
        out["Pairs"] = portfolio(prs)
    mem = [out["Trend"], out["Index dip"], out["Trend pullback 2R"]]
    combo = pd.concat([scaled(m[0]) for m in mem], axis=1).fillna(0).sum(axis=1) / 3
    # trades have different units per system: put each on its system's average absolute size
    tr = []
    for m in mem:
        k = np.mean([abs(t[3]) for t in m[1]]) if m[1] else 1
        tr += [(*t[:3], t[3] / k) for t in m[1]]
    out["Combination"] = (combo, sorted(tr))
    return out


# ---------------------------------------------------------------- statistics
def stats(pnl, trades, start=None, end=None):
    p = pnl[(pnl.index >= (start or pnl.index[0])) & (pnl.index < (end or pd.Timestamp.max))]
    if (p != 0).any():
        p = p[p.ne(0).idxmax():]
    t = np.array([x[3] for x in trades if (start is None or x[0] >= start) and (end is None or x[0] < end)])
    if len(p) < 100 or p.std() == 0 or not len(t):
        return None
    yrs, sr = len(p) / 252, p.mean() / p.std() * np.sqrt(252)
    w, ls = t[t > 0], t[t <= 0]
    cum = p.cumsum()
    dd = (cum - cum.cummax()).min() / (p.std() * np.sqrt(252))   # in years' worth of volatility
    return {"years": yrs, "sharpe": sr, "t": sr * np.sqrt(yrs), "trades": len(t), "hit": len(w) / len(t),
            "payoff": w.mean() / -ls.mean() if len(w) and len(ls) else np.nan, "drawdown_at_10pct_vol": dd * .10}


def verdict(early, late):
    if not early or not late:
        return "NO DATA"
    if early["sharpe"] <= 0 or late["t"] < MARKS["t"]:
        return "FAIL"
    return "PASS" if all(late[k] >= MARKS[k] for k in MARKS) else "EDGE ONLY"


def report(data, rate, broker):
    for m, d in data.items():
        print(f"{m:7s} {len(d):6,} days  {d.index[0]:%d %b %Y} to {d.index[-1]:%d %b %Y}")
        rt, lo, sh = costs_for(m, d.index, rate, broker)
        print(f"        round trip {rt:.3%}, financing a year: long {lo[-1]:.1%}, short {sh[-1]:.1%}")
    out, rows = run_all(data, rate, broker), []
    for name, (p, t) in out.items():
        e, l = stats(p, t, end=SPLIT), stats(p, t, start=SPLIT)
        for lab, s in (("early", e), ("later", l)):
            rows.append({"system": name, "period": lab, **(s or {}), "verdict": verdict(e, l) if lab == "later" else ""})
    for m in ("us500", "gold"):                             # yardstick: just holding, financing charged
        if m in data:
            d = data[m]
            p, _ = run_weights(d, pd.Series(1.0, d.index), costs_for(m, d.index, rate, broker))
            for lab, q in (("early", p[p.index < SPLIT]), ("later", p[p.index >= SPLIT])):
                if len(q) > 100:
                    rows.append({"system": f"(hold {m})", "period": lab, "years": len(q) / 252,
                                 "sharpe": q.mean() / q.std() * np.sqrt(252)})
    r = pd.DataFrame(rows)
    print(r.round(2).to_string(index=False, na_rep=""))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    r.to_csv(OUT_DIR / "system_lab.csv", index=False)
    return out, r


# ---------------------------------------------------------------- self test
def selftest():
    ix = pd.bdate_range("2020-01-01", periods=60)
    d = pd.DataFrame({"open": 100., "high": 101., "low": 99., "close": 100.}, ix)   # ATR = 2
    e = pd.Series(0, ix)
    e.iloc[30] = 1
    def case(**kw):
        x = d.copy()
        for k, v in kw.items():
            x.iloc[32, x.columns.get_loc(k)] = v
        return run_trades(x, e, 1.5, 3, 20)[1][0][3]
    assert abs(case(high=107.) - 2) < 1e-9, "target pays 2R"
    assert abs(case(low=96.) + 1) < 1e-9, "stop costs 1R"
    assert abs(case(high=107., low=96.) + 1) < 1e-9, "both touched: stop counts"
    assert abs(case(open=94., low=93.) + 2) < 1e-9, "gap fills at the open"
    pn, tr = run_trades(d, e, 1.5, 3, 20, cost=(.01, np.full(60, .1), np.zeros(60)))
    assert abs(tr[0][3] + (1 + 100 * .1 * 28 / 365) / 3) < 1e-9 and abs(pn.sum() - tr[0][3]) < 1e-9, "costs"
    # random prices: no system may make money before costs, and signals must not peek ahead
    # (many small steps a day, because a coarse path jumps past stops and flatters level fills)
    rng, res, k_ = np.random.default_rng(1), {}, 400
    for k in range(20):
        data = {}
        for m in MARKETS:
            n, ix = 5000, pd.bdate_range("2006-01-01", periods=5000)
            s = np.exp(np.cumsum(rng.normal(0, .01 / np.sqrt(k_), n * k_) - .01 ** 2 / 2 / k_)).reshape(n, k_) * 100
            data[m] = pd.DataFrame({"open": s[:, 0], "high": s.max(1), "low": s.min(1), "close": s[:, -1]}, ix)
        global COST, MARKUP
        keep = COST, MARKUP
        COST, MARKUP = dict.fromkeys(MARKETS, 0), dict.fromkeys(MARKETS, 0)
        z = pd.Series(0.0, pd.DatetimeIndex(["2000-01-01"]))
        for nme, (p, t) in run_all(data, z, {}).items():
            res.setdefault(nme, []).append(stats(p, t)["sharpe"])
        COST, MARKUP = keep
    bad = False
    for nme, v in res.items():
        m, se = np.mean(v), np.std(v, ddof=1) / np.sqrt(len(v))
        ok = abs(m) < 3.5 * se + .02
        bad = bad or not ok
        print(f"{nme:20s} average Sharpe on random prices {m:+.2f} (+/- {2 * se:.2f})")
    assert not bad, "a system makes money on random prices"
    print("Self test passed")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "fetch":
        fetch()
    elif cmd == "selftest":
        selftest()
    else:
        dat, rt, br = load()
        if not dat:
            sys.exit("No price files yet. Run: py strategies/system_lab.py fetch")
        report(dat, rt, br)
