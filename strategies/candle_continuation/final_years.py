"""Runs every version on 2025 and 2026 with nothing changed. Usage: py final_years.py <1-minute gold pickle>"""
import sys, os
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [here, os.path.join(here, "..", "session-breakout")]
import candle_continuation as cc, timeframe_test as tt, trailing_stop as ts
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40)
d = pd.read_pickle(sys.argv[1]); d = d[(d[["open", "high", "low", "close"]] > 0).all(axis=1)].drop_duplicates("utc", keep="last").sort_values("utc")
d = d[d.utc >= "2025-01-01"].reset_index(drop=True); print("last candle", d.utc.max(), "| median spread", d.spread_usd.median(), "| mean candle", round((d.high - d.low).mean(), 2))
Y = {"2025": d[d.utc < "2026-01-01"], "2026": d[d.utc >= "2026-01-01"], "2025-26": d}
jobs = [(n, q, tf) for n, q in list(Y.items()) + [("coin flip", tt.coin(d))] for tf in (5, 15)]
with ThreadPoolExecutor(4) as ex: r = pd.DataFrame([x for y in ex.map(lambda j: tt.one(*j), jobs) for x in y]).drop(columns="by_year")
r.to_csv("final_timeframe_results.csv", index=False); print(r.round(3).to_string(index=False))
rows = []
for n, q in list(Y.items()) + [("coin flip", tt.coin(d))]:
    for k, dd, cost, days, a in ts.cases(q):
        for e, (tr, tg) in ts.EXITS.items():
            S = [cc.stats(ts.simulate(*a, o, tr, tg), dd, cost, days) for o in range(4)]; nets = [s["net"] for s in S]
            rows.append(dict(period=n, version=k, exit=e, **{x: S[0][x] for x in ("per_day", "hit", "gross", "cost", "net", "sharpe", "t", "day_pct")}, net_low=min(nets), net_high=max(nets)))
r = pd.DataFrame(rows); r.to_csv("final_1min_results.csv", index=False); print(r.round(3).to_string(index=False))
