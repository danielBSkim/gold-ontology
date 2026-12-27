"""Collects every test in the project into one file for the desk's Track record area: record.json.

Run in the cloud: python build_record.py <where to write record.json>
Numbers are copied from each test's own record. Only the parts marked NEW are worked out here.

NEW, rules fixed before running (27 Dec 2026):
 Luck check and losing-year chance for systems that never had a Monte Carlo test. It copies the Turtle test: 10,000 redrawn
 histories, blocks of about four weeks (one month where only monthly results exist), the same years the system is judged on.
 Luck = average set to zero, how often is the real total reached? Losing year = how often do 12 redrawn months end below zero?
 The two Turtles keep the numbers of their own, fuller test. Nothing is chosen or changed because of the outcome.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

P = Path("/mnt/project-files")
rng = np.random.default_rng(27122026)


def redraw(x, per_year, n=10000):
    """x: results in blocks of about a month."""
    x = np.asarray(x, float)
    full = x[rng.integers(0, len(x), (n, len(x)))].sum(1)
    luck = (full - x.mean() * len(x) >= x.sum()).mean()
    year = x[rng.integers(0, len(x), (n, per_year))].sum(1)
    k = 10 / (x.std(ddof=1) * per_year ** .5)            # drawn at the same yearly ups and downs of 10%
    return dict(luck=round(float(luck), 4), lose_year=round(float((year < 0).mean()), 3), year=[round(float(q) * k, 1) for q in np.percentile(year, [5, 50, 95])], new=True)


def fall(cum):
    c = np.r_[0, np.asarray(cum, float)]
    return float((np.maximum.accumulate(c) - c).max())


def monthly_sharpe(m):
    return float(m.mean() / m.std(ddof=1) * 12 ** .5)


curves, S = {}, {}

# ------------------------------------------------ the Turtles, from their trade lists
for k, f in (("t24", "turtle-24h-study/turtle-24h-trades-2023-2026.xlsx"), ("t55", "turtle-55h-study/turtle-55h-trades-2023-2026.xlsx")):
    d = pd.read_excel(P / f, "Trades").sort_values("Closed")
    r = d["Result (R, after costs)"]
    w, l = r[r > 0], r[r <= 0]
    m = pd.Series(r.values, index=pd.to_datetime(d["Closed"])).resample("ME").sum()
    curves[k] = m
    yearly = r.sum() / 3.97
    S[k] = dict(sharpe=monthly_sharpe(m), t=r.mean() / r.std() * len(r) ** .5, hit=(r > 0).mean(), rr=w.mean() / -l.mean(), pf=w.sum() / -l.sum(), avg=r.mean(),
                n=len(r), total=r.sum(), dd=fall(r.cumsum()), dd_years=fall(r.cumsum()) / yearly, avg_loss=l.mean(), worst=r.min(),
                buys=r[d["Direction"] == "Buy"].sum(), sells=r[d["Direction"] == "Sell"].sum())
def scaled(m, q):
    k = 10 / (m.std(ddof=1) * 12 ** .5)
    return [round(v * k, 1) for v in q]
S["t24"]["mc"] = dict(luck=.023, lose_year=.152, year=scaled(curves["t24"], (-84.3, 147.1, 392.8)))
S["t55"]["mc"] = dict(luck=.0326, lose_year=.171, year=scaled(curves["t55"], (-89.2, 123.2, 346.5)))

# ------------------------------------------------ Test 7, from its monthly growth lines (points at 10% yearly ups and downs)
g = pd.read_csv(P / "portfolio/growth.csv", index_col=0)
names7 = {"Squeeze breakout 3R": "squeeze", "Index dip": "dip", "Trend": "trend", "Combination": "combo", "Trend pullback 2R": "pullback", "Pairs": "pairs"}
g.index = pd.to_datetime(g.index) + pd.offsets.MonthEnd(0)
for col, k in names7.items():
    late = g[col][g.index >= "2020-01-31"]
    base = g[col][g.index < "2020-01-01"].iloc[-1]
    m = late.diff().fillna(late.iloc[0] - base)
    curves[k] = m
    S[k] = dict(dd=fall(m.cumsum()), dd_years=fall(m.cumsum()) / (m.mean() * 12) if m.mean() > 0 else None, mc=redraw(m, 12))

# ------------------------------------------------ Open Drive, unseen 2025-26
q = pd.read_csv(P / "intraday-lab/daily_results.csv", index_col=0, parse_dates=True).iloc[:, 0]
u = q["2025":]
b = u.to_numpy()[:len(u) // 20 * 20].reshape(-1, 20).sum(1)
curves["drive"] = (q * 100).resample("ME").sum()
won, lost = u[u > 0], u[u < 0]
S["drive"] = dict(sharpe=u.mean() / u.std() * 252 ** .5, t=u.mean() / u.std() * len(u) ** .5, hit=len(won) / (len(won) + len(lost)), rr=won.mean() / -lost.mean(),
                  pf=won.sum() / -lost.sum(), dd=fall((u * 100).cumsum()), dd_years=fall(u.cumsum()) / (u.mean() * 252), n=None, mc=redraw(b, 13))

# ------------------------------------------------ the same four years for every system that has a monthly line
same, lines = {}, {}
for k, m in curves.items():
    m = m[(m.index >= "2023-01-01") & (m.index < "2027-01-01")]
    m = m * 10 / (m.std(ddof=1) * 12 ** .5)
    lines[k] = [[int(d.timestamp()), round(float(v), 2)] for d, v in zip(m.index, m.cumsum())]
    same[k] = dict(sharpe=round(monthly_sharpe(m), 2), dd=round(fall(m.cumsum()), 1), gain=round(float(m.sum()), 1), months=round(float((m > 0).mean()), 2))

# ------------------------------------------------ the 231 intraday trials by idea
NAMES = dict(gapgo=("Gap and go", "follow"), noise=("Noise area momentum", "follow"), noise_har=("Noise area on days forecast to be busy", "follow"), orb=("Opening range breakout", "follow"),
             pdbreak=("Break of yesterday's high or low", "follow"), bigmove=("Follow a big move", "follow"), channel=("Channel breakout", "follow"), twaptrend=("Trend against the session average", "follow"),
             kalman=("Kalman trend", "follow"), lasthalf=("Last half hour follows the day", "follow"), firsthalf=("First half hour predicts the last", "follow"), regtrend=("Regression trend", "follow"),
             squeeze=("Squeeze breakout", "follow"), sweep=("Sweep of yesterday's high or low", "fade"), wyckoff=("Wyckoff spring and upthrust", "fade"), gapfade=("Fade the opening gap", "fade"),
             bigfade=("Fade a big move", "fade"), twapfade=("Fade back to the session average", "fade"), regfade=("Regression channel fade", "fade"), rsi2=("RSI(2) pullback", "fade"), boll=("Bollinger band fade", "fade"),
             ou=("Ornstein-Uhlenbeck fade", "fade"), pair=("Gold and silver pair", "fade"), varratio=("Switch between following and fading", "other"), samehalf=("Same half hour as past days", "other"),
             ml=("Machine learning", "other"), asia_long=("Gold long in Asia", "other"), fix_short=("Gold short into the London fix", "other"), btc_late=("Bitcoin 21:00 to 23:00", "other"), eia=("Oil inventory half hour", "other"))
MK = dict(gold="Gold", ndx="Nasdaq", btc="Bitcoin", brent="Brent", silver="Silver")
SE = dict(NY="New York", LD="London", UTC="all day")
c = pd.read_csv(P / "intraday-lab/all_231_trials.csv")
assert len(c) == 231 and set(c.fam) <= set(NAMES), set(c.fam) - set(NAMES)
fam = []
for k, x in c.groupby("fam"):
    top = x.loc[x.t.idxmax()]
    a, _, s = top.sess.partition("_")
    fam.append(dict(name=NAMES[k][0], style=NAMES[k][1], tests=len(x), made=int((x.net > 0).sum()), before=None if x.gross.isna().all() else round(float(x.gross.mean()) * 100, 1),
                    after=round(float(x.net.mean()) * 100, 1), hit=round(float(x.win.mean()), 3), best=f"{MK.get(a, a)}, {SE.get(s, s)}" if s else a, best_t=round(float(top.t), 1),
                    best_sharpe=round(float(top.sharpe), 2)))
fam.sort(key=lambda x: -x["after"])
c["style"] = c.fam.map(lambda k: NAMES[k][1])
styles = {k: dict(tests=len(x), made=int((x.net > 0).sum()), made_before=int((x.gross > 0).sum()), before=round(float(x.gross.mean()) * 100, 1), after=round(float(x.net.mean()) * 100, 1), hit=round(float(x.win.mean()), 3))
          for k, x in c.groupby("style")}

out = dict(S=S, same=same, lines=lines, fam=fam, styles=styles)
if __name__ == "__main__":
    print(json.dumps({k: {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()} for k, v in S.items()}, indent=0, default=float))
    print(json.dumps(same)); print(styles)
    print({x["name"]: (x["made"], x["tests"]) for x in fam})
    from record_text import build
    Path(sys.argv[1]).write_text(json.dumps(build(out), default=float, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
