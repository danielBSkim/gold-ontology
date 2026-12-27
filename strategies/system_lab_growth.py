"""Test 7: how each of the six systems grew over time, after costs.

Every system is scaled to the same bumpiness (10% a year, measured from 2020), so the
lines can be compared. Gains are added up, not compounded, and start from zero in
January 2020; the years before run backwards from there. Rules unchanged.

    py strategies/system_lab_growth.py      writes growth.csv (strategy results only, no prices)
"""
import numpy as np
import pandas as pd

import system_lab as sl

out = sl.run_all(*sl.load())
cols = {}
for name, (pnl, _) in out.items():
    late = pnl[pnl.index >= sl.SPLIT]
    growth = (pnl * 10 / (late.std() * np.sqrt(252))).cumsum()
    cols[name] = growth - growth[growth.index < sl.SPLIT].iloc[-1]
g = pd.DataFrame(cols).ffill()
g = pd.concat([g[(g.index >= "2012-12-01") & (g.index < sl.SPLIT)].resample("QE").last(),
               g[g.index >= sl.SPLIT].resample("ME").last()]).round(1)
g.index = g.index.strftime("%Y-%m")
folder = getattr(sl, "OUT_DIR", sl.HERE / "results" if hasattr(sl, "HERE") else None)
folder.mkdir(parents=True, exist_ok=True)
g.to_csv(folder / "growth.csv", index_label="month")
print(g.to_csv(index_label="month"))
