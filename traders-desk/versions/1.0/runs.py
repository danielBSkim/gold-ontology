"""Runs tests in the background and keeps an honest record of them.

Every test has a design period, which you may look at as often as you like, and an unseen period,
which stays shut until you open it. The desk remembers how many versions you tried and when the
unseen period was opened, because both change what a good result means.
"""
import hashlib
import json
import threading
import time
import traceback
import uuid
from statistics import NormalDist

import numpy as np

import engine as E
import store

JOBS, LOCK = {}, threading.Lock()
ONE = threading.Semaphore(1)                       # one heavy test at a time


def stamp(text):
    try:
        return int(np.datetime64(str(text)[:10], "s").astype(int))
    except ValueError:
        raise E.RuleError("Dates must look like 2020-01-01.")


def day(t):
    return str(np.datetime64(int(t), "s"))[:10]


def fingerprint(spec):
    s = {k: v for k, v in spec.items() if k not in ("name", "note")}
    return hashlib.sha1(json.dumps(s, sort_keys=True).encode()).hexdigest()[:12]


def request(q):
    """Check a test's settings."""
    spec, mk = E.check(q.get("spec")), store.markets()
    ms = [m for m in dict.fromkeys(q.get("markets") or []) if m in mk]
    if not ms:
        raise E.RuleError("Pick at least one market.")
    if q.get("tf") not in E.TF:
        raise E.RuleError("Pick a timeframe.")
    a, b, c = stamp(q.get("start")), stamp(q.get("split")), stamp(q.get("end"))
    if not a < b < c:
        raise E.RuleError("The dates must run in order: start, unseen from, end.")
    cost = float(q.get("cost") or 1)
    if not 0 <= cost <= 10:
        raise E.RuleError("Costs must be between 0 and 10 times.")
    return dict(spec=spec, markets=ms, tf=q["tf"], start=a, split=b, end=c, cost=cost,
                strategy=str(q.get("strategy") or "")[:40] or uuid.uuid4().hex[:12])


def simulate(q, t0, t1, say, chance=None, spec=None):
    """All markets of one test. Returns trades in closing order, and notes on the data used."""
    mk, trades, notes = store.markets(), [], []
    for i, m in enumerate(q["markets"]):
        nm = mk[m]["name"]
        say(i / len(q["markets"]), f"Testing {nm}")
        ex, used = store.for_test(m, q["tf"], t0)
        a = max(t0, int(ex.t[0]))
        if a > t0 + 7 * E.DAY:
            notes.append(f"{nm} prices only start on {day(a)}.")
        if ex.t[-1] < t1 - 7 * E.DAY:
            notes.append(f"{nm} prices stop on {day(ex.t[-1])}.")
        if used != "M1":
            notes.append(f"{nm} used {dict(H1='hourly', D1='daily')[used]} candles, because minute candles don't go back that far. "
                         "When a candle reaches both the stop and the target, the loss is counted.")
        if "swap_mode" not in mk[m]:
            notes.append(f"{nm} overnight fees are an estimate until MetaTrader has been read once.")
        if a >= t1:
            continue
        got = E.simulate(ex, spec or q["spec"], q["tf"], mk[m], a, t1, q["cost"],
                         progress=lambda f, i=i, nm=nm: say((i + f) / len(q["markets"]), f"Testing {nm}"),
                         chance=chance and (chance[0][m], chance[1]))
        for t in got:
            t["m"] = m
        trades += got
    trades.sort(key=lambda t: t["out"])
    return trades, notes


def t_mark(tries):
    """The t-statistic needed. The more versions tried, the more likely one looks good by luck."""
    return round(NormalDist().inv_cdf(1 - .05 / max(tries, 6)), 2)


def verdict(s, tries):
    need = t_mark(tries)
    if not s["n"]:
        return dict(ok=False, text="It never traded in this period.", marks=[])
    sh = s["sharpe"]
    marks = [
        dict(k="Enough trades", v=f"{s['n']:,}", need="100 or more", ok=s["n"] >= 100),
        dict(k="Makes money after costs", v=f"{s['avg']:+.2f}R a trade".replace("-", "\u2212"), need="above 0", ok=s["avg"] > 0),
        dict(k="Unlikely to be luck", v=f"t {s['t']:.1f}".replace("-", "\u2212"), need=f"{need} or more after {tries} version{'s' * (tries != 1)}", ok=s["t"] >= need),
        dict(k="Steady enough", v=f"Sharpe {sh:.2f}".replace("-", "\u2212") if sh is not None else "too short", need="1.0 or more", ok=(sh or 0) >= 1),
        dict(k="Survives double costs", v=f"{s['total'] - s['cost']:+.0f}R".replace("-", "\u2212"), need="above 0", ok=s["total"] - s["cost"] > 0),
    ]
    miss = [m for m in marks if not m["ok"]]
    if not miss:
        text = "Passes every mark on the design years. That makes it worth opening the unseen years once."
    elif s["avg"] <= 0:
        text = "Loses money after costs."
        if s["gross"] > 0:
            text = "Makes money before costs, but costs eat it."
    else:
        text = "Makes money, but isn't proven: " + ", ".join(m["k"][0].lower() + m["k"][1:] for m in miss) + " missed."
    return dict(ok=not miss, text=text, marks=marks)


