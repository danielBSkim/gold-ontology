"""The backtest engine of the trader's desk.

Rules are read from a plain dictionary (see `check`), signals come from completed candles of the
chosen timeframe, and orders are followed through the 1-minute candles inside each one, so a dip
before a breakout is not mistaken for a stop after it. It only calculates. It never trades.
"""
import math
from array import array

import numpy as np
import pandas as pd

TF = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400, "D1": 86400}
DAY = 86400


class RuleError(ValueError):
    """Something in the strategy can't be tested. The message is shown to the user."""


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------- candles
class Bars:
    """Candles as arrays: t (server time, seconds), o, h, l, c, s (spread in price units)."""

    def __init__(self, t, o, h, l, c, s):
        self.t = np.asarray(t, dtype=np.int64)
        self.o, self.h, self.l, self.c, self.s = (np.asarray(x, dtype=np.float64) for x in (o, h, l, c, s))

    def __len__(self):
        return len(self.t)

    def cut(self, a, b):
        return Bars(*(x[a:b] for x in (self.t, self.o, self.h, self.l, self.c, self.s)))


def resample(b, sec):
    """Longer candles from shorter ones. Returns them with the first and last+1 row of each."""
    if not len(b):
        return b, np.zeros(0, np.int64), np.zeros(0, np.int64)
    key = b.t // sec
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    last = np.r_[first[1:], len(b)]
    out = Bars(key[first] * sec, b.o[first], np.maximum.reduceat(b.h, first), np.minimum.reduceat(b.l, first),
               b.c[last - 1], np.add.reduceat(b.s, first) / (last - first))
    return out, first, last


# ---------------------------------------------------------------- indicators
def atr(b, n):
    """Average true range, smoothed the Turtle way."""
    p = np.r_[np.nan, b.c[:-1]]
    tr = np.fmax(b.h - b.l, np.fmax(np.abs(b.h - p), np.abs(b.l - p)))
    return pd.Series(tr).ewm(alpha=1 / n, adjust=False, min_periods=n).mean().to_numpy()


def _daily(b, f):
    """A value worked out on completed days, given to every candle of the next day."""
    d, first, last = resample(b, DAY)
    v = np.r_[np.nan, f(d)[:-1]]
    return np.repeat(v, last - first)


def _rsi(b, n):
    x = pd.Series(b.c).diff()
    up = x.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-x.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return (100 * up / (up + dn).replace(0, np.nan)).to_numpy()


def _macd(b, n):
    c = pd.Series(b.c)
    m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    return (m - m.ewm(span=9, adjust=False).mean()).to_numpy()


def _roll(x, n):
    return pd.Series(x).rolling(n)


