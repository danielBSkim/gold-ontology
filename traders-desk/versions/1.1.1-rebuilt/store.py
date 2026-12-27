"""Files the desk keeps: prices, strategies, results, notes and settings. All stay on this computer."""
import json
import os
import re
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd

import engine as E

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("DESK_DATA") or HERE / "data")
REPO = Path(os.environ.get("DESK_REPO") or HERE.parent / "gold-ontology")
LOCK = threading.RLock()

# commission and smallest spread are per unit of price (an ounce, a barrel, a coin), round trip.
# markup is only used for overnight fees when the broker's own rates have not been read yet.
MARKETS = {
    "gold": dict(name="Gold", names=["XAUUSD", "XAUUSD.a", "GOLD"], pkl="mt5_xauusd_1m.pkl", digits=2,
                 commission=.07, min_spread=.05, markup=.025),
    "btc": dict(name="Bitcoin", names=["BTCUSD", "BTCUSD.a", "BTCUSDT"], pkl="mt5_btc_1m.pkl", digits=0,
                commission=0, min_spread=1, markup=.15),
    "brent": dict(name="Brent", names=["XBRUSD", "XBRUSD.a", "UKOIL"], pkl="mt5_brent_1m.pkl", digits=2,
                  commission=0, min_spread=.02, markup=.03),
    "silver": dict(name="Silver", names=["XAGUSD", "XAGUSD.a"], pkl="mt5_silver_1m.pkl", digits=3,
                   commission=.0014, min_spread=.01, markup=.03),
    "us100": dict(name="Nasdaq", names=["USTEC", "US100", "NAS100"], pkl="mt5_us100_1m.pkl", digits=1,
                  commission=0, min_spread=.5, markup=.025),
    "us500": dict(name="US500", names=["US500", "SPX500"], pkl="mt5_us500_1m.pkl", digits=1,
                  commission=0, min_spread=.3, markup=.025),
}


def path(*p):
    f = DATA.joinpath(*p)
    f.parent.mkdir(parents=True, exist_ok=True)
    return f


def read(name, default):
    with LOCK:
        f = path(name)
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return default
        except ValueError:                         # keep a damaged file instead of overwriting it
            f.replace(f.with_suffix(f".damaged-{int(time.time())}"))
            return default


def write(name, v):
    with LOCK:
        f = path(name)
        tmp = f.with_suffix(f.suffix + ".tmp")
        tmp.write_text(json.dumps(v, separators=(",", ":")), encoding="utf-8")
        for i in range(5):
            try:
                return tmp.replace(f)
            except PermissionError:                # Windows: another program is reading it
                time.sleep(.1 * (i + 1))
        tmp.replace(f)


def markets():
    out = {k: dict(v) for k, v in MARKETS.items()}
    for k, v in read("my_markets.json", {}).items():
        out[k] = v
    info = read("market_info.json", {})
    for k, v in out.items():
        v.update({a: b for a, b in info.get(k, {}).items() if b is not None})
    return out


def add_market(symbol, name):
    symbol, name = symbol.strip(), (name or symbol).strip()[:24]
    if not re.fullmatch(r"[\w.#&+-]{2,32}", symbol):
        raise E.RuleError("That doesn't look like an MT5 symbol name.")
    key = "x_" + re.sub(r"\W", "", symbol).lower()
    mine = read("my_markets.json", {})
    mine[key] = dict(name=name, names=[symbol], pkl="", digits=5, commission=0, min_spread=0, markup=.03)
    write("my_markets.json", mine)
    return key


# ---------------------------------------------------------------- prices
_cache = {}


def _file(m, tf):
    return path("prices", f"{m}_{tf}.npz")


def save_bars(m, tf, b):
    f = _file(m, tf)
    tmp = f.with_suffix(".tmp.npz")
    np.savez(tmp, t=b.t, o=b.o, h=b.h, l=b.l, c=b.c, s=b.s)
    with LOCK:
        _cache.pop((m, tf), None)
        tmp.replace(f)
        cov = read("coverage.json", {})
        cov.setdefault(m, {})[tf] = [int(b.t[0]), int(b.t[-1]), len(b)]
        write("coverage.json", cov)


