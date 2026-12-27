"""One check of the "keep a third" exit on trades opened before 2023. Rules: RULES_third.md. Reads saved prices only."""
import time

import pandas as pd

import turtle_exits as te

NEW = "Keep a third"
KW = dict(lock_at=8.0, lock=1 / 3)


def main(jobs, extra):
    te.init(jobs)
    print("0. SIMULATOR CHECK, current exit", flush=True)
    te.check_base(jobs)
    two = ["Current", NEW]
    run = lambda js: pd.concat([te.one((j[0], n, k)) for j in js for n, k in zip(two, ({}, KW))], ignore_index=True)
    t = run(jobs)
    t = t[t["time"] < te.CUT]
    print("\n1. CHECK: gold, Bitcoin, Brent, opened before 2023\n" + te.table(t, two))
    g = t.pivot_table(index="idea", columns="market", values="r", aggfunc="sum").loc[two]
    print("\nTotal R by market\n" + g.round(1).to_string())
    print("\nTotal R by year\n" + t.pivot_table(index="idea", columns=t["time"].dt.year, values="r", aggfunc="sum").loc[two].round(1).to_string())
    a, b = (te.row(t[t["idea"] == n]) for n in two)
    ok = {"higher total": b["total R"] > a["total R"], "higher Sharpe": b["monthly Sharpe"] > a["monthly Sharpe"],
          "better in 2 of 3 markets": int((g.loc[NEW] > g.loc["Current"]).sum()) >= 2,
          "keeps 90% of 20R+ wins": b["20R+ total"] >= .9 * a["20R+ total"]}
    print("\n" + ", ".join(f"{k}: {bool(v)}" for k, v in ok.items()), "->", "PASS" if all(ok.values()) else "FAIL")
    m = [t[t["idea"] == n].groupby(t["exit_time"].dt.to_period("M"))["r"].sum() for n in two]
    x = m[1].sub(m[0], fill_value=0)
    print(f"Monthly difference: {x.mean():+.2f}R a month, t {x.mean() / x.std() * len(x) ** .5:+.1f}")
    te.init(extra)
    e = run(extra)
    for j in extra:
        print(f"\nSecond look, {j[0]}, full history\n" + te.table(e[e["market"] == j[0]], two))


if __name__ == "__main__":
    import turtle as tt
    clock, time.time = time.time, lambda: 0.0
    jobs = []
    for m in te.MAIN + te.EXTRA:
        m1, comm, info = tt.load_market(m, tt.SETTINGS)
        jobs.append((m, m1, comm, {k: getattr(info, k) for k in te.FIELDS}))
    time.time = clock
    main(jobs[:3], jobs[3:])
