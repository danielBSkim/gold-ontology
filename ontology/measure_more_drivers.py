"""Tests four drivers that measure_drivers.py cannot reach: war risk, trader positioning,
policy uncertainty and gold volatility.

THE RULES (written on 23 Dec 2026, before any result was seen)
- Weekly data from January 2010, Friday to Friday, to match measure_drivers.py.
- Geopolitical risk (claimed +): change in the log of the week's average daily index.
- Policy uncertainty (claimed +): change in the log of the week's average daily index.
- Gold volatility (claimed +): change in the GVZ index over the week.
  These three are compared with gold's move in the SAME week. They explain; they do not predict.
- Futures positioning (claimed -): "extreme longs tend to reverse" is a claim about what
  happens NEXT, so it is tested as a forecast. Hedge funds' net long position, as a share of
  open interest, is ranked against its own past three years, then compared with gold's move
  the FOLLOWING week. The 4-week version is shown as well but does not decide the label.
- A link is "measured" only if all of these hold: the correlation is at least 0.10 in the
  claimed direction, t is at least 2.5 (stricter than usual, because four links are tested at
  once), the sign is the same in 2010-2021 and since 2022, and the effect keeps its sign with
  t of at least 2 once the dollar and real yields are held still.
- It is "contradicted" if the same four things hold in the opposite direction. Otherwise "weak".

Run it with:  py ontology/measure_more_drivers.py      (after measure_drivers.py)
It writes results/ontology/more_drivers.csv. Reading the war risk file needs:  py -m pip install xlrd
"""

import io

import numpy as np
import pandas as pd
import requests

from graph import ROOT

WEEKLY = ROOT / "data" / "weekly_changes.csv"
CACHE = ROOT / "data" / "more_drivers"
OUT = ROOT / "results" / "ontology" / "more_drivers.csv"
REGIME_BREAK = "2022-01-01"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
GPR = "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls"
CFTC = ("https://publicreporting.cftc.gov/resource/72hh-3qpy.json?cftc_contract_market_code=088691"
        "&$limit=5000&$order=report_date_as_yyyy_mm_dd")
CLAIMS = {"geopolitical_risk": "+", "policy_uncertainty": "+", "gold_volatility": "+", "futures_positioning": "-"}


def fetch(name, url):
    """Download a file once and keep it in data/, which stays off GitHub."""
    path = CACHE / name
    if not path.exists():
        reply = requests.get(url, timeout=60)
        reply.raise_for_status()
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(reply.content)
    return path.read_bytes()


def fred(code):
    s = pd.read_csv(io.BytesIO(fetch(f"{code}.csv", FRED + code)), index_col=0, parse_dates=True, na_values=".").iloc[:, 0]
    return s.dropna()


def load():
    weekly = pd.read_csv(WEEKLY, index_col=0, parse_dates=True)
    if weekly["gold"].iloc[-1] == 0:                       # a week that has not finished
        weekly = weekly.iloc[:-1]

    gpr = pd.read_excel(io.BytesIO(fetch("gpr.xls", GPR)))
    gpr = pd.Series(gpr["GPRD"].to_numpy(float), index=pd.to_datetime(gpr["date"])).dropna()
    log_week = lambda s: np.log(s[s > 0].resample("W-FRI").mean()).diff()
    weekly["geopolitical_risk"] = log_week(gpr)
    weekly["policy_uncertainty"] = log_week(fred("USEPUINDXD"))
    weekly["gold_volatility"] = fred("GVZCLS").resample("W-FRI").last().diff()

    # The report counts positions on a Tuesday and comes out that Friday, so it is known by
    # the Friday it is filed under here
    cot = pd.read_json(io.BytesIO(fetch("cftc_gold.json", CFTC)))
    day = pd.to_datetime(cot["report_date_as_yyyy_mm_dd"])
    net = (cot["m_money_positions_long_all"].astype(float) - cot["m_money_positions_short_all"].astype(float)) / cot["open_interest_all"].astype(float)
    net = pd.Series(net.to_numpy(), index=day).resample("W-FRI").last()
    weekly["futures_positioning"] = net.rolling(156, min_periods=150).rank(pct=True)
    weekly["next_week"] = weekly["gold"].shift(-1)
    weekly["next_4_weeks"] = ((1 + weekly["gold"] / 100).rolling(4).apply(np.prod, raw=True).shift(-4) - 1) * 100
    return weekly


def corr(d, a, b):
    d = d[[a, b]].dropna()
    c = d[a].corr(d[b])
    return c, c * np.sqrt((len(d) - 2) / (1 - c * c)), len(d)


def held_still(d, driver, target, lags=0):
    """Effect of the driver on the target with the dollar and real yields in the same regression.

    With lags it allows for overlapping 4-week windows (the Newey-West method)."""
    names = [driver, "us_dollar", "real_yields"]
    d = d[names + [target]].dropna()
    z = (d - d.mean()) / d.std()
    x, y = z[names].to_numpy(), z[target].to_numpy()
    inv = np.linalg.inv(x.T @ x)
    beta = inv @ x.T @ y
    u = x * (y - x @ beta)[:, None]
    s = u.T @ u
    for lag in range(1, lags + 1):
        g = u[lag:].T @ u[:-lag]
        s += (1 - lag / (lags + 1)) * (g + g.T)
    return beta[0], beta[0] / np.sqrt((inv @ s @ inv)[0, 0])


def label(claim, c, t, before, since, joint, joint_t):
    if not (abs(c) >= 0.10 and abs(t) >= 2.5 and c * before > 0 and c * since > 0 and c * joint > 0 and abs(joint_t) >= 2):
        return "weak"
    return "measured" if (c > 0) == (claim == "+") else "contradicted"


def main():
    d = load()
    rows = []
    for driver, claim in CLAIMS.items():
        targets = ["next_week", "next_4_weeks"] if driver == "futures_positioning" else ["gold"]
        for target in targets:
            c, t, n = corr(d, driver, target)
            before, since = corr(d[d.index < REGIME_BREAK], driver, target)[0], corr(d[d.index >= REGIME_BREAK], driver, target)[0]
            joint, joint_t = held_still(d, driver, target, lags=3 if target == "next_4_weeks" else 0)
            rows.append({"from": driver, "to": "gold_price", "compared_with": {"gold": "same week"}.get(target, target.replace("_", " ")),
                         "claimed_sign": claim, "corr_2010_on": round(c, 2), "t": "" if target == "next_4_weeks" else round(t, 1),
                         "weeks": n, "corr_2010_2021": round(before, 2), "corr_2022_on": round(since, 2),
                         "with_dollar_and_yields_held_still": round(joint, 2), "joint_t": round(joint_t, 1),
                         "label": "" if target == "next_4_weeks" else label(claim, c, t, before, since, joint, joint_t)})
    table = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False)
    print(f"Weekly data {d.index[0]:%d %b %Y} to {d.index[-1]:%d %b %Y}\n\n{table.T.to_string(header=False)}\n\nSaved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
