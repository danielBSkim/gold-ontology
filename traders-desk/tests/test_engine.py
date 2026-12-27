"""Checks on the backtest engine. Run with: py tests/test_engine.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine as E  # noqa: E402

FREE = dict(commission=0, min_spread=0, swap_mode=1, swap_long=0, swap_short=0, point=1)
T0 = 1704067200                                    # Monday 1 January 2024


def v(x):
    return {"ind": "value", "v": x}


def walk(n=120000, seed=1, sp=.1):
    r = np.random.default_rng(seed)
    c = 2000 + np.cumsum(r.normal(0, .5, n))
    o = np.r_[2000, c[:-1]]
    return E.Bars(T0 + np.arange(n) * 60, o, np.maximum(o, c) + r.random(n) * .3, np.minimum(o, c) - r.random(n) * .3, c, np.full(n, sp))


def path(points, before=30):
    """Hourly candles made of minutes: quiet at 100 with a 1-point range, then the given minute closes."""
    c = np.r_[np.tile(np.r_[np.full(20, 100.5), np.full(20, 99.5), np.full(20, 100.)], before), points]
    c = np.r_[c, np.full((60 - len(c) % 60) % 60 + 60, c[-1])]
    o = np.r_[100., c[:-1]]
    return E.Bars(T0 + np.arange(len(c)) * 60, o, np.maximum(o, c), np.minimum(o, c), c, np.zeros(len(c)))


def run(b, spec, tf="H1", info=FREE, a=None, z=None, **k):
    return E.simulate(b, E.check(spec), tf, info, a or int(b.t[0]), z or int(b.t[-1]) + 60, **k)


def brk(**x):
    return dict(entry=dict(type="break", bars=20), exits={"stop_atr": 1, "target_r": 2, **x})


def test_target_and_stop():
    up = path(np.linspace(100, 110, 60))
    t, = run(up, brk())
    n = t["atr"]
    assert t["d"] == 1 and t["entry"] == 100.5 and t["why"] == "target"
    assert abs(t["r"] - 2) < 1e-9 and abs(t["exit"] - (100.5 + 2 * n)) < 1e-9
    t = run(path(np.r_[np.linspace(100, 100.8, 10), np.linspace(100.8, 97, 50)]), brk())[0]
    assert t["d"] == 1 and t["why"] == "stop" and abs(t["r"] + 1) < 1e-9


def test_gap_through_stop_fills_at_the_open():
    b = path(np.r_[np.linspace(100, 100.8, 10), np.full(50, 100.8), np.full(60, 90.)])
    i = np.flatnonzero(b.c == 90.)[0]
    b.o[i] = b.h[i] = 90.
    t = run(b, brk())[0]
    assert t["exit"] == 90. and t["r"] < -5


def test_costs_and_overnight_fees():
    b = path(np.r_[np.linspace(100, 100.8, 10), np.full(60 * 24 * 7, 100.8)])
    free = run(b, brk(max_bars=24 * 6))[0]
    paid = run(b, brk(max_bars=24 * 6), info=dict(FREE, commission=.1, min_spread=.2, swap_long=-.01, triple_day=3))[0]
    assert abs((free["r"] - paid["r"]) * free["atr"] - (.3 + .01 * 7 * 1)) < .021   # 6 days held = 6 or 7 nights' fees
    assert abs(paid["cost"] * paid["atr"] - .3) < 1e-9
    # Monday to Monday is seven nights' fees: five nights, one of them triple
    d = T0 // E.DAY
    assert E.nights_before(d + 7, 2) - E.nights_before(d, 2) == 7
    assert [int(E.nights_before(d + k + 1, 2) - E.nights_before(d + k, 2)) for k in range(7)] == [1, 1, 3, 1, 1, 0, 0]


SPECS = [
    dict(entry=dict(type="break", bars=24), exits=dict(stop_atr=2, trail_atr=3), adds=dict(units=4, every_atr=.5)),
    dict(entry=dict(type="rules"), rules=[dict(a=dict(ind="ema", n=10), op="x>", b=dict(ind="ema", n=40))],
         exits=dict(stop_atr=2, flip=True, breakeven_r=1)),
    dict(entry=dict(type="rules"), rules=[dict(a=dict(ind="rsi", n=5), op="<", b=v(25)), dict(a=dict(ind="close"), op=">", b=dict(ind="dsma", n=5))],
         exits=dict(stop_atr=1.5, target_r=2, max_bars=20)),
    dict(entry=dict(type="break", bars=10), rules=[dict(a=dict(ind="quiet", n=50, ago=1), op="<", b=v(50))],
         exits=dict(stop_atr=2, rules=[dict(a=dict(ind="z", n=20), op="<", b=v(0))]), hours=[8, 18]),
]


def test_no_peeking():
    """Cutting off the future, or changing it, must not change trades that already finished."""
    b = walk()
    cut = int(b.t[80000])
    c = E.Bars(b.t, *(np.where(b.t >= cut, x * 1.3, x) for x in (b.o, b.h, b.l, b.c)), b.s)
    for tf in ("M5", "H1"):
        for s in SPECS:
            full, short, bent = run(b, s, tf), run(b, s, tf, z=cut), run(c, s, tf)
            done = [t for t in full if t["out"] < cut - E.TF[tf]]
            assert len(done) > 5, (tf, s)
            assert done == short[:len(done)] == bent[:len(done)]


def test_mirror():
    """Turning the market upside down must turn buys into sells and change nothing else."""
    b = walk(60000, 4)
    m = E.Bars(b.t, 4000 - b.o, 4000 - b.l, 4000 - b.h, 4000 - b.c, b.s)
    flat = np.zeros(len(b), bool)
    for s in SPECS:
        x, y = run(b, s, coin=flat), run(m, s, coin=~flat)
        assert len(x) == len(y) > 5
        assert all(p["d"] == -q["d"] and p["in"] == q["in"] and p["out"] == q["out"] and abs(p["r"] - q["r"]) < 1e-6 for p, q in zip(x, y))


def test_random_entries_lose_the_costs():
    b = walk(400000, 9, .4)
    t = run(b, dict(entry=dict(type="break", bars=20), exits=dict(stop_atr=2, target_r=1.5)), chance=(.2, 3))
    s = E.score(t, int(b.t[0]), int(b.t[-1]))
    assert s["n"] > 300 and abs(s["gross"] / s["n"]) < .15 and s["avg"] < s["gross"] / s["n"]


def test_desk_cannot_trade():
    import types
    import live
    r = live.Reader(types.SimpleNamespace(order_send=1, order_check=1, Close=1, initialize=lambda: 7))
    assert r.initialize() == 7
    for k in ("order_send", "order_check", "Close", "login"):
        try:
            getattr(r, k)
        except PermissionError:
            continue
        raise AssertionError(k)
    assert not any("order_send" in f.read_text(encoding="utf-8") for f in Path(live.__file__).parent.glob("*.py"))


def test_counting_bots():
    import live
    a = 'C:\\Python\\Launcher\\py.exe C:\\x\\strategies\\live_turtle.py btc gold brent'
    b = '"C:\\Python\\python.exe" C:\\x\\strategies\\live_turtle.py btc gold brent'
    v = live.find_bots(f"10|1|{a}\n11|10|{b}\n12|1|pythonw.exe desk.py")
    assert v["t55"] == dict(copies=1, dry=False, markets=["btc", "gold", "brent"]) and v["t24"]["copies"] == 0
    assert live.find_bots(f"10|1|{a}\n20|1|{b}")["t55"]["copies"] == 2
    assert live.find_bots("10|1|")["t55"] is None


def test_bad_rules_are_refused():
    for s in ({}, dict(entry=dict(type="rules"), exits=dict(target_r=2)), dict(entry=dict(type="break", bars="x"), exits=dict(target_r=2)),
              dict(entry=dict(type="break"), exits=dict(stop_atr=2)), dict(entry=dict(type="break"), exits=dict(stop_atr=float("nan"), target_r=1))):
        try:
            E.check(s)
        except E.RuleError:
            continue
        raise AssertionError(s)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok  ", k[5:].replace("_", " "))
