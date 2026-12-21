"""Measure how strongly each gold driver has actually moved with gold.

1. Reads gold_ontology.yaml to find every driver with a free data series
   (FRED or Yahoo Finance).
2. Downloads daily data since 2010 and turns it into weekly changes.
3. Correlates each driver's weekly change with gold's weekly % change:
   over the full period, before 2022 and from 2022 onwards.
4. Checks whether the measured direction matches the ontology's claim.
5. Saves the data, a results table and a chart of rolling correlations.

Run it with:  py ontology/measure_drivers.py
"""

import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
import requests
import yaml
import yfinance as yf

HERE = Path(__file__).resolve().parent        # ontology/
ROOT = HERE.parent                            # the project folder
ONTOLOGY_FILE = HERE / "gold_ontology.yaml"
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results" / "ontology"

START = "2010-01-01"
REGIME_BREAK = "2022-01-01"     # when the real-yield link is said to have broken
ROLLING_WEEKS = 52              # window for the rolling correlation chart
WEAK = 0.10                     # |correlation| below this counts as "no real link"

GOLD_TICKER = "GC=F"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}"

# Recipes for "derived" indicators: each takes the weekly levels table and
# returns one weekly series. shift(1) means only information available BEFORE
# the week starts is used, so the correlation is a genuine prediction test.
DERIVED = {
    "gold_momentum_12w": lambda weekly: (
        weekly[GOLD_TICKER].pct_change(12, fill_method=None) * 100).shift(1),
}


# ---------------------------------------------------------------- ontology
def load_ontology():
    with open(ONTOLOGY_FILE, encoding="utf-8") as f:
        onto = yaml.safe_load(f)
    g = nx.DiGraph()
    for r in onto["relationships"]:
        g.add_edge(r["from"], r["to"], sign=r["sign"])
    return onto, g


def expected_sign(g, driver_id):
    """Sign of the driver's effect on gold, following the arrows.

    A direct arrow gives its own sign. An indirect chain multiplies the signs,
    e.g. Fed policy -(+)-> Real yields -(-)-> Gold gives a "-" overall.
    """
    if driver_id not in g or not nx.has_path(g, driver_id, "gold_price"):
        return None, None
    path = nx.shortest_path(g, driver_id, "gold_price")
    sign = 1
    for a, b in zip(path, path[1:]):
        sign *= 1 if g.edges[a, b]["sign"] == "+" else -1
    return sign, ("direct" if len(path) == 2 else "indirect")


def measurable_drivers(onto):
    """Drivers whose indicator is a free FRED / Yahoo Finance series or derived."""
    out = []
    for d in onto["drivers"]:
        ind = d["indicator"]
        if ind["source"] == "derived" and ind["code"] not in DERIVED:
            print(f"  Note: no recipe for derived indicator '{ind['code']}', skipping")
            continue
        if ind["source"] in ("FRED", "yfinance", "derived"):
            out.append({"id": d["id"], "label": d["label"], "source": ind["source"],
                        "code": ind["code"], "inverted": ind.get("inverted", False)})
    return out


# ---------------------------------------------------------------- data
def fetch_yahoo(tickers):
    data = yf.download(tickers, start=START, auto_adjust=True, progress=False)["Close"]
    if isinstance(data, pd.Series):
        data = data.to_frame(tickers[0])
    return data


