"""Monte Carlo test of the Turtle trades. Rules: RULES.md. Reads a trade list only; never trades.

    python monte_carlo.py                                   55-hour system
    python monte_carlo.py <trade spreadsheet> <out folder>  any other system in the same layout
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
XLSX = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "turtle-55h-study" / "turtle-55h-trades-2023-2026.xlsx"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE
N, SEED, YEAR = 10_000, 55, 52


def load():
    t = pd.read_excel(XLSX, sheet_name="Trades").rename(columns={"Result (R, after costs)": "r"})
    t = t.sort_values(["Closed", "No."], kind="stable").reset_index(drop=True)
    t["week"] = (t["Closed"].dt.normalize() - pd.Timestamp("2023-01-02")).dt.days // 7
    t["week"] = t["week"].clip(lower=0)          # trades closed on Sunday 1 Jan 2023 join the first full week
    return t


def pad(t, values):
    """weeks x most-trades-in-a-week table, in closing order, zeros where there is no trade"""
    k = t.groupby("week").cumcount()
    out = np.zeros((t["week"].max() + 1, k.max() + 1))
    out[t["week"], k] = values
    return out


def draw(rng, weeks, length, block):
    starts = rng.integers(0, weeks, (N, -(-length // block)))
    return ((starts[:, :, None] + np.arange(block)) % weeks).reshape(N, -1)[:, :length]


def worst_drop(x):
    """largest fall from a peak of the running total; x = paths x trades"""
    c = np.cumsum(x, axis=1)
    return (np.maximum(np.maximum.accumulate(c, axis=1), 0) - c).max(axis=1)


def paths(table, idx, fn, chunk=500):
    parts = [fn(table[i].reshape(len(i), -1)) for i in np.array_split(idx, len(idx) // chunk)]
    return tuple(np.concatenate(p) for p in zip(*parts))


def r_stats(x):
    return x.sum(axis=1), worst_drop(x)


def account(x):
    lg = np.log1p(x)
    return np.expm1(lg.sum(axis=1)), -np.expm1(-worst_drop(lg))


def q(a, p=(5, 50, 95)):
    return " / ".join(f"{v:,.1f}" for v in np.percentile(a, p))


def main():
    t = load()
    r = t["r"].to_numpy()
    tab = pad(t, r)
    W = len(tab)
    wk = tab.sum(axis=1)
    total, dd = r.sum(), worst_drop(r[None])[0]
    print(f"{len(t)} trades, {W} weeks, total {total:.1f}R, real worst drop {dd:.1f}R, worst trade {r.min():.2f}R, best {r.max():.1f}R")
    print(f"mean per trade {r.mean():.3f}R; average year {wk.mean()*YEAR:.0f}R")
    rng = np.random.default_rng(SEED)
    out = {}
    # taking an equal amount off every trade lowers the average result without touching the spread
    cut = {"backtest edge": 0.0, "half edge": r.mean() / 2, "no edge": r.mean()}
    for block in (4, 1, 13):
        for name, length in (("one year", YEAR), ("full", W)):
            idx = draw(rng, W, length, block)
            for edge, c in cut.items():
                s, d = paths(pad(t, r - c), idx, r_stats)
                print(f"block {block:2d} {name:8s} {edge:13s} total 5/50/95: {q(s)} | loses {np.mean(s<0):.1%} | "
                      f"worst drop 50/95/99: {q(d,(50,95,99))} | >= real total {np.mean(s>=total):.2%}")
                if block == 4:
                    out[f"{name}|{edge}|total"], out[f"{name}|{edge}|drop"] = s, d
    idx = np.argsort(rng.random((N, W)), axis=1)
    _, d = paths(tab, idx, r_stats)
    print(f"\nshuffled weeks: worst drop 5/50/95/99 {q(d,(5,50,95,99))}; as bad or worse than real {np.mean(d>=dd):.1%}")
    out["shuffle|drop"] = d
    gold = (t["Market"] == "Gold").to_numpy()
    idx = draw(rng, W, YEAR, 4)
    for name, f in (("a 1% all", np.full(len(t), .01)), ("b gold 2%", np.where(gold, .02, .01))):
        for edge in cut:
            g, d = paths(pad(t, (r - cut[edge]) * f), idx, account)
            print(f"account {name} {edge:13s}: year % 5/50/95 {q(100*g)} | loses {np.mean(g<0):.1%} | worst drop % 50/95 {q(100*d,(50,95))} | "
                  f"30% {np.mean(d>=.3):.1%} 50% {np.mean(d>=.5):.1%} 70% {np.mean(d>=.7):.1%}")
            out[f"acct {name}|{edge}|growth"], out[f"acct {name}|{edge}|drop"] = g, d
        g, d = account(((r) * f)[None])
        print(f"   real order, full history: growth {g[0]:.0%}, worst drop {d[0]:.1%}")
    pd.DataFrame({k: pd.Series(v) for k, v in out.items()}).round(4).to_csv(OUT / "simulations.csv.gz", index=False)


if __name__ == "__main__":
    main()
