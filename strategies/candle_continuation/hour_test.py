"""1-hour candle continuation. Rules: results/test9_candle_continuation/HOUR_RULES.md. Usage: py hour_test.py <1-minute gold pickle>"""
import sys, os
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timeframe_test as tt
if __name__ == "__main__":
    pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40)
    d = pd.read_pickle(sys.argv[1]); d = d[(d[["open", "high", "low", "close"]] > 0).all(axis=1)].drop_duplicates("utc", keep="last").sort_values("utc")
    d = d[d.utc >= "2018-07-01"].reset_index(drop=True)
    P = [("2018-23", d[d.utc < "2024-01-01"]), ("2024", d[(d.utc >= "2024-01-01") & (d.utc < "2025-01-01")]), ("2025-26", d[d.utc >= "2025-01-01"]), ("all", d)]
    jobs = P + [("random 2025-26", tt.coin(P[2][1].reset_index(drop=True)))]
    with ThreadPoolExecutor(4) as ex: r = pd.DataFrame([x for y in ex.map(lambda j: tt.one(*j, 60), jobs) for x in y if x["distances"] == "scaled"])
    r.to_csv("hour_results.csv", index=False); print(r.drop(columns=["by_year", "distances", "candle"]).round(3).to_string(index=False))
    for x in r[r.period == "all"].itertuples(): print(x.exit, x.by_year)
