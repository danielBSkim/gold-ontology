"""Exports the 24-hour Turtle backtest's trades (positions opened from 1 Jan 2023) for study.

    py export.py      (MetaTrader 5 open and logged in)

Same setup as gold-ontology/strategies/turtle_entry_hours.py. Reads saved prices only, never trades.
"""
import json
import sys
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import turtle as tt
from turtle_entry_hours import FIELDS, MARKETS, START

OUT = Path(__file__).resolve().parent
clock, meta, full = time.time, {"markets": {}}, []
s = dict(tt.SETTINGS, trail_atr=4.0, intraday=False, s2_entry=24)
for m in MARKETS:
    time.time = lambda: 0.0                 # use the saved candles whatever their age: no download
    m1, comm, info = tt.load_market(m, tt.SETTINGS)
    time.time = clock
    info = {k: getattr(info, k) for k in FIELDS}
    t, _ = tt.simulate(m1, "1h", s, 2, SimpleNamespace(**info), comm)
    full.append(t.assign(market=m))
    h = tt.resample(m1, "1h").loc["2022-12-01":, ["open", "high", "low", "close"]]
    h.rename_axis("time").to_csv(OUT / f"h1_{m}.csv")
    meta["markets"][m] = {"commission_per_unit": comm, **info, "first_minute": str(m1.index[0]),
                          "last_minute": str(m1.index[-1]), "h1_rows": len(h)}
    del m1

a = pd.concat(full, ignore_index=True)
t = a[a["time"] >= "2023-01-01"].sort_values(["time", "market"], kind="stable").reset_index(drop=True)
t.insert(0, "trade", range(1, len(t) + 1))
t["fills"] = [json.dumps([[str(x), float(p)] for x, p in f]) for f in t["fills"]]
t.to_csv(OUT / "trades.csv", index=False)

real = lambda x: x[x["exit_reason"] != "end of data"]
stat = lambda x: {"count": len(x), "avg_r_net": float(x["r_net"].mean())}
for m in MARKETS:
    meta["markets"][m]["exported_from_2023"] = stat(real(t[t["market"] == m]))
meta["exported_rows_including_end_of_data"] = len(t)
meta["end_of_data_rows"] = int((t["exit_reason"] == "end of data").sum())
meta["all_exported_from_2023"] = stat(real(t))
meta["check_from_2021_03_01"] = stat(real(a[a["time"] >= START]))
(OUT / "meta.json").write_text(json.dumps(meta, indent=2, default=lambda x: x.item()), encoding="utf-8")
with zipfile.ZipFile(OUT / "study.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in ["trades.csv", *(f"h1_{m}.csv" for m in MARKETS), "meta.json"]:
        z.write(OUT / f, f)