def pack(trades, t0, t1):
    return dict(score=E.score(trades, t0, t1), years=E.split_by(trades, "year"), markets=E.split_by(trades, "m"),
                sides=E.split_by(trades, "side"), whys=E.split_by(trades, "why"),
                trades=[[t["in"], t["out"], t["d"], t["units"], round(t["entry"], 6), round(t["exit"], 6), round(t["r"], 4), t["why"],
                         t["m"], round(t["best"], 2), round(t["atr"], 6)] for t in trades])


# ---------------------------------------------------------------- the record of tries
def ledger(sid):
    return store.read("ledger.json", {}).get(sid, {"tries": [], "opened": []})


def note_try(sid, key):
    with store.LOCK:
        all_ = store.read("ledger.json", {})
        x = all_.setdefault(sid, {"tries": [], "opened": []})
        if key not in x["tries"]:
            x["tries"].append(key)
        store.write("ledger.json", all_)
        return len(x["tries"])


def do_test(q, say):
    fp = fingerprint(q["spec"])
    trades, notes = simulate(q, q["start"], q["split"], say)
    tries = note_try(q["strategy"], f"{fp}|{q['tf']}|{','.join(sorted(q['markets']))}")
    p = pack(trades, q["start"], q["split"])
    rid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    r = dict(id=rid, made=int(time.time()), fp=fp, q=q, notes=notes, design=p, tries=tries,
             verdict=verdict(p["score"], tries), unseen=None, checks={})
    save(r)
    return dict(result=rid)


def do_unseen(q, say, rid):
    r = load(rid)
    if r["unseen"]:
        return dict(result=rid)
    q = r["q"]
    trades, notes = simulate(q, q["split"], q["end"], say)
    with store.LOCK:
        all_ = store.read("ledger.json", {})
        x = all_.setdefault(q["strategy"], {"tries": [], "opened": []})
        before = [o for o in x["opened"] if o["end"] > q["split"]]
        x["opened"].append(dict(at=int(time.time()), fp=r["fp"], start=q["split"], end=q["end"], result=rid))
        store.write("ledger.json", all_)
    p, a = pack(trades, q["split"], q["end"]), r["design"]["score"]
    s = p["score"]
    if not s["n"]:
        text, ok = "It never traded in the unseen years, so there is nothing to judge.", False
    elif s["avg"] <= 0:
        text, ok = "Did not hold up. It lost money on prices it hadn't seen.", False
    elif a.get("avg", 0) <= 0:
        text, ok = "It made money here after losing on the design years, which looks like luck.", False
    elif s["avg"] < a["avg"] / 2:
        text, ok = "Weaker. It still made money, but less than half as much per trade as on the design years.", False
    else:
        text, ok = "Held up. It made a similar amount per trade on prices it hadn't seen.", True
    if s["n"] and s["n"] < 30:
        text += " With so few trades this says little."
    if before:
        ok = False
        text += " You had already looked at these years with this strategy, so they no longer count as unseen."
    p.update(text=text, ok=ok, opened=int(time.time()), notes=notes, repeat=len(before))
    r["unseen"] = p
    save(r)
    return dict(result=rid)


def do_luck(q, say, rid, runs=20):
    """The same exits, costs and number of trades, but entering at random."""
    r = load(rid)
    q, s = r["q"], r["design"]["score"]
    want = {m["k"]: m["n"] for m in r["design"]["markets"]}
    if not s["n"]:
        raise E.RuleError("There are no trades to compare.")
    spec = json.loads(json.dumps(q["spec"]))
    spec["exits"]["rules"], spec["exits"]["flip"] = [], False
    if not (spec["exits"]["target_r"] or spec["exits"]["trail_atr"] or spec["exits"]["max_bars"]):
        spec["exits"]["max_bars"] = max(1, int(np.median([(t[1] - t[0]) / E.TF[q["tf"]] for t in r["design"]["trades"]])))
    p, q2 = {}, dict(q, markets=[m for m in q["markets"] if want.get(m)])
    for m in q2["markets"]:
        p[m] = min(.5, want[m] / max((q["split"] - q["start"]) / E.TF[q["tf"]] * .7, 1))
    avg = []
    for i in range(runs):
        # random entries miss signals while a trade is open, so nudge the chance until the counts are close
        tr, _ = simulate(q2, q["start"], q["split"], lambda f, _t, i=i: say((i + f) / runs, f"Random entries, run {i + 1} of {runs}"), (p, i + 1), spec)
        if i < 3:
            for m in q2["markets"]:
                n = sum(t["m"] == m for t in tr)
                p[m] = min(.5, p[m] * min(4, max(.25, want[m] / max(n, 1))))
        if tr:
            avg.append(float(np.mean([t["r"] for t in tr])))
    beat = sum(a < s["avg"] for a in avg)
    r["checks"]["luck"] = dict(avg=avg, mine=s["avg"], beat=beat, runs=len(avg),
                               text=f"Your entries beat {beat} of {len(avg)} random versions with the same exits and costs."
                               + (" The entry is adding something." if beat >= .95 * len(avg) else " The entry isn't clearly better than a coin flip."))
    save(r)
    return dict(result=rid)