def fetch_fred(code):
    # FRED refuses Python's default downloader (HTTP 403), so send a browser-like header
    resp = requests.get(FRED_URL.format(code=code), timeout=30,
                        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    resp.raise_for_status()
    s = pd.read_csv(io.StringIO(resp.text), index_col=0, parse_dates=True,
                    na_values=".").iloc[:, 0]
    s.name = code
    return s[s.index >= START]


def download_all(drivers):
    """Download every series. A series that fails is skipped with a warning."""
    yahoo_codes = [GOLD_TICKER] + [d["code"] for d in drivers if d["source"] == "yfinance"]
    print(f"Downloading from Yahoo Finance: {', '.join(yahoo_codes)}")
    frames = [fetch_yahoo(yahoo_codes)]
    for d in drivers:
        if d["source"] == "FRED":
            print(f"Downloading from FRED: {d['code']}")
            try:
                frames.append(fetch_fred(d["code"]))
            except Exception as e:
                print(f"  WARNING: could not download {d['code']} ({e}), skipping it")
    daily = pd.concat(frames, axis=1).sort_index()
    daily.index = pd.to_datetime(daily.index).tz_localize(None)
    if GOLD_TICKER not in daily or daily[GOLD_TICKER].dropna().empty:
        raise SystemExit("Could not download the gold price, so there is nothing to measure.")
    return daily


def weekly_changes(daily, drivers):
    """Weekly (Friday) levels, then changes.

    Prices (gold, dollar, oil) use % change. Rates and spreads (FRED series,
    already in %) use the change in percentage points.
    """
    weekly = daily.ffill(limit=5).resample("W-FRI").last()
    changes = pd.DataFrame(index=weekly.index)
    changes["gold"] = weekly[GOLD_TICKER].pct_change(fill_method=None) * 100
    for d in drivers:
        if d["source"] == "derived":
            ch = DERIVED[d["code"]](weekly)
        else:
            col = weekly[d["code"]]
            ch = col.diff() if d["source"] == "FRED" else col.pct_change(fill_method=None) * 100
        changes[d["id"]] = -ch if d["inverted"] else ch
    return weekly, changes.dropna(how="all")


# ---------------------------------------------------------------- analysis
def verdict(corr, sign):
    if pd.isna(corr):
        return "no data"
    if abs(corr) < WEAK:
        return "weak / no link"
    return "confirmed" if (corr > 0) == (sign > 0) else "CONTRADICTED"


def analyse(changes, drivers, g):
    rows = []
    before = changes[changes.index < REGIME_BREAK]
    after = changes[changes.index >= REGIME_BREAK]
    for d in drivers:
        sign, kind = expected_sign(g, d["id"])
        if sign is None:
            continue
        full = changes["gold"].corr(changes[d["id"]])
        pre = before["gold"].corr(before[d["id"]])
        post = after["gold"].corr(after[d["id"]])
        rows.append({
            "driver": d["label"],
            "link": kind,
            "expected": "+" if sign > 0 else "-",
            "corr_full": round(full, 2),
            "corr_2010_2021": round(pre, 2),
            "corr_2022_on": round(post, 2),
            "verdict_full": verdict(full, sign),
            "verdict_2022_on": verdict(post, sign),
            "suggested_strength": round(abs(full), 2),
        })
    return pd.DataFrame(rows).sort_values("suggested_strength", ascending=False)


# ---------------------------------------------------------------- chart
def plot_rolling(changes, drivers, out_path):
    n = len(drivers)
    cols = 2
    rows = (n + 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(11, 3 * rows), sharex=True, sharey=True)
    axes = axes.flatten()
    for ax, d in zip(axes, drivers):
        roll = changes["gold"].rolling(ROLLING_WEEKS).corr(changes[d["id"]])
        ax.axhline(0, color="#c2c2c2", linewidth=1)
        ax.axvline(pd.Timestamp(REGIME_BREAK), color="#878787", linewidth=1, linestyle="--")
        ax.plot(roll.index, roll, color="#257de0", linewidth=2)
        ax.set_title(d["label"], loc="left", fontsize=11, color="#2C2C2C")
        ax.set_ylim(-1, 1)
        ax.grid(axis="y", color="#e7e7e7", linewidth=0.8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#c2c2c2")
        ax.tick_params(colors="#5E5E5E", labelsize=9)
    for ax in axes[n:]:
        ax.set_visible(False)
    fig.suptitle(f"Rolling {ROLLING_WEEKS}-week correlation with gold's weekly return "
                 f"(dashed line: 2022)", x=0.01, ha="left", fontsize=13, color="#2C2C2C")
    fig.supylabel("Correlation", fontsize=10, color="#5E5E5E")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- main
def main():
    DATA_DIR.mkdir(exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    onto, g = load_ontology()
    drivers = measurable_drivers(onto)

    daily = download_all(drivers)
    drivers = [d for d in drivers if d["source"] == "derived"
               or (d["code"] in daily.columns and daily[d["code"]].notna().any())]
    weekly, changes = weekly_changes(daily, drivers)
    weekly.to_csv(DATA_DIR / "weekly_levels.csv")
    changes.to_csv(DATA_DIR / "weekly_changes.csv")

    results = analyse(changes, drivers, g)
    results.to_csv(RESULTS_DIR / "driver_correlations.csv", index=False)
    plot_rolling(changes, drivers, RESULTS_DIR / "rolling_correlations.png")

    pd.set_option("display.width", 160)
    print(f"\nData: {changes.index[0]:%d %b %Y} to {changes.index[-1]:%d %b %Y}, "
          f"{len(changes)} weeks\n")
    print(results.to_string(index=False))
    print(f"\nSaved: data/weekly_levels.csv, data/weekly_changes.csv,")
    print(f"       results/ontology/driver_correlations.csv, results/ontology/rolling_correlations.png")


if __name__ == "__main__":
    main()