def bars(m, tf):
    """Stored candles, or None. The last few markets used stay in memory."""
    with LOCK:
        if (m, tf) in _cache:
            _cache[(m, tf)] = b = _cache.pop((m, tf))
            return b
        f = _file(m, tf)
        if not f.exists():
            return None
        with np.load(f) as z:
            b = E.Bars(*(z[k] for k in "tohlcs"))
        _cache[(m, tf)] = b
        while sum(len(x) for x in _cache.values()) > 9_000_000 and len(_cache) > 1:
            _cache.pop(next(iter(_cache)))
        return b


def clean(b, sec):
    """MT5 pads its oldest history with a few candles a day. Drop everything up to the last month
    where most gaps are not the candle length."""
    ok = (b.o > 0) & (b.h > 0) & (b.l > 0) & (b.c > 0)
    ok &= np.r_[True, np.diff(b.t) > 0]
    if not ok.all():
        b = E.Bars(*(x[ok] for x in (b.t, b.o, b.h, b.l, b.c, b.s)))
    if sec <= 3600 and len(b) > 1000:
        good = np.r_[False, np.diff(b.t) == sec]
        mon = b.t.astype("datetime64[s]").astype("datetime64[M]").astype(int)
        u, i, n = np.unique(mon, return_index=True, return_counts=True)
        share = np.add.reduceat(good.astype(float), i) / n
        bad = np.flatnonzero(share < .2)
        if len(bad) and bad[-1] + 1 < len(u):
            b = b.cut(i[bad[-1] + 1], len(b))
    return b


def from_pickle(m):
    """Minute candles the project already downloaded, if they are on this computer."""
    name = markets()[m].get("pkl")
    f = REPO / "data" / name if name else None
    if not f or not f.exists():
        return None
    d = pd.read_pickle(f)
    t = d.index.values.astype("datetime64[s]").astype(np.int64)
    k = np.argsort(t, kind="stable")
    b = E.Bars(t, d["open"], d["high"], d["low"], d["close"], d["spread_usd"])
    return clean(E.Bars(*(x[k] for x in (b.t, b.o, b.h, b.l, b.c, b.s))), 60)


def merge(a, b):
    """Newer candles win where the two overlap."""
    if a is None or not len(a):
        return b
    if b is None or not len(b):
        return a
    i = int(np.searchsorted(a.t, b.t[0]))
    return E.Bars(*(np.r_[x[:i], y] for x, y in zip((a.t, a.o, a.h, a.l, a.c, a.s), (b.t, b.o, b.h, b.l, b.c, b.s))))


def for_test(m, tf, t0):
    """The best candles for a test: minute data if it reaches back far enough, else the longest."""
    cov = read("coverage.json", {}).get(m, {})
    if not cov:
        raise E.RuleError(f"There are no prices for {markets()[m]['name']} yet. Press Update prices in Settings.")
    pick = [x for x in ("M1", "H1", "D1") if x in cov and E.TF[x] <= E.TF[tf]]
    if not pick:
        raise E.RuleError(f"{markets()[m]['name']} has no candles short enough for this timeframe.")
    enough = [x for x in pick if cov[x][0] <= t0 + 7 * E.DAY]
    use = enough[0] if enough else min(pick, key=lambda x: cov[x][0])
    return bars(m, use), use


def history(m, tf, end=None, n=1500):
    """Candles for a chart, ending at `end`."""
    for src in ("M1", "H1", "D1"):
        if E.TF[src] > E.TF[tf]:
            break
        b = bars(m, src)
        if b is None:
            continue
        hi = len(b) if end is None else int(np.searchsorted(b.t, end))
        lo = max(0, hi - n * (E.TF[tf] // E.TF[src]) - 10)
        if hi - lo > 5:
            lo = int(np.searchsorted(b.t, b.t[lo] // E.TF[tf] * E.TF[tf]))
            return E.resample(b.cut(lo, hi), E.TF[tf])[0]
    return None