def do_nudge(q, say, rid):
    """Change each number a little. A real edge should not vanish."""
    r = load(rid)
    q = r["q"]
    spec, jobs = q["spec"], []

    def add(label, f):
        s = json.loads(json.dumps(spec))
        f(s)
        jobs.append((label, E.check(s)))
    for m, w in ((.8, "20% lower"), (1.25, "25% higher")):
        if spec["entry"]["type"] == "break":
            v = max(2, round(spec["entry"]["bars"] * m))
            add(f"Breakout length {v}", lambda s, v=v: s["entry"].update(bars=v))
        for k, nm in (("stop_atr", "Stop"), ("target_r", "Target"), ("trail_atr", "Trailing stop")):
            if spec["exits"][k]:
                v = round(spec["exits"][k] * m, 2)
                add(f"{nm} {v:g}", lambda s, k=k, v=v: s["exits"].update({k: v}))
        for i, c in enumerate(spec["rules"]):
            for sd in "ab":
                x = c[sd]
                if x.get("n", 0) > 2:
                    v = max(2, round(x["n"] * m))
                    add(f"{E.IND[x['ind']][0]} {v}", lambda s, i=i, sd=sd, v=v: s["rules"][i][sd].update(n=v))
    jobs = jobs[:16]
    out = []
    for i, (label, s) in enumerate(jobs):
        tr, _ = simulate(q, q["start"], q["split"], lambda f, _t, i=i: say((i + f) / len(jobs), f"Nudge {i + 1} of {len(jobs)}"), None, s)
        x = E.score(tr, q["start"], q["split"])
        out.append(dict(k=label, n=x["n"], avg=x.get("avg", 0), total=x.get("total", 0)))
    good = sum(o["avg"] > 0 for o in out)
    r["checks"]["nudge"] = dict(rows=out, text=f"{good} of {len(out)} nearby versions made money."
                                + (" The strategy itself loses, so small changes were never likely to rescue it." if r["design"]["score"].get("avg", 0) <= 0
                                   else " That's a good sign: the result doesn't hang on one exact number." if out and good >= .8 * len(out)
                                   else " The result depends on the exact numbers, which is a warning sign."))
    save(r)
    return dict(result=rid)


# ---------------------------------------------------------------- saved results
def _rid(rid):
    if not isinstance(rid, str) or not rid.replace("-", "").isalnum():
        raise E.RuleError("No such result.")
    return rid


def load(rid):
    r = store.read(f"results/{_rid(rid)}.json", None)
    if r is None:
        raise E.RuleError("That result no longer exists.")
    return r


def save(r):
    store.write(f"results/{r['id']}.json", r)
    with store.LOCK:
        ix = store.read("results.json", {})
        s, u = r["design"]["score"], r["unseen"]
        ix[r["id"]] = dict(id=r["id"], made=r["made"], name=r["q"]["spec"]["name"], strategy=r["q"]["strategy"], markets=r["q"]["markets"],
                           tf=r["q"]["tf"], start=r["q"]["start"], split=r["q"]["split"], end=r["q"]["end"], cost=r["q"]["cost"], tries=r["tries"],
                           ok=r["verdict"]["ok"], text=r["verdict"]["text"],
                           **{k: s.get(k) for k in ("n", "win", "avg", "total", "t", "sharpe", "pf", "dd")},
                           unseen=u and dict(ok=u["ok"], n=u["score"]["n"], avg=u["score"].get("avg"), total=u["score"].get("total")))
        store.write("results.json", ix)


def remove(rid):
    with store.LOCK:
        ix = store.read("results.json", {})
        ix.pop(_rid(rid), None)
        store.write("results.json", ix)
        f = store.path("results", rid + ".json")
        if f.exists():
            f.replace(store.path("trash", rid + ".json"))


# ---------------------------------------------------------------- background jobs
def start(label, fn, *args):
    jid = uuid.uuid4().hex[:12]
    j = JOBS[jid] = dict(id=jid, label=label, p=0.0, text="Waiting for the test before it", done=False, error=None, out=None, stop=False, at=time.time())
    for k in [k for k, v in JOBS.items() if v["done"] and time.time() - v["at"] > 3600]:
        JOBS.pop(k, None)

    def say(p, text):
        if j["stop"]:
            raise E.Cancelled()
        j.update(p=float(min(max(p, 0), 1)), text=text)

    def work():
        with ONE:
            try:
                say(0, "Starting")
                j["out"] = fn(*args[:1], say, *args[1:]) if args else fn(say)
            except E.Cancelled:
                j["error"] = "Stopped."
            except E.RuleError as e:
                j["error"] = str(e)
            except Exception as e:
                j["error"] = f"Something went wrong: {type(e).__name__}: {e}"
                with open(store.path("desk.log"), "a", encoding="utf-8") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc() + "\n")
            j.update(done=True, at=time.time())
    threading.Thread(target=work, daemon=True).start()
    return j
