"""The live Turtle bot with a 24-hour breakout instead of 55. MT5 DEMO account only.

It runs the code in live_turtle.py and changes one rule:
    Entry      Buy when the bid breaks above the highest high of the last 24 completed hourly
               candles; sell when it breaks below the lowest low.
Everything else is the same: 20-hour ATR, 2 ATR stop, one more unit every 0.5 ATR up to 4,
4 ATR trailing stop, a target of 1% of equity risked per unit (more if the broker's minimum size
risks more, up to 10%), and the demo-account check.

It has its own tag (magic number), state files and log, so it never manages the 55-hour bot's
positions. Stop the 55-hour bot first: with both running, the account takes about twice the risk.

In the backtest 24 hours made more than 55 from March 2021, but not from 2024 on, so it is an
idea being tried, not a proven improvement.

Files (in results/, never uploaded):
    live_turtle_24h_state_<market>.json   what the bot needs to carry on after a restart
    live_turtle_24h_log.csv               every order, stop change and exit

Run (MT5 open, logged into your DEMO account, Algo Trading on). Ctrl+C stops it:
    py strategies/live_turtle_24h.py              Bitcoin, gold and Brent
    py strategies/live_turtle_24h.py gold btc     only the markets you name
    add 'dry' to see what it would do without placing orders
"""

import sys

import live_turtle as lt

MAGIC_55H = lt.SETTINGS["magic"]
SETTINGS = dict(lt.SETTINGS, entry=24, magic=2612224)
MARKETS = ("btc", "gold", "brent")

lt.LOG_FILE = lt.bt.RESULTS_DIR / "live_turtle_24h_log.csv"
lt.OLD_STATE_FILE = lt.bt.RESULTS_DIR / "live_turtle_24h_no_old_state.json"   # never exists: nothing to carry over


class Bot24(lt.Bot):
    def __init__(self, mt5, s, dry=False, now=None):
        super().__init__(mt5, s, dry, now)
        self.state_file = lt.bt.RESULTS_DIR / f"live_turtle_24h_state_{s['market']}.json"

    def connect(self):
        super().connect()
        other = [p for p in self.mt5.positions_get(symbol=self.symbol) or () if p.magic == MAGIC_55H]
        if other:
            print(f"  WARNING: the 55-hour bot still has {len(other)} open position(s) in {self.symbol}. This bot will "
                  "not manage them; they only keep their last stop-loss.")


def main(args):
    args = [a.lower() for a in args]
    unknown = [a for a in args if a not in MARKETS + ("dry",)]
    if unknown:
        raise SystemExit(f"Don't know: {', '.join(unknown)}. Use any of: {', '.join(MARKETS)}, dry.")
    markets = [m for m in MARKETS if m in args] or list(MARKETS)
    import mt5_test as mt
    print("TURTLE BOT, 24-HOUR BREAKOUT" + (" (dry run: no orders)" if "dry" in args else ""))
    lt.run([Bot24(mt.mt5, dict(SETTINGS, market=m), dry="dry" in args) for m in markets])


if __name__ == "__main__":
    main(sys.argv[1:])