# id: (name shown, needs a length, default length, what it flips to for sells, group, function)
# group "price" flips by swapping sides, "zero" flips around 0, "rsi" around 50, "none" never flips
IND = {
    "close": ("Close", 0, 0, "close", "price", lambda b, n: b.c),
    "open": ("Open", 0, 0, "open", "price", lambda b, n: b.o),
    "high": ("High", 0, 0, "low", "price", lambda b, n: b.h),
    "low": ("Low", 0, 0, "high", "price", lambda b, n: b.l),
    "sma": ("Simple average", 1, 50, "sma", "price", lambda b, n: _roll(b.c, n).mean().to_numpy()),
    "ema": ("Exponential average", 1, 20, "ema", "price",
            lambda b, n: pd.Series(b.c).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()),
    "dsma": ("Daily average (days)", 1, 200, "dsma", "price",
             lambda b, n: _daily(b, lambda d: _roll(d.c, n).mean().to_numpy())),
    "highest": ("Highest high before this candle", 1, 20, "lowest", "price",
                lambda b, n: _roll(b.h, n).max().shift(1).to_numpy()),
    "lowest": ("Lowest low before this candle", 1, 20, "highest", "price",
               lambda b, n: _roll(b.l, n).min().shift(1).to_numpy()),
    "pdh": ("Yesterday's high", 0, 0, "pdl", "price", lambda b, n: _daily(b, lambda d: d.h)),
    "pdl": ("Yesterday's low", 0, 0, "pdh", "price", lambda b, n: _daily(b, lambda d: d.l)),
    "bbu": ("Upper Bollinger band", 1, 20, "bbl", "price",
            lambda b, n: (_roll(b.c, n).mean() + 2 * _roll(b.c, n).std(ddof=0)).to_numpy()),
    "bbl": ("Lower Bollinger band", 1, 20, "bbu", "price",
            lambda b, n: (_roll(b.c, n).mean() - 2 * _roll(b.c, n).std(ddof=0)).to_numpy()),
    "rsi": ("RSI", 1, 14, "rsi", "rsi", _rsi),
    "change": ("Change over N candles, %", 1, 10, "change", "zero",
               lambda b, n: (pd.Series(b.c).pct_change(n) * 100).to_numpy()),
    "z": ("Distance from average, in SDs", 1, 20, "z", "zero",
          lambda b, n: ((pd.Series(b.c) - _roll(b.c, n).mean()) / _roll(b.c, n).std(ddof=0).replace(0, np.nan)).to_numpy()),
    "macd": ("MACD histogram (12, 26, 9)", 0, 0, "macd", "zero", _macd),
    "atr": ("ATR", 1, 20, "atr", "none", atr),
    "quiet": ("Volatility rank, 0 quiet to 100 wild", 1, 120, "quiet", "none",
              lambda b, n: (pd.Series(atr(b, 14)).rolling(n).rank(pct=True) * 100).to_numpy()),
    "bbw": ("Bollinger width rank, 0 tight to 100 wide", 1, 126, "bbw", "none",
            lambda b, n: ((_roll(b.c, 20).std(ddof=0) / _roll(b.c, 20).mean()).rolling(n).rank(pct=True) * 100).to_numpy()),
    "hour": ("Hour of the day (server)", 0, 0, "hour", "none", lambda b, n: (b.t % DAY // 3600).astype(float)),
    "weekday": ("Weekday, 1 Monday to 7 Sunday", 0, 0, "weekday", "none",
                lambda b, n: ((b.t // DAY + 3) % 7 + 1).astype(float)),
}
OPS = {">": "is above", "<": "is below", "x>": "crosses above", "x<": "crosses below"}
FLIP = {">": "<", "<": ">", "x>": "x<", "x<": "x>"}


# ---------------------------------------------------------------- rules
def _num(v, name, lo, hi, whole=False):
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise RuleError(f"{name} needs a number.")
    if not math.isfinite(v) or v < lo or v > hi:
        raise RuleError(f"{name} must be between {lo:g} and {hi:g}.")
    if whole and v != int(v):
        raise RuleError(f"{name} must be a whole number.")
    return int(v) if whole else v


def _side(x, what):
    if not isinstance(x, dict):
        raise RuleError(f"{what} is incomplete.")
    if x.get("ind") == "value":
        return {"ind": "value", "v": _num(x.get("v"), what, -1e9, 1e9)}
    if x.get("ind") not in IND:
        raise RuleError(f"{what}: pick something to compare.")
    i = IND[x["ind"]]
    return {"ind": x["ind"], "n": _num(x.get("n", i[2]), f"{what}, length", 1, 5000, True) if i[1] else 0,
            "ago": _num(x.get("ago") or 0, f"{what}, candles ago", 0, 500, True)}


def _rules(rs, what):
    if not isinstance(rs or [], list) or len(rs or []) > 12:
        raise RuleError(f"{what}: use at most 12 conditions.")
    out = []
    for k, r in enumerate(rs or [], 1):
        if not isinstance(r, dict) or r.get("op") not in OPS:
            raise RuleError(f"{what} {k} is incomplete.")
        a = _side(r.get("a"), f"{what} {k}, left side")
        if a["ind"] == "value":
            raise RuleError(f"{what} {k}: put the number on the right side.")
        out.append({"a": a, "op": r["op"], "b": _side(r.get("b"), f"{what} {k}, right side")})
    return out


def check(s):
    """Tidy a strategy and refuse anything that can't be tested, in plain English."""
    if not isinstance(s, dict):
        raise RuleError("This isn't a strategy.")
    e, x, a = s.get("entry") or {}, s.get("exits") or {}, s.get("adds") or {}
    if e.get("type") not in ("break", "rules"):
        raise RuleError("Choose how the strategy enters.")
    if s.get("side", "both") not in ("both", "buy", "sell"):
        raise RuleError("Choose buys, sells or both.")
    out = {
        "name": (str(s.get("name") or "").strip() or "Untitled strategy")[:80],
        "note": str(s.get("note") or "")[:4000],
        "side": s.get("side", "both"),
        "atr_n": _num(s.get("atr_n", 20), "ATR length", 2, 500, True),
        "entry": {"type": e["type"], "bars": _num(e.get("bars", 55), "Breakout length", 2, 5000, True)},
        "rules": _rules(s.get("rules"), "Entry condition"),
        "exits": {
            "stop_atr": _num(x.get("stop_atr", 2), "Stop", .05, 100),
            "target_r": _num(x.get("target_r") or 0, "Target", 0, 1000),
            "trail_atr": _num(x.get("trail_atr") or 0, "Trailing stop", 0, 100),
            "breakeven_r": _num(x.get("breakeven_r") or 0, "Break-even", 0, 100),
            "max_bars": _num(x.get("max_bars") or 0, "Time limit", 0, 100000, True),
            "flip": bool(x.get("flip")),
            "rules": _rules(x.get("rules"), "Exit condition"),
        },
        "adds": {"units": _num(a.get("units") or 1, "Units", 1, 10, True),
                 "every_atr": _num(a.get("every_atr") or .5, "Distance between units", .05, 50)},
        "hours": None,
    }
    if s.get("hours"):
        try:
            h0, h1 = s["hours"]
        except (TypeError, ValueError):
            raise RuleError("Trading hours need a start and an end.")
        h0, h1 = _num(h0, "First hour", 0, 23, True), _num(h1, "Last hour", 0, 24, True)
        if h0 == h1:
            raise RuleError("Trading hours need a different start and end.")
        out["hours"] = [h0, h1]
    if out["entry"]["type"] == "rules" and not out["rules"]:
        raise RuleError("Add at least one entry condition.")
    e2 = out["exits"]
    if not (e2["target_r"] or e2["trail_atr"] or e2["max_bars"] or e2["rules"] or e2["flip"]):
        raise RuleError("Add a way to leave a winning trade: a target, a trailing stop, a time limit, "
                        "an exit condition or the opposite signal.")
    return out


def mirror(r):
    """The sell version of a buy condition."""
    a, b, op = dict(r["a"]), dict(r["b"]), r["op"]
    grp = IND[a["ind"]][4]
    if grp == "none":
        return r
    a["ind"] = IND[a["ind"]][3]
    if b["ind"] == "value":
        if grp == "rsi":
            b["v"] = 100 - b["v"]
        elif grp == "zero":
            b["v"] = -b["v"]
    else:
        b["ind"] = IND[b["ind"]][3]
    return {"a": a, "op": FLIP[op], "b": b}


class Signals:
    """Works out conditions on completed candles, remembering indicators already calculated."""

    def __init__(self, b):
        self.b, self.memo = b, {}

    def ind(self, x):
        if x["ind"] == "value":
            return np.full(len(self.b), x["v"])
        k = (x["ind"], x["n"])
        if k not in self.memo:
            self.memo[k] = np.asarray(IND[x["ind"]][5](self.b, x["n"]), dtype=float)
        v, ago = self.memo[k], x.get("ago", 0)
        return np.r_[np.full(min(ago, len(v)), np.nan), v[:-ago]] if ago else v

    def rule(self, r):
        a, b, op = self.ind(r["a"]), self.ind(r["b"]), r["op"]
        with np.errstate(invalid="ignore"):
            if op == ">":
                return a > b
            if op == "<":
                return a < b
            pa, pb = np.r_[np.nan, a[:-1]], np.r_[np.nan, b[:-1]]
            return (a > b) & (pa <= pb) if op == "x>" else (a < b) & (pa >= pb)

    def all(self, rules, d):
        """True where every condition held on the candle BEFORE each one."""
        ok = np.ones(len(self.b), bool)
        for r in rules:
            ok &= self.rule(r if d == 1 else mirror(r))
        return np.r_[False, ok[:-1]] if len(ok) else ok


# ---------------------------------------------------------------- costs
def nights_before(day, triple):
    """Overnight fees charged from the epoch up to the start of `day` (Mon-Fri, one triple)."""
    day = np.asarray(day, dtype=np.int64)
    w = np.array([1, 1, 1, 1, 1, 0, 0])
    w[triple] = 3
    c = np.r_[0, np.cumsum(w)]
    k = day + 3                                    # epoch day 0 was a Thursday
    return k // 7 * c[7] + c[k % 7]


def swap_rate(info, d, price):
    """Overnight fee per unit of price per night. Negative means you pay."""
    mode = info.get("swap_mode")
    v = info.get("swap_long" if d == 1 else "swap_short")
    if mode == 1 and v is not None:
        return v * info["point"]
    if mode in (2, 3, 4) and v is not None:
        return v / info["contract"]
    if mode in (5, 6) and v is not None:
        return price * v / 100 / 360
    m = info.get("markup", .03)                    # nothing from the broker: a cautious guess
    return -price * ((.03 + m) if d == 1 else max(m - .03, 0)) / 365


# ---------------------------------------------------------------- the simulation
def simulate(ex, spec, tf, info, t0, t1, cost_mult=1.0, coin=None, progress=None, chance=None):
    """Follow one strategy through one market from t0 up to t1 (seconds, server time).

    ex       the finest candles there are (normally 1 minute), including some before t0
    chance   (probability, seed): enter at random instead, for the luck check
    """
    sec = TF[tf]
    hi = int(np.searchsorted(ex.t, t1))
    ex = ex.cut(0, hi)
    sig, first, last = resample(ex, sec)
    n = len(sig)
    if n < 3:
        return []
    fine = np.median(np.diff(ex.t[-5000:])) if len(ex) > 1 else sec
    coarse = fine >= 300                           # no minute detail: assume the worst order
    S = Signals(sig)
    N = np.r_[np.nan, atr(sig, spec["atr_n"])[:-1]]
    x, adds, side = spec["exits"], spec["adds"], spec["side"]
    open_ok = np.ones(n, bool)
    if spec["hours"]:
        h, (a, b) = sig.t % DAY // 3600, spec["hours"]
        open_ok = (h >= a) & (h < b) if a < b else (h >= a) | (h < b)
    inf = float("inf")
    eh, el, go = np.full(n, inf), np.full(n, -inf), np.zeros(n)
    if chance:
        rng = np.random.default_rng(chance[1])
        pick = (rng.random(n) < chance[0]) & open_ok
        way = np.where(rng.random(n) < .5, 1, -1) if side == "both" else (1 if side == "buy" else -1)
        go = np.where(pick, way, 0)
    else:
        lo_ok = S.all(spec["rules"], 1) & open_ok if side != "sell" else np.zeros(n, bool)
        sh_ok = S.all(spec["rules"], -1) & open_ok if side != "buy" else np.zeros(n, bool)
        if spec["entry"]["type"] == "break":
            k = {"n": spec["entry"]["bars"]}
            up, dn = S.ind({"ind": "highest", **k}), S.ind({"ind": "lowest", **k})
            eh, el = np.where(lo_ok & (up == up), up, inf), np.where(sh_ok & (dn == dn), dn, -inf)
        else:
            go = np.where(lo_ok & ~sh_ok, 1, np.where(sh_ok & ~lo_ok, -1, 0))
    out_l = S.all(x["rules"], 1) if x["rules"] else np.zeros(n, bool)
    out_s = S.all(x["rules"], -1) if x["rules"] else np.zeros(n, bool)
    if x["flip"]:
        out_l, out_s = out_l | (go == -1), out_s | (go == 1)
    if coin is None:
        coin = np.random.default_rng(0).random(len(ex)) < .5

    def pack(v, kind="d"):
        return array(kind, np.ascontiguousarray(v, dtype={"d": np.float64, "b": np.int8, "q": np.int64}[kind]).tobytes())

    H, L, C, O = pack(sig.h), pack(sig.l), pack(sig.c), pack(sig.o)
    Nv, eh, el, go = pack(N), pack(eh), pack(el), pack(go, "b")
    out_l, out_s = pack(out_l, "b"), pack(out_s, "b")
    fst, lst = pack(first, "q"), pack(last, "q")
    stop_a, trail_a, be_r, tgt_r, max_b = x["stop_atr"], x["trail_atr"], x["breakeven_r"], x["target_r"], x["max_bars"]
    max_u, step_a = adds["units"], adds["every_atr"]
    comm, floor = info.get("commission", 0.0), info.get("min_spread", 0.0)

    trades = []
    d, units, N0, stop, trail, be, nxt, tgt, best, j_in = 0, [], 0., 0., None, None, 0., 0., 0., 0
    exit_now, closed, filled = "", False, False

    def level():
        v, why = stop, "stop"
        if trail is not None and d * trail > d * v:
            v, why = trail, "trailing stop"
        if be is not None and d * be > d * v:
            v, why = be, "break-even stop"
        return v, why

    def close(k, px, why):
        nonlocal d, units, exit_now
        cost = sum(max(ex.s[u[1]], floor) + comm for u in units) * cost_mult
        trades.append((int(ex.t[units[0][1]]), int(ex.t[k]), d, len(units), units[0][0], float(px), N0,
                       sum(d * (px - u[0]) for u in units), float(cost), [(u[0], int(ex.t[u[1]])) for u in units],
                       why, d * (best - units[0][0]), j - j_in))
        d, units, exit_now = 0, [], ""

    def enter(way, k, px):
        nonlocal d, units, N0, stop, trail, be, nxt, tgt, best, j_in, filled
        d, units, N0 = way, [(px, k)], Nv[j]
        stop = px - way * stop_a * N0
        trail = be = None
        nxt = px + way * step_a * N0 if max_u > 1 else way * inf
        tgt = px + way * tgt_r * stop_a * N0 if tgt_r else way * inf
        best, j_in, filled = px, j, True

    def move(a, b, gap, k):
        """Price goes from a to b. Handle the orders it reaches, in the order it reaches them."""
        nonlocal units, stop, nxt, best, closed, filled
        if a == b:
            return
        sg = 1 if b > a else -1
        if d == -sg:
            lv, why = level()
            if sg * a < sg * lv <= sg * b:
                close(k, b if gap else lv, why)
                closed = True
                return
        if d == 0 and not closed:
            lv = eh[j] if sg == 1 else el[j]
            if sg * a <= sg * lv < sg * b:
                a = b if gap else lv
                enter(sg, k, a)
        if d == sg:
            while True:
                if len(units) < max_u and sg * a < sg * nxt <= sg * b and sg * nxt <= sg * tgt:
                    px = b if gap else nxt
                    units.append((px, k))
                    stop, nxt, a, filled = px - sg * stop_a * N0, px + sg * step_a * N0, px, True
                    if len(units) >= max_u:
                        nxt = sg * inf
                    continue
                if sg * a < sg * tgt <= sg * b:
                    best = tgt
                    close(k, tgt, "target")        # a limit order: no better than its level
                    closed = True
                    return
                break
        if d and d * b > d * best:
            best = b

    j = max(int(np.searchsorted(sig.t, t0)), 1)
    prev = float(ex.c[fst[j] - 1]) if j < n else 0.
    j0 = j
    while j < n:
        if progress and (j - j0) % 20000 == 0:
            progress((j - j0) / max(n - j0, 1))
        nn = Nv[j]
        if not nn > 0:
            prev = C[j]
            j += 1
            continue
        up, dn = inf, -inf
        if d == 1:
            dn, up = level()[0], min(nxt, tgt)
        elif d == -1:
            up, dn = level()[0], max(nxt, tgt)
        else:
            up, dn = eh[j], el[j]
        late = d and max_b and j - j_in >= max_b
        leave = d and ((out_l[j] if d == 1 else out_s[j]) or late)
        closed = filled = False
        if exit_now or leave or (go[j] and (not d)) or H[j] >= up or L[j] <= dn:
            a, b = fst[j], lst[j]
            mo, mh, ml, mc, cn = (v[a:b].tolist() for v in (ex.o, ex.h, ex.l, ex.c, coin))
            for q in range(b - a):
                k = a + q
                o_, h_, l_, c_ = mo[q], mh[q], ml[q], mc[q]
                if exit_now and d:
                    close(k, o_, exit_now)
                    closed = True
                if q == 0:
                    if leave and d:
                        close(k, o_, "time limit" if late else "exit signal")
                        if go[j] == 0:
                            closed = True
                    if go[j] and not d and not closed:
                        enter(go[j], k, o_)
                        prev = o_
                move(prev, o_, True, k)
                low = cn[q]
                if coarse and d:
                    low = d == 1
                if low:
                    move(o_, l_, False, k); move(l_, h_, False, k); move(h_, c_, False, k)
                else:
                    move(o_, h_, False, k); move(h_, l_, False, k); move(l_, c_, False, k)
                if filled and d:                   # filled and stopped inside one minute: count the loss
                    lv, why = level()
                    if (d == 1 and l_ <= lv) or (d == -1 and h_ >= lv):
                        close(k, lv, why + ", same candle")
                        closed = True
                filled = False
                prev = c_
        else:
            prev = C[j]
            if d:
                best = max(best, H[j]) if d == 1 else min(best, L[j])
        if d:                                      # stops only move at the end of a candle
            if trail_a:
                trail = best - d * trail_a * N0
            if be_r and d * (best - units[0][0]) >= be_r * stop_a * N0:
                be = units[0][0]
            lv, why = level()
            if d * prev <= d * lv:
                exit_now = why
        j += 1
    if d:
        j = n - 1
        close(len(ex) - 1, prev, "still open at the end")
    return finish(trades, info, stop_a, cost_mult)


def finish(raw, info, stop_a, cost_mult):
    """Add overnight fees and turn every trade into R (what one unit loses at its first stop)."""
    if not raw:
        return []
    triple = (info.get("triple_day", 3) - 1) % 7
    out = []
    for t in raw:
        t_in, t_out, d, u, px, xp, n0, gross, cost, fills, why, best, bars = t
        swap = 0.0
        end = nights_before(t_out // DAY, triple)
        for f, ft in fills:
            swap += swap_rate(info, d, f) * float(end - nights_before(ft // DAY, triple))
        if swap < 0:
            swap *= cost_mult
        risk = stop_a * n0
        out.append({"in": t_in, "out": t_out, "d": d, "units": u, "entry": px, "exit": xp, "atr": n0,
                    "r": (gross - cost + swap) / risk, "gross": gross / risk, "cost": cost / risk, "swap": swap / risk,
                    "best": best / risk, "why": why, "bars": bars, "fills": [f for f, _ in fills]})
    return out


# ---------------------------------------------------------------- the scorecard
def score(trades, t0, t1, risk=.01):
    """Numbers for a list of trades, sorted by the time they closed."""
    n = len(trades)
    out = {"n": n, "years": max((t1 - t0) / (365.25 * DAY), 1e-9)}
    if not n:
        return out
    r = np.array([t["r"] for t in trades])
    w, l = r[r > 0], r[r <= 0]
    cum = np.cumsum(r)
    peak = np.maximum.accumulate(np.r_[0, cum])[1:]
    mon = pd.Series(r).groupby([_month(t["out"]) for t in trades]).sum()
    mon = mon.reindex(range(_month(t0), _month(t1 - 1) + 1), fill_value=0.0)
    sd = r.std(ddof=1) if n > 1 else 0
    eq, top, worst = 1.0, 1.0, 0.0
    for v in r:
        eq *= max(1 + risk * v, 0)
        top = max(top, eq)
        worst = max(worst, 1 - eq / top)
    cost = -sum(t["swap"] - t["cost"] for t in trades)
    gross = float(sum(t["gross"] for t in trades))
    out.update(total=float(r.sum()), avg=float(r.mean()), win=len(w) / n, avg_win=float(w.mean()) if len(w) else 0,
               avg_loss=float(l.mean()) if len(l) else 0,
               payoff=float(w.mean() / -l.mean()) if len(w) and len(l) and l.mean() < 0 else None,
               pf=float(w.sum() / -l.sum()) if len(l) and l.sum() < 0 else None,
               t=float(r.mean() / (sd / math.sqrt(n))) if sd > 0 else 0.0,
               sharpe=float(mon.mean() / mon.std(ddof=1) * math.sqrt(12)) if len(mon) > 2 and mon.std(ddof=1) > 0 else None,
               dd=float((peak - cum).max()), growth=eq - 1, eq_dd=worst, risk=risk, gross=gross, cost=float(cost),
               per_year=n / out["years"], hold=float(np.median([t["out"] - t["in"] for t in trades])),
               top=float(r.sum() - np.sort(r)[-max(1, round(n * .02)):].sum()), top_n=max(1, round(n * .02)))
    return out


def _month(t):
    d = np.datetime64(int(t), "s").astype("datetime64[M]")
    return int(d.astype(int))


def split_by(trades, key):
    out = {}
    for t in trades:
        k = str(np.datetime64(t["out"], "s"))[:4] if key == "year" else ("Buys" if t["d"] == 1 else "Sells") if key == "side" else t[key]
        g = out.setdefault(k, [0, 0, 0.0])
        g[0] += 1
        g[1] += t["r"] > 0
        g[2] += t["r"]
    return [{"k": k, "n": v[0], "win": v[1] / v[0], "total": v[2], "avg": v[2] / v[0]} for k, v in sorted(out.items())]
