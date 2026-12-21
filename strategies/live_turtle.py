"""Runs the Test 6 Turtle rules on an MT5 DEMO account (Bitcoin by default).

DEMO ONLY. The script checks the account type and stops if it is not a demo account.
It places real orders on that demo account (paper money), so MT5's "Algo Trading" button must be
on. You start and stop it yourself; Ctrl+C stops it. Positions keep their stop-loss at the broker,
so they stay protected while the script is off, and the script picks them up again when restarted.

The rules (the same as the locked forward test, turtle_forward.py):
    Candles    1-hour, broker server time. ATR = the Turtles' N (20-hour, Wilder smoothing) of
               completed candles.
    Entry      Buy when the bid breaks above the highest high of the last 55 completed hourly
               candles; sell when it breaks below the lowest low. Only a fresh break while the
               script is running counts (it never chases a move that already happened).
    Adding     One more unit each time the bid moves another 0.5 ATR in favour, up to 4 units.
    Stop       2 ATR from the newest unit, or a trailing stop 4 ATR behind the best price since
               the entry (updated at each hourly close), whichever is closer. The level is kept
               as the stop-loss of every unit at the broker. No take profit.
    Size       Each unit risks `risk_per_unit` of the account equity at its 2 ATR stop
               (set per market; default 1%). A full 4-unit position stopped out loses about
               2.5 times one unit's risk (each add moves the stop closer). Rounded down to the
               symbol's volume step. If that is below the broker's minimum volume, the script
               trades the minimum instead (`use_min_lot`), as long as the minimum risks no more
               than `max_risk_per_unit` for that market (default 10%); otherwise it refuses.
               Every order's actual risk is written in the log.

Files (in results/):
    live_turtle_state_<market>.json   what the script needs to carry on after a restart
    live_turtle_log.csv      every order, stop change and exit, with prices

Run (MT5 open, logged into your IC Markets DEMO account, Algo Trading on):
    py strategies/live_turtle.py              Bitcoin only
    py strategies/live_turtle.py all          Bitcoin, gold, Brent and the Nasdaq 100 (USTEC)
    py strategies/live_turtle.py btc ustech   any mix of: btc, gold, brent, ustech (or us100), silver
    add 'dry' to see what it would do without placing orders

This is a test of execution, not financial advice.
"""

import csv
import json
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

import backtest as bt
import turtle as tu

SETTINGS = {
    "market": "btc",
    "entry": 55,
    "atr": 20,
    "stop_atr": 2.0,
    "add_every_atr": 0.5,
    "max_units": 4,
    "trail_atr": 4.0,
    # risk per unit, of equity at the 2 ATR stop, for each market
    "risk_per_unit": {"btc": 0.01, "gold": 0.01, "brent": 0.01, "us100": 0.01, "silver": 0.01},
    # if that size is below the broker's minimum, trade the minimum volume instead...
    "use_min_lot": True,
    # ...unless the minimum would risk more than this (a safety ceiling, per unit)
    "max_risk_per_unit": {"btc": 0.10, "gold": 0.10, "brent": 0.10, "us100": 0.10, "silver": 0.10},
    "poll_seconds": 1.0,
    "deviation_points": 500,     # allowed slippage for market orders
    "magic": 2612206,            # tags this script's positions
    "status_every_seconds": 60,
}

LOG_FILE = bt.RESULTS_DIR / "live_turtle_log.csv"          # one log for all markets (has a symbol column)
OLD_STATE_FILE = bt.RESULTS_DIR / "live_turtle_state.json"  # name used by the first Bitcoin-only version


