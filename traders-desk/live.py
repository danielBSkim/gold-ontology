"""Reads live prices, open trades and bot state from MetaTrader 5.

READ ONLY. Every MetaTrader function this app may call is in READS below, and none of them can
place, change or close a trade.
"""
import csv
import hashlib
import json
import os
import subprocess
import threading
import time
from datetime import datetime, timedelta

import numpy as np

import engine as E
import store

READS = {"initialize", "last_error", "account_info", "terminal_info", "symbol_info", "symbol_info_tick", "symbol_select",
         "copy_rates_from_pos", "copy_rates_range", "positions_get", "history_deals_get"}
BOTS = {
    "t55": dict(name="Turtle, 55-hour", script="live_turtle.py", magic=2612206, bars=55, markets=["gold", "btc", "brent"],
                state="live_turtle_state_{}.json", log="live_turtle_log.csv"),
    "t24": dict(name="Turtle, 24-hour", script="live_turtle_24h.py", magic=2612224, bars=24, markets=["gold", "btc", "brent"],
                state="live_turtle_24h_state_{}.json", log="live_turtle_24h_log.csv"),
}
LOCK = threading.RLock()


class Reader:
    def __init__(self, mod):
        self._m = mod

    def __getattr__(self, k):
        if k in READS or k.startswith(("TIMEFRAME_", "ACCOUNT_", "POSITION_", "DEAL_")):
            v = getattr(self._m, k)
            if not callable(v):
                return v

            def call(*a, **kw):                    # one question at a time
                with LOCK:
                    return v(*a, **kw)
            return call
        raise PermissionError(f"The desk is read only, so it can't use {k}.")


_mt5, _checked, _why = None, 0.0, "Not connected yet."


def _run(cmd):
    flags = 0x08000000 if os.name == "nt" else 0   # no console window flashing up
    return subprocess.run(cmd, capture_output=True, text=True, timeout=20, creationflags=flags).stdout


def terminal_open():
    if os.name != "nt":
        return bool(os.environ.get("DESK_FAKE_MT5"))
    try:
        return "terminal64.exe" in _run(["tasklist", "/FI", "IMAGENAME eq terminal64.exe", "/NH"]).lower()
    except Exception:
        return False


def mt5():
    """The MetaTrader connection, or None. Never starts MetaTrader by itself."""
    global _mt5, _checked, _why
    with LOCK:
        if _mt5 is not None:
            try:
                if _mt5.terminal_info() is not None:
                    return _mt5
            except Exception:
                pass
            _mt5 = None
        if time.time() - _checked < 10:
            return None
        _checked = time.time()
        if not terminal_open():
            _why = "MetaTrader 5 isn't open. Open it and log in, and live prices will appear by themselves."
            return None
        try:
            import MetaTrader5 as mod
        except ImportError:
            _why = "The MetaTrader5 package is missing. Run install.ps1 again."
            return None
        r = Reader(mod)
        if not r.initialize():
            _why = f"MetaTrader 5 is open but didn't answer ({r.last_error()[1]})."
            return None
        if r.account_info() is None:
            _why = "MetaTrader 5 is open but not logged in."
            return None
        _mt5 = r
        return r


def why():
    return _why


_symbols = {}


def symbol(m, key):
    if key not in _symbols:
        for n in store.markets()[key]["names"]:
            if m.symbol_info(n) is not None:
                m.symbol_select(n, True)
                _symbols[key] = n
                break
        else:
            return None
    return _symbols[key]


def rates(m, sym, tf, start, count):
    with LOCK:
        r = m.copy_rates_from_pos(sym, getattr(m, "TIMEFRAME_" + tf), start, count)
    return r


def to_bars(r, point):
    return E.Bars(r["time"], r["open"], r["high"], r["low"], r["close"], r["spread"] * point)


_live = {"at": 0, "v": None}


def snapshot():
    """Prices, distance to each bot's breakout levels, and open trades."""
    with LOCK:
        if time.time() - _live["at"] < 1.5:
            return _live["v"]
        v = _snapshot()
        _live.update(at=time.time(), v=v)
        return v


def _snapshot():
    m = mt5()
    out = {"ok": bool(m), "why": None if m else _why, "at": int(time.time()), "markets": {}, "positions": [], "account": None}
    if not m:
        return out
    acc = m.account_info()
    if acc:
        demo = acc.trade_mode == m.ACCOUNT_TRADE_MODE_DEMO
        out["account"] = dict(demo=demo, equity=acc.equity, balance=acc.balance, profit=acc.profit, currency=acc.currency)
    names = {}
    for key, mk in store.markets().items():
        sym = symbol(m, key)
        if not sym:
            continue
        names[sym] = key
        tick, info = m.symbol_info_tick(sym), m.symbol_info(sym)
        day, hr = rates(m, sym, "D1", 0, 2), rates(m, sym, "H1", 0, 400)
        if tick is None or day is None or hr is None or len(day) < 2 or len(hr) < 60:
            continue
        b = to_bars(hr, info.point)
        done = b.cut(0, len(b) - 1)
        lv = {k: dict(high=float(done.h[-v["bars"]:].max()), low=float(done.l[-v["bars"]:].min())) for k, v in BOTS.items()}
        out["markets"][key] = dict(bid=tick.bid, ask=tick.ask, time=int(tick.time), prev=float(day["close"][0]),
                                   high=float(day["high"][1]), low=float(day["low"][1]), atr=float(E.atr(done, 20)[-1]),
                                   levels=lv, spark=[round(float(x), 6) for x in b.c[-72:]])
    magics = {v["magic"]: k for k, v in BOTS.items()}
    for p in m.positions_get() or []:
        out["positions"].append(dict(market=names.get(p.symbol, p.symbol), d=1 if p.type == m.POSITION_TYPE_BUY else -1,
                                     volume=p.volume, open=p.price_open, now=p.price_current, sl=p.sl, tp=p.tp,
                                     profit=p.profit + p.swap, time=int(p.time), bot=magics.get(p.magic)))
    return out


