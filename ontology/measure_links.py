"""Test the links BETWEEN drivers, and each driver with the others held still.

measure_drivers.py compares every driver with gold, one at a time. That leaves two gaps:

1. A link such as "Fed policy pushes the dollar" has to be tested on Fed policy and the
   dollar, not on Fed policy and gold.
2. Drivers move together. If a driver only seems to matter because it moves with real
   yields, its link should vanish once real yields are taken into account.

This script fills both gaps from the weekly data that measure_drivers.py saves.

Run it with:  py ontology/measure_links.py      (after measure_drivers.py)
It writes results/ontology/link_tests.csv and results/ontology/joint_test.csv.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data" / "weekly_changes.csv"
OUT = ROOT / "results" / "ontology"
REGIME_BREAK = "2022-01-01"

# Fed policy and recession fears are left out: both are built from the 2-year or 10-year
# yield, so putting them beside real yields would count the same thing twice.
JOINT = ["us_dollar", "real_yields", "inflation_expectations", "fiscal_worries",
         "equity_stress", "energy_costs"]


def periods(df):
    return {"2010_on": df, "2010_2021": df[df.index < REGIME_BREAK], "2022_on": df[df.index >= REGIME_BREAK]}


def link_tests(changes, relationships):
    """Correlation for every arrow whose two ends both have weekly data."""
    rows = []
    for r in relationships:
        a, b = r["from"], "gold" if r["to"] == "gold_price" else r["to"]
        if a not in changes or b not in changes:
            continue
        row = {"from": r["from"], "to": r["to"], "claimed_sign": r["sign"]}
        for name, part in periods(changes).items():
            pair = part[[a, b]].dropna()
            c, n = pair[a].corr(pair[b]), len(pair)
            row[f"corr_{name}"] = round(c, 2)
            if name == "2010_on":
                row["weeks"], row["t"] = n, round(c * np.sqrt((n - 2) / (1 - c * c)), 1)
        rows.append(row)
    return pd.DataFrame(rows)


def joint_test(changes):
    """One regression of gold on several drivers at once.

    Everything is in standard deviations, so 'effect' reads like a correlation. The t values
    use White's method, which stays honest when some weeks are far wilder than others.
    """
    rows = []
    for name, part in periods(changes).items():
        d = part[["gold"] + JOINT].dropna()
        z = (d - d.mean()) / d.std()
        x, y = z[JOINT].to_numpy(), z["gold"].to_numpy()
        inv = np.linalg.inv(x.T @ x)
        beta = inv @ x.T @ y
        err = y - x @ beta
        se = np.sqrt(np.diag(inv @ (x.T * err ** 2) @ x @ inv))
        for driver, b, s in zip(JOINT, beta, se):
            rows.append({"period": name, "driver": driver, "effect": round(b, 2), "t": round(b / s, 1),
                         "weeks": len(d), "r_squared": round(1 - (err @ err) / (y @ y), 2)})
    return pd.DataFrame(rows)


def main():
    if not DATA.exists():
        raise SystemExit("No weekly data yet. Run this first:  py ontology/measure_drivers.py")
    changes = pd.read_csv(DATA, index_col=0, parse_dates=True)
    # The last row can be a week that has not finished; drop it if gold has not moved.
    if changes["gold"].iloc[-1] == 0:
        changes = changes.iloc[:-1]
    onto = yaml.safe_load((HERE / "gold_ontology.yaml").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    links, joint = link_tests(changes, onto["relationships"]), joint_test(changes)
    links.to_csv(OUT / "link_tests.csv", index=False)
    joint.to_csv(OUT / "joint_test.csv", index=False)
    print(f"Weekly data to {changes.index[-1]:%d %b %Y}\n\nEach link on its own:\n{links.to_string(index=False)}")
    print(f"\nAll drivers together:\n{joint.to_string(index=False)}")


if __name__ == "__main__":
    main()