class Bot:
    def __init__(self, mt5, s, dry=False, now=None):
        self.mt5, self.s, self.dry = mt5, s, dry
        self.now = now or datetime.now
        self.symbol = None
        self.info = None
        self.st = None
        self.prev_bid = None
        self.hour = None
        self.levels = None
        self.last_status = 0.0
        self.last_risk = 0.0
        self.state_file = bt.RESULTS_DIR / f"live_turtle_state_{s['market']}.json"

    # ------------------------------------------------------------------ setup
    def connect(self):
        mt5 = self.mt5
        if not mt5.initialize():
            raise SystemExit(f"Could not connect to MetaTrader 5 (error {mt5.last_error()}). Open MT5 and log in.")
        acc = mt5.account_info()
        if acc is None:
            raise SystemExit("MT5 is open but not logged in.")
        if acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            mt5.shutdown()
            raise SystemExit("This is NOT a demo account. live_turtle.py only trades demo accounts. Stopped.")
        term = mt5.terminal_info()
        if not self.dry and term is not None and not term.trade_allowed:
            mt5.shutdown()
            raise SystemExit("Algo Trading is off in MT5. Click the 'Algo Trading' button in the toolbar, then run again.")
        names = tu.sc.CANDIDATES.get(self.s["market"], [])
        if self.s["market"] == "gold":
            names = ["XAUUSD", "XAUUSD.a", "GOLD"]
        for name in names:
            if mt5.symbol_info(name) is not None:
                self.symbol = name
                break
        if self.symbol is None:
            raise SystemExit(f"Couldn't find {self.s['market']} in MT5 (tried {', '.join(names)}).")
        mt5.symbol_select(self.symbol, True)
        self.info = mt5.symbol_info(self.symbol)
        print(f"Connected: {acc.server}, DEMO account {acc.login}, equity {acc.equity:,.2f} {acc.currency}")
        print(f"Symbol {self.symbol}: contract {self.info.trade_contract_size:g}, volume step {self.info.volume_step:g}, "
              f"min {self.info.volume_min:g}" + ("   (DRY RUN: no orders)" if self.dry else ""))
        self.load_state()
        lv = self.compute_levels()
        if lv and lv["atr"] > 0:
            vol = self.volume_for(lv["atr"])
            if vol:
                print(f"  Size now: {vol:g} lots per unit, risking {self.last_risk:.2%} of equity at the 2 ATR stop "
                      f"(target {self.per_market('risk_per_unit'):.1%})")

    # ------------------------------------------------------------------ data
    def candles(self, n=400):
        r = self.mt5.copy_rates_from_pos(self.symbol, self.mt5.TIMEFRAME_H1, 0, n)
        if r is None or len(r) < max(self.s["entry"], self.s["atr"]) + 2:
            return None
        df = pd.DataFrame(r)
        df.index = pd.to_datetime(df["time"], unit="s")
        return df.iloc[:-1]                      # the last candle is still forming

    def compute_levels(self):
        df = self.candles()
        if df is None:
            return None
        n = tu.turtle_n(df, self.s["atr"]).iloc[-1]
        hi = df["high"].iloc[-self.s["entry"]:].max()
        lo = df["low"].iloc[-self.s["entry"]:].min()
        return dict(atr=float(n), high=float(hi), low=float(lo), last_high=float(df["high"].iloc[-1]),
                    last_low=float(df["low"].iloc[-1]), candle=df.index[-1], df=df)

    # ------------------------------------------------------------------ state
    def save_state(self):
        bt.RESULTS_DIR.mkdir(exist_ok=True)
        self.state_file.write_text(json.dumps(self.st, indent=1, default=str))

    def load_state(self):
        mine = self.my_positions()
        if not self.state_file.exists() and self.s["market"] == "btc" and OLD_STATE_FILE.exists():
            self.state_file.write_text(OLD_STATE_FILE.read_text())          # carry over the first version's file
        st = json.loads(self.state_file.read_text()) if self.state_file.exists() else None
        if st and st.get("symbol") != self.symbol:
            st = None
        if not mine:
            if st and st.get("units"):
                self.log("closed while the script was off", note=f"{len(st['units'])} unit(s)")
            self.st = self.flat_state()
        elif st and st.get("units"):
            tickets = {p.ticket for p in mine}
            st["units"] = [u for u in st["units"] if u["ticket"] in tickets]
            self.st = st
            print(f"Picked up the open position: {len(st['units'])} unit(s), {'long' if st['dir'] == 1 else 'short'}")
        else:                                    # positions but no state: rebuild it
            d = 1 if mine[0].type == self.mt5.POSITION_TYPE_BUY else -1
            lv = self.compute_levels()
            units = sorted(({"ticket": p.ticket, "price": p.price_open, "volume": p.volume} for p in mine),
                           key=lambda u: d * u["price"])
            self.st = dict(symbol=self.symbol, dir=d, atr0=lv["atr"], units=units,
                           best=max(u["price"] for u in units) if d == 1 else min(u["price"] for u in units),
                           trail=None, sl=None)
            print("Found this script's positions without a state file; rebuilt it from MT5 (ATR = current ATR).")
        self.save_state()

    def flat_state(self):
        return dict(symbol=self.symbol, dir=0, atr0=None, units=[], best=None, trail=None, sl=None)

    def my_positions(self):
        ps = self.mt5.positions_get(symbol=self.symbol) or ()
        return [p for p in ps if p.magic == self.s["magic"]]

    # ------------------------------------------------------------------ log
    def log(self, event, ticket="", side="", volume="", price="", sl="", note=""):
        bt.RESULTS_DIR.mkdir(exist_ok=True)
        new = not LOG_FILE.exists()
        with open(LOG_FILE, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "symbol", "event", "ticket", "side", "volume", "price", "stop", "note", "dry"])
            w.writerow([f"{self.now():%Y-%m-%d %H:%M:%S}", self.symbol, event, ticket, side, volume,
                        price, sl, note, self.dry])
        print(f"{self.now():%H:%M:%S}  {event} {side} {volume} {price} {('stop ' + str(sl)) if sl != '' else ''} {note}")

    # ------------------------------------------------------------------ orders
    def filling(self):
        fm = getattr(self.info, "filling_mode", 0)
        if fm & 1:
            return self.mt5.ORDER_FILLING_FOK
        if fm & 2:
            return self.mt5.ORDER_FILLING_IOC
        return self.mt5.ORDER_FILLING_RETURN

    def per_market(self, key):
        v = self.s[key]
        return v.get(self.s["market"], 0.01) if isinstance(v, dict) else v

    def volume_for(self, atr):
        """Lots for one unit, and the share of equity it risks at the 2 ATR stop."""
        acc = self.mt5.account_info()
        per_price_per_lot = self.info.trade_tick_value / self.info.trade_tick_size
        per_lot = self.s["stop_atr"] * atr * per_price_per_lot          # loss of 1.00 lot at the stop
        target = self.per_market("risk_per_unit")
        step = self.info.volume_step
        vol = min(np.floor(target * acc.equity / per_lot / step) * step, self.info.volume_max)
        if vol < self.info.volume_min:
            min_risk = self.info.volume_min * per_lot / acc.equity
            cap = self.per_market("max_risk_per_unit")
            if not self.s.get("use_min_lot", True) or min_risk > cap:
                self.log("trade refused", note=f"minimum {self.info.volume_min:g} lots would risk {min_risk:.1%} of equity "
                                                f"(target {target:.1%}, ceiling {cap:.0%})")
                return None
            vol = self.info.volume_min
        vol = round(float(vol), 8)
        self.last_risk = vol * per_lot / acc.equity
        return vol

    def market_order(self, d, volume, sl, comment):
        tick = self.mt5.symbol_info_tick(self.symbol)
        price = tick.ask if d == 1 else tick.bid
        if self.dry:
            self.log("would open" if comment == "entry" else "would add", side="buy" if d == 1 else "sell",
                     volume=volume, price=price, sl=round(sl, self.info.digits), note=f"risks {self.last_risk:.2%} of equity")
            return dict(ticket=-int(time.time() * 1000) % 10**9, price=price)
        req = dict(action=self.mt5.TRADE_ACTION_DEAL, symbol=self.symbol, volume=volume,
                   type=self.mt5.ORDER_TYPE_BUY if d == 1 else self.mt5.ORDER_TYPE_SELL, price=price,
                   sl=round(sl, self.info.digits), tp=0.0, deviation=self.s["deviation_points"],
                   magic=self.s["magic"], comment=f"turtle {comment}", type_time=self.mt5.ORDER_TIME_GTC,
                   type_filling=self.filling())
        r = self.mt5.order_send(req)
        if r is None or r.retcode != self.mt5.TRADE_RETCODE_DONE:
            self.log("order failed", side="buy" if d == 1 else "sell", volume=volume, price=price,
                     note=f"retcode {getattr(r, 'retcode', None)} {getattr(r, 'comment', '')} {self.mt5.last_error()}")
            return None
        ticket = r.order
        for p in self.my_positions():           # the position ticket (on netting-free accounts = order ticket)
            if p.identifier == r.order or p.ticket == r.order:
                ticket = p.ticket
        self.log("opened" if comment == "entry" else "added", ticket=ticket, side="buy" if d == 1 else "sell",
                 volume=volume, price=r.price, sl=round(sl, self.info.digits), note=f"risks {self.last_risk:.2%} of equity")
        return dict(ticket=ticket, price=r.price)

    def set_stop(self, level):
        """Move the stop-loss of every unit to `level` (bid terms; shorts get the spread added,
        because a short's stop triggers on the ask)."""
        tick = self.mt5.symbol_info_tick(self.symbol)
        d = self.st["dir"]
        sl = level if d == 1 else level + (tick.ask - tick.bid)
        sl = round(sl, self.info.digits)
        if self.st.get("sl") is not None and abs(sl - self.st["sl"]) < self.info.point / 2:
            return
        for u in self.st["units"]:
            if self.dry:
                continue
            r = self.mt5.order_send(dict(action=self.mt5.TRADE_ACTION_SLTP, symbol=self.symbol,
                                         position=u["ticket"], sl=sl, tp=0.0))
            if r is None or r.retcode != self.mt5.TRADE_RETCODE_DONE:
                self.log("stop change failed", ticket=u["ticket"], sl=sl,
                         note=f"retcode {getattr(r, 'retcode', None)} {getattr(r, 'comment', '')}")
        self.st["sl"] = sl
        self.log("stop moved" if not self.dry else "would move stop", sl=sl, note=f"{len(self.st['units'])} unit(s)")
        self.save_state()

    def close_all(self, why):
        tick = self.mt5.symbol_info_tick(self.symbol)
        for p in self.my_positions():
            d = 1 if p.type == self.mt5.POSITION_TYPE_BUY else -1
            if self.dry:
                continue
            req = dict(action=self.mt5.TRADE_ACTION_DEAL, symbol=self.symbol, volume=p.volume, position=p.ticket,
                       type=self.mt5.ORDER_TYPE_SELL if d == 1 else self.mt5.ORDER_TYPE_BUY,
                       price=tick.bid if d == 1 else tick.ask, deviation=self.s["deviation_points"],
                       magic=self.s["magic"], comment="turtle exit", type_time=self.mt5.ORDER_TIME_GTC,
                       type_filling=self.filling())
            r = self.mt5.order_send(req)
            if r is None or r.retcode != self.mt5.TRADE_RETCODE_DONE:
                self.log("close failed", ticket=p.ticket, note=f"retcode {getattr(r, 'retcode', None)}")
        self.log("closed all" if not self.dry else "would close all", price=tick.bid, note=why)
        self.st = self.flat_state()
        self.save_state()

    # ------------------------------------------------------------------ rules
    def level(self):
        """The exit level in bid terms: 2 ATR from the newest unit, or the trailing stop."""
        d, a = self.st["dir"], self.st["atr0"]
        newest = self.st["units"][-1]["trigger"] if "trigger" in self.st["units"][-1] else self.st["units"][-1]["price"]
        stop = newest - d * self.s["stop_atr"] * a
        tr = self.st.get("trail")
        if tr is None:
            return stop
        return max(stop, tr) if d == 1 else min(stop, tr)

    def on_new_hour(self, bid):
        self.levels = self.compute_levels()
        if self.levels is None:
            return
        if self.st["dir"] != 0 and self.st["units"]:
            d = self.st["dir"]
            lv = self.levels
            # every candle completed since the last update (more than one after a sleep or restart)
            df = lv["df"]
            upto = self.st.get("best_upto")
            new = df[df.index > pd.Timestamp(upto)] if upto else df.iloc[-1:]
            if len(new):
                ext = new["high"].max() if d == 1 else new["low"].min()
                self.st["best"] = max(self.st["best"], ext) if d == 1 else min(self.st["best"], ext)
            self.st["best_upto"] = str(lv["candle"])
            self.st["trail"] = self.st["best"] - d * self.s["trail_atr"] * self.st["atr0"]
            lvl = self.level()
            if d * bid <= d * lvl:               # the close is already past the new stop
                self.close_all("trailing stop passed at the hourly close")
                return
            self.set_stop(lvl)
        self.save_state()

    def sync_closed(self):
        """Units the broker closed (stop hit) disappear from MT5; drop them from the state."""
        if self.dry or self.st["dir"] == 0:
            return
        tickets = {p.ticket for p in self.my_positions()}
        gone = [u for u in self.st["units"] if u["ticket"] not in tickets]
        if gone:
            for u in gone:
                self.log("stopped out", ticket=u["ticket"], note="closed by the broker stop-loss")
            self.st["units"] = [u for u in self.st["units"] if u["ticket"] in tickets]
            if not self.st["units"]:
                self.st = self.flat_state()
            self.save_state()

    def step(self):
        tick = self.mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return
        bid = tick.bid
        hour = int(tick.time // 3600)
        if self.hour is None or hour != self.hour:
            self.hour = hour
            self.on_new_hour(bid)
        self.sync_closed()
        lv = self.levels
        if lv is None or not lv["atr"] > 0:
            self.prev_bid = bid
            return
        st = self.st
        if st["dir"] == 0 and self.prev_bid is not None:
            d = 1 if self.prev_bid <= lv["high"] < bid else (-1 if self.prev_bid >= lv["low"] > bid else 0)
            if d:
                atr = lv["atr"]
                vol = self.volume_for(atr)
                trig = lv["high"] if d == 1 else lv["low"]
                if vol:
                    sl_bid = bid - d * self.s["stop_atr"] * atr
                    sl = sl_bid if d == 1 else sl_bid + (tick.ask - tick.bid)
                    r = self.market_order(d, vol, sl, "entry")
                    if r:
                        forming = pd.to_datetime(tick.time, unit="s").floor("h")
                        self.st = dict(symbol=self.symbol, dir=d, atr0=atr, best=bid, trail=None, sl=round(sl, self.info.digits),
                                       best_upto=str(forming),
                                       units=[dict(ticket=r["ticket"], price=r["price"], trigger=bid, volume=vol)])
                        self.save_state()
        elif st["dir"] != 0 and st["units"]:
            d = st["dir"]
            st["best"] = max(st["best"], bid) if d == 1 else min(st["best"], bid)
            nxt = st["units"][-1]["trigger"] + d * self.s["add_every_atr"] * st["atr0"]
            if len(st["units"]) < self.s["max_units"] and d * bid >= d * nxt:
                vol = self.volume_for(st["atr0"])
                if vol:
                    new_stop = bid - d * self.s["stop_atr"] * st["atr0"]
                    tr = st.get("trail")
                    lvl = new_stop if tr is None else (max(new_stop, tr) if d == 1 else min(new_stop, tr))
                    sl = lvl if d == 1 else lvl + (tick.ask - tick.bid)
                    r = self.market_order(d, vol, sl, f"add {len(st['units'])}")
                    if r:
                        st["units"].append(dict(ticket=r["ticket"], price=r["price"], trigger=bid, volume=vol))
                        st["sl"] = None
                        self.set_stop(self.level())
            if self.dry and st["units"]:         # in a dry run nobody else closes the position
                lvl = self.level()
                if d * bid <= d * lvl:
                    self.log("would be stopped out", price=bid, note=f"level {lvl:.2f}")
                    self.st = self.flat_state()
                    self.save_state()
        self.prev_bid = bid
        if time.time() - self.last_status >= self.s["status_every_seconds"]:
            self.last_status = time.time()
            if self.st["dir"] == 0:
                print(f"{self.now():%H:%M:%S}  {self.symbol} bid {bid:,.2f} | flat | buy above {lv['high']:,.2f}, "
                      f"sell below {lv['low']:,.2f} | ATR {lv['atr']:,.2f}")
            else:
                print(f"{self.now():%H:%M:%S}  {self.symbol} bid {bid:,.2f} | {'long' if self.st['dir'] == 1 else 'short'} "
                      f"{len(self.st['units'])} unit(s) | stop {self.level():,.2f}")


def run(bots, iterations=None, sleep=time.sleep):
    """Run one bot per market in a single loop (one MT5 connection)."""
    if isinstance(bots, Bot):
        bots = [bots]
    for b in bots:
        b.connect()
    print("Running " + ", ".join(b.symbol for b in bots) + ". Press Ctrl+C to stop "
          "(positions keep their stop-loss at the broker).")
    print("Gold, Brent and the Nasdaq only trade on weekdays; while a market is shut the bot just waits.")
    i = 0
    try:
        while iterations is None or i < iterations:
            for b in bots:
                try:
                    b.step()
                except Exception as e:                       # one market's problem must not stop the others
                    b.log("error", note=f"{type(e).__name__}: {e}")
            i += 1
            sleep(bots[0].s["poll_seconds"])
    except KeyboardInterrupt:
        print("\nStopped by you. Open positions (if any) keep their broker stop-loss.")
    finally:
        for b in bots:
            b.save_state()
        bots[0].mt5.shutdown()


if __name__ == "__main__":
    args = [a.lower() for a in sys.argv[1:]]
    args = ["us100" if a in ("ustech", "ustec", "nasdaq", "nas100") else a for a in args]
    markets = [m for m in ("btc", "gold", "brent", "us100", "silver") if m in args]
    if "all" in args:
        markets = ["btc", "gold", "brent", "us100"]
    markets = markets or ["btc"]
    import mt5_test as mt
    run([Bot(mt.mt5, dict(SETTINGS, market=m), dry="dry" in args) for m in markets])
