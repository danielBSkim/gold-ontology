"""The Turtle bot with a 24-hour breakout instead of 55, on an MT5 DEMO account.

Everything else is live_turtle.py unchanged: 2 ATR stop, a unit added every 0.5 ATR up to 4,
4 ATR trailing stop, a target risk of 1% per unit (the broker's minimum size can risk more on a small
account), demo accounts only.

    Entry      Buy when the bid breaks above the highest high of the last 24 completed hourly
               candles; sell when it breaks below the lowest low.

It keeps its own trades, state and log, so it never touches the 55-hour bot's:
    results/live_turtle_state_24h_<market>.json
    results/live_turtle_24h_log.csv
It will not start while the 55-hour bot is running or still has open positions, or while another copy
of itself is running, because together they would double the risk. A dry run is always allowed.

Run (MT5 open, logged into your IC Markets DEMO account, Algo Trading on):
    py strategies/live_turtle_24h.py              Bitcoin, gold and Brent
    py strategies/live_turtle_24h.py gold btc     any mix of: btc, gold, brent, us100, silver
    py strategies/live_turtle_24h.py dry          show what it would do without placing orders

In the backtest (March 2021 to December 2026) this version made more than 55 hours, but it was not
shown to be better. This is a test, not financial advice.
"""
import json
import os
import subprocess
import sys

import live_turtle as lt

ENTRY_HOURS = 24
MAGIC = 2612224                              # tags this bot's positions (the 55-hour bot uses 2612206)
MARKETS = ("btc", "gold", "brent", "us100", "silver")

lt.LOG_FILE = lt.bt.RESULTS_DIR / "live_turtle_24h_log.csv"
lt.OLD_STATE_FILE = lt.bt.RESULTS_DIR / "live_turtle_state_24h_none.json"      # nothing to carry over


class Bot24(lt.Bot):
    def __init__(self, mt5, s, dry=False, now=None):
        super().__init__(mt5, s, dry, now)
        self.state_file = lt.bt.RESULTS_DIR / f"live_turtle_state_24h_{'dry_' if dry else ''}{s['market']}.json"

    def connect(self):
        super().connect()
        if self.dry:
            return
        old = [p for p in self.mt5.positions_get() or () if p.magic == lt.SETTINGS["magic"]]
        if old:
            self.mt5.shutdown()
            raise SystemExit(f"The 55-hour bot still has {len(old)} open position(s). Let them close first. Stopped.")


def running_bots():
    """Command lines of other Turtle bots running on this computer."""
    ask = ("Get-CimInstance Win32_Process -Filter \"Name LIKE 'py%'\" | "
           "Select-Object ProcessId, CommandLine | ConvertTo-Json -Compress")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True, timeout=60)
    if out.returncode or not out.stdout.strip():
        raise SystemExit("Could not check whether another Turtle bot is running. Stopped, to be safe.")
    found = json.loads(out.stdout)
    mine = {os.getpid(), os.getppid()}
    return [p["CommandLine"] for p in (found if isinstance(found, list) else [found])
            if p["ProcessId"] not in mine and "live_turtle" in (p["CommandLine"] or "")
            and "dry" not in p["CommandLine"].lower().split()]


def main(args, mt5=None):
    args = ["us100" if a in ("ustech", "ustec", "nasdaq", "nas100") else a for a in (x.lower() for x in args)]
    dry = "dry" in args
    unknown = [a for a in args if a != "dry" and a not in MARKETS]
    if unknown:
        raise SystemExit(f"Unknown: {', '.join(unknown)}. Choose from {', '.join(MARKETS)}, or 'dry'.")
    markets = [m for m in MARKETS if m in args] or ["btc", "gold", "brent"]
    if not dry and running_bots():
        raise SystemExit("Another Turtle bot is already running. Press Ctrl+C in its window first, "
                         "then run this again. Stopped.")
    if mt5 is None:
        import mt5_test as mt
        mt5 = mt.mt5
    print(f"TURTLE BOT, {ENTRY_HOURS}-HOUR BREAKOUT" + (" (dry run, no orders)" if dry else ""))
    s = dict(lt.SETTINGS, entry=ENTRY_HOURS, magic=MAGIC)
    return [Bot24(mt5, dict(s, market=m), dry=dry) for m in markets]


if __name__ == "__main__":
    lt.run(main(sys.argv[1:]))
