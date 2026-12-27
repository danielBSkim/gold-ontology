import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

src, out = sys.argv[1:3]
g = pd.read_csv(src)
g.index = pd.to_datetime(g.pop("month")) + pd.offsets.MonthEnd(0)
names = [("Squeeze breakout 3R", "Squeeze breakout", 0.92, 0.21), ("Index dip", "US index dip", 0.54, 0.68),
         ("Trend", "Multi-market trend", 0.47, 0.22), ("Combination", "Combination*", 0.21, 0.23),
         ("Trend pullback 2R", "Trend pullback", 0.19, 0.05), ("Pairs", "Pairs", -0.80, -0.16)]
INK, SOFT, GRID, BLUE, GREY = "#191919", "#666666", "#e6e6e6", "#257de0", "#d2d2d2"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK})
num = lambda v: f"{v:.2f}".replace("-", "\u2212")
sgn = lambda v: f"{v:+.0f}%".replace("-", "\u2212")
split = pd.Timestamp("2019-12-31")
fig, axes = plt.subplots(2, 3, figsize=(12, 7.4), sharex=True, sharey=True, facecolor="white")
fig.subplots_adjust(left=.06, right=.945, top=.79, bottom=.12, hspace=.42, wspace=.22)
lo, hi = g.min().min(), g.max().max()
for ax, (col, name, late, early) in zip(axes.flat, names):
    ax.axvspan(g.index[0], split, color="#f6f6f6", lw=0, zorder=0)
    for c in g:
        if c != col:
            ax.plot(g.index, g[c], color=GREY, lw=1, zorder=2)
    ax.plot(g.index, g[col], color=BLUE, lw=2, solid_capstyle="round", zorder=4)
    end = g[col].iloc[-1]
    ax.plot(g.index[-1], end, "o", ms=8, color=BLUE, mec="white", mew=2, zorder=5, clip_on=False)
    ax.annotate(sgn(end), (g.index[-1], end), xytext=(8, 0), textcoords="offset points",
                ha="left", va="center", weight="bold", annotation_clip=False, zorder=6)
    ax.set_title(name, loc="left", fontsize=11.5, weight="bold", pad=21)
    ax.text(0, 1.035, f"Sharpe {num(late)} from 2020, {num(early)} before", transform=ax.transAxes, color=SOFT, fontsize=9.5)
    ax.axhline(0, color="#a8a8a8", lw=1, zorder=1)
    ax.grid(axis="y", color=GRID, lw=.8)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%".replace("-", "\u2212"))
    ax.tick_params(length=0, colors=SOFT, labelbottom=True)
    ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in (2014, 2017, 2020, 2023, 2026)], ["2014", "2017", "2020", "2023", "2026"])
    ax.spines[:].set_visible(False)
    ax.set_xlim(g.index[0], g.index[-1] + pd.Timedelta(days=0))
    ax.set_ylim(lo - 8, hi + 10)
fig.text(.06, .945, "None of six daily systems passed, and the closest was weak before 2020", fontsize=16, weight="bold")
fig.text(.06, .885, "Growth after costs, starting from zero in January 2020. The pass mark was a Sharpe ratio of 1.0 from 2020 (white area);\n"
         "earlier years (shaded) were a check. Blue is the named system, grey the other five.", color=SOFT, fontsize=10, va="center")
fig.text(.06, .035, "IC Markets daily prices, six markets. Each system is scaled to swings of 10% a year from 2020; gains are added up, not compounded. "
         "Backtest, not real trading.\n"
         "The \u201cbefore\u201d Sharpe uses all available history, some of it from 1998; the lines start in 2013. "
         "*Combination has a sizing flaw that made its fall in February 2023 much larger.", color=SOFT, fontsize=8.5, va="center", linespacing=1.5)
fig.savefig(out, dpi=130, facecolor="white")
