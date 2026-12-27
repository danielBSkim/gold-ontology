"""Made-up prices for practice mode. They are random, so no strategy should pass on them."""
import time

import numpy as np

import engine as E
import store

START = dict(gold=(1900, .00022), btc=(30000, .0006), brent=(75, .00035), silver=(24, .0004))


def make():
    if store.read("coverage.json", {}):
        return
    end = int(time.time()) // 60 * 60
    for i, (m, (p, v)) in enumerate(START.items()):
        rng = np.random.default_rng(100 + i)
        t = np.arange(1672617600, end, 60, dtype=np.int64)
        if m != "btc":
            t = t[((t // E.DAY + 3) % 7 < 5) & (t % E.DAY >= 3600)]
        hod = 1 + .8 * np.exp(-(((t % E.DAY) / 3600 - 16) / 3) ** 2)
        x = rng.normal(0, 1, (len(t), 3)) * (v * hod)[:, None]
        c = p * np.exp(np.cumsum(x[:, 0] - (v * hod) ** 2 / 2))
        o = np.r_[p, c[:-1]]
        h, l = np.maximum(o, c) * (1 + np.abs(x[:, 1]) / 2), np.minimum(o, c) * (1 - np.abs(x[:, 2]) / 2)
        b = E.Bars(t, o, h, l, c, np.full(len(t), store.MARKETS[m]["min_spread"] * 2))
        store.save_bars(m, "M1", b)