# ---------------------------------------------------------------- the bots
_procs = {"at": 0, "v": None}


def running():
    """Which bot programs are running on this computer. None when it can't tell."""
    if time.time() - _procs["at"] < 45:
        return _procs["v"]
    v = None
    if os.name == "nt":
        try:
            txt = _run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process -Filter \"Name like 'py%'\" | ForEach-Object { "
                        "\"$($_.ProcessId)|$($_.ParentProcessId)|$($_.CommandLine)\" }"])
            v = find_bots(txt)
        except Exception:
            v = None
    _procs.update(at=time.time(), v=v)
    return v


def find_bots(txt):
    """Reads lines of "process id|parent id|command". `py` starts a second process for the same
    program, so a match whose parent also matches is not another copy."""
    rows = [x.strip().split("|", 2) for x in txt.splitlines() if x.count("|") >= 2]
    v = {}
    for k, b in BOTS.items():
        mine = {r[0]: r for r in rows if b["script"] in r[2]}
        hit = [r[2] for r in mine.values() if r[1] not in mine]
        if not hit and any(not r[2].strip() for r in rows):
            v[k] = None                            # a program hides its command, so it could be the bot
            continue
        v[k] = dict(copies=len(hit), dry=any(" dry" in x for x in hit),
                    markets=[w for w in (hit[0].split(b["script"])[1].replace('"', " ").split() if hit else []) if w.isalnum()])
    return v


def bots():
    res = store.REPO / "results"
    run, out = running(), []
    for k, b in BOTS.items():
        states = {}
        for mk in b["markets"]:
            f = res / b["state"].format(mk)
            if k == "t24" and not f.exists():
                f = next(iter(sorted(res.glob(f"*24h*{mk}*.json"))), f)
            try:
                s = json.loads(f.read_text())
                states[mk] = dict(dir=s.get("dir", 0), units=len(s.get("units") or []), sl=s.get("sl"), at=int(f.stat().st_mtime))
            except Exception:
                pass
        log = []
        try:
            with open(res / b["log"], newline="") as fh:
                log = list(csv.DictReader(fh))[-200:][::-1]
        except OSError:
            pass
        out.append(dict(id=k, name=b["name"], bars=b["bars"], script=b["script"], run=run and run[k], states=states,
                        log=[{q: r.get(q, "") for q in ("time", "symbol", "event", "side", "volume", "price", "stop", "note", "dry")} for r in log],
                        closed=closed(b["magic"])))
    return out


def closed(magic):
    """Finished trades of one bot, from the account history: money made after all fees."""
    m = mt5()
    if not m:
        return []
    with LOCK:
        deals = m.history_deals_get(datetime.now() - timedelta(days=365), datetime.now() + timedelta(days=2)) or []
    pos = {}
    for x in deals:
        p = pos.setdefault(x.position_id, dict(magic=0, symbol=x.symbol, profit=0, out=0, open=0, d=0))
        p["profit"] += x.profit + x.swap + x.commission + getattr(x, "fee", 0)
        if x.entry == m.DEAL_ENTRY_IN:
            p.update(magic=x.magic, open=int(x.time), d=1 if x.type == m.DEAL_TYPE_BUY else -1)
        else:
            p["out"] = int(x.time)
    return sorted((p for p in pos.values() if p["magic"] == magic and p["out"]), key=lambda p: -p["out"])[:300]


# ---------------------------------------------------------------- money made each day
_cal = {"at": 0, "v": None}
DEPOSITS = (2, 3, 5, 6)                            # MetaTrader's codes for balance, credit, correction and bonus entries


