"""Added AFTER seeing the main results (not in RULES.md): chance of a 50% fall within a year at smaller sizes. Also draws the chart."""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import monte_carlo as mc

t = mc.load(); r = t["r"].to_numpy()
W = t["week"].max() + 1
idx = mc.draw(np.random.default_rng(mc.SEED + 1), W, mc.YEAR, 4)
NAME = "24h" if "24h" in mc.XLSX.name else "55h"
sizes, res = [.10, .25, .50, .75, 1.0], {}
for f in sizes:
    for edge, c in (("backtest", 0), ("half", r.mean() / 2)):
        g, d = mc.paths(mc.pad(t, (r - c) * f / 100), idx, mc.account)
        res[f, edge] = np.mean(d >= .5)
        print(f"{f:.2f}% {edge:8s}: 50% fall {np.mean(d>=.5):6.1%} | 30% fall {np.mean(d>=.3):6.1%} | worst drop 50/95 {mc.q(100*d,(50,95))} | "
              f"year 5/50/95 {mc.q(100*g)} | loses {np.mean(g<0):.1%}")

INK, SOFT, BLUE, ORANGE = "#191919", "#666666", "#257de0", "#f47230"
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.edgecolor": "#cccccc", "xtick.color": SOFT, "ytick.color": SOFT, "font.size": 11})
s = pd.read_csv(mc.OUT / "simulations.csv.gz", usecols=["full|backtest edge|total", "full|no edge|total"])
fig, (a, b) = plt.subplots(1, 2, figsize=(14, 6), dpi=130, facecolor="white", gridspec_kw={"wspace": .22})
bins = np.arange(-1100, 1701, 50)
for col, c, name in (("full|no edge|total", ORANGE, "No edge (pure luck)"), ("full|backtest edge|total", BLUE, "Turtle trades redrawn")):
    h, _ = np.histogram(s[col], bins); h = h / 100
    a.fill_between(bins[:-1] + 25, h, color=c, alpha=.12, lw=0); a.plot(bins[:-1] + 25, h, color=c, lw=2, label=name)
top = 9.8
a.axvline(r.sum(), ymax=.86, color=INK, lw=1.3, ls=(0, (4, 3)))
a.text(r.sum() + 25, top * .83, f"real backtest +{r.sum():.0f}R", va="center")
a.set_ylim(0, top); a.set_xlim(-1000, 1550); a.set_xlabel("Total after four years (R)", color=SOFT); a.set_ylabel("% of simulated histories", color=SOFT)
a.legend(frameon=False, loc="upper left")
a.set_title(f"Luck alone matches it about {100 * np.mean(s['full|no edge|total'] >= r.sum()):.0f}% of the time", loc="left", fontsize=13, weight="bold", pad=14)
x = np.arange(len(sizes))
for k, (e, c, n) in enumerate((("backtest", BLUE, "If the backtest's edge continues"), ("half", ORANGE, "If half the edge is gone"))):
    v = [100 * res[f, e] for f in sizes]
    bars = b.bar(x + (k - .5) * .38, v, .35, color=c, label=n)
    for q, y in zip(bars, v):
        b.text(q.get_x() + q.get_width() / 2, y + 1.5, "<1%" if y < 1 else f"{y:.0f}%", ha="center", fontsize=10)
b.set_xticks(x, [f"{f:g}%" for f in sizes]); b.set_ylim(0, 112); b.set_xlabel("Risk per unit, all three markets", color=SOFT)
b.set_ylabel("Chance in one year (%)", color=SOFT); b.legend(frameon=False, loc="upper left")
b.set_title("Chance the account halves from a peak within a year", loc="left", fontsize=13, weight="bold", pad=14)
for ax in (a, b):
    ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#eeeeee"); ax.set_axisbelow(True); ax.tick_params(length=0)
fig.savefig(mc.OUT / f"monte-carlo-{NAME}.png", bbox_inches="tight", facecolor="white")