def calendar():
    """Every deal on the account since it opened, for the profit calendar. Days are the broker's days, as in MetaTrader.
    The last copy is kept in data/, so the calendar still opens when MetaTrader is closed."""
    with LOCK:
        if _cal["v"] and time.time() - _cal["at"] < 15:
            return _cal["v"]
        kept, m = store.read("calendar.json", {}), mt5()
        acc = m and m.account_info()
        deals = acc and m.history_deals_get(datetime(2010, 1, 1), datetime.now() + timedelta(days=2))
        if not acc or deals is None:
            v = kept.get(kept.get("last"))
            return dict(v, ok=False, why=_why if not acc else "MetaTrader didn't send the account history.") if v else dict(ok=False, why=_why, rows=[], money=[])
        names = {n: k for k, mk in store.markets().items() for n in mk["names"]}
        bots, pos, rows, money = {v["magic"]: k for k, v in BOTS.items()}, {}, [], []
        for x in sorted(deals, key=lambda x: (x.time, x.entry)):
            total = x.profit + x.swap + x.commission + getattr(x, "fee", 0)
            if x.type in DEPOSITS:
                money.append([int(x.time), round(total, 2)])
                continue
            trade = x.type in (0, 1)
            if trade and x.entry == m.DEAL_ENTRY_IN:
                pos.setdefault(x.position_id, dict(bot=bots.get(x.magic, ""), d=1 if x.type == m.DEAL_TYPE_BUY else -1))
            p = pos.get(x.position_id, {})
            # kind: 1 = closed a trade, 0 = opened one (only its fee counts), 2 = another charge
            rows.append([int(x.time), names.get(x.symbol, x.symbol), p.get("d", 0), x.volume, round(total, 2), p.get("bot", ""),
                         2 if not trade else 0 if x.entry == m.DEAL_ENTRY_IN else 1])
        now = max([v["time"] for v in snapshot()["markets"].values()] or [int(time.time()) + 7200])
        v = dict(ok=True, why=None, at=int(time.time()), now=int(now), demo=acc.trade_mode == m.ACCOUNT_TRADE_MODE_DEMO, currency=acc.currency,
                 balance=acc.balance, open=acc.profit, rows=rows, money=money)
        key = hashlib.sha256(f"{getattr(acc, 'login', '')}|{getattr(acc, 'server', '')}".encode()).hexdigest()[:12]
        if kept.get("last") != key or kept.get(key, {}).get("rows") != rows or kept[key].get("money") != money:
            store.write("calendar.json", dict(kept, **{key: v, "last": key}))
        _cal.update(at=time.time(), v=v)
        return v


# ---------------------------------------------------------------- price history
def update(keys, say):
    """Bring stored prices up to date: the project's own minute file first, then MetaTrader."""
    m = mt5()
    done, mk = [], store.markets()
    for i, key in enumerate(keys):
        nm = mk[key]["name"]
        say(i / len(keys), f"{nm}: reading what is already here")
        b = store.bars(key, "M1")
        if b is None:
            b = store.from_pickle(key)
            if b is not None:
                store.save_bars(key, "M1", b)
        sym = m and symbol(m, key)
        if not sym:
            done.append(f"{nm}: " + ("minute candles copied from the project. " if b is not None else "no prices. ")
                        + ("MetaTrader has no such market." if m else _why))
            continue
        info = m.symbol_info(sym)
        all_info = store.read("market_info.json", {})
        all_info[key] = dict(symbol=sym, digits=min(info.digits, 5), point=info.point, contract=info.trade_contract_size,
                             swap_mode=info.swap_mode, swap_long=info.swap_long, swap_short=info.swap_short,
                             triple_day=info.swap_rollover3days, read=int(time.time()))
        if key not in store.MARKETS:               # a market you added: forex and metals pay commission
            sp = rates(m, sym, "H1", 0, 2000)
            sp = sp["spread"][sp["spread"] > 0] if sp is not None else []
            all_info[key]["min_spread"] = float(np.median(sp) * info.point) if len(sp) else info.point
            if info.trade_contract_size >= 100000:
                all_info[key]["commission"] = 7 / info.trade_contract_size
        store.write("market_info.json", all_info)
        for tf, most in (("D1", 10000), ("H1", 100000), ("M1", 3000000)):
            say((i + .3) / len(keys), f"{nm}: downloading {dict(D1='daily', H1='hourly', M1='minute')[tf]} candles")
            old = store.bars(key, tf)
            want = most
            if old is not None and len(old):       # only what is missing, plus a little overlap
                want = min(most, max(int((time.time() + 4 * 3600 - old.t[-1]) / E.TF[tf]) + 50, 50))
            r = None
            while want >= 50:
                r = rates(m, sym, tf, 0, want)
                if r is not None and len(r):
                    break
                want //= 2
            if r is None or len(r) < 2:
                continue
            new = store.clean(to_bars(r[:-1], info.point), E.TF[tf])     # leave out the unfinished candle
            if old is not None and len(new) and new.t[0] > old.t[-1] + 5 * E.DAY:
                done.append(f"{nm}: MetaTrader couldn't fill the gap in {tf} candles, so the old ones were kept.")
                continue
            store.save_bars(key, tf, store.merge(old, new))
        c = store.read("coverage.json", {}).get(key, {}).get("M1") or store.read("coverage.json", {}).get(key, {}).get("H1")
        if c:
            done.append(f"{nm}: {c[2]:,} candles from {np.datetime64(c[0], 's').astype('datetime64[D]')} "
                        f"to {np.datetime64(c[1], 's').astype('datetime64[D]')}")
    return done
