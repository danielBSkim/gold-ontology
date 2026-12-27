"""The profit calendar, against a small made-up account. Run: python tests/test_calendar.py"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

os.environ["DESK_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import live  # noqa: E402

DAY = 86400
T0 = 20000 * DAY


def deal(pos, t, entry, profit=0.0, type=0, magic=0, swap=0.0, commission=0.0, symbol="XAUUSD"):
    return NS(position_id=pos, time=T0 + t, entry=entry, profit=profit, type=type, magic=magic, swap=swap, commission=commission, fee=0.0, symbol=symbol, volume=0.01)


class Fake:
    DEAL_ENTRY_IN, DEAL_TYPE_BUY, ACCOUNT_TRADE_MODE_DEMO = 0, 0, 0
    login = 1
    deals = [deal(0, 5, 0, 1000.0, type=2),                                       # a deposit, not profit
             deal(1, 100, 0, magic=2612206, commission=-0.5),                     # the bot buys on day 0
             deal(1, DAY + 10, 1, 20.0, type=1, swap=-1.0, commission=-0.5),      # and closes on day 1, closed by hand
             deal(2, DAY - 20, 0, type=1),                                        # a sell, opened and closed around midnight
             deal(2, DAY - 1, 1, -4.0, type=0),
             deal(0, 3 * DAY, 0, -2.0, type=4),                                   # a charge
             deal(0, 4 * DAY, 0, -300.0, type=2)]                                 # a withdrawal

    def account_info(self):
        return NS(login=self.login, server="x", trade_mode=0, currency="GBP", balance=712.0, profit=1.5)

    def history_deals_get(self, a, b):
        return self.deals


fake, on = Fake(), [True]
live.mt5 = lambda: fake if on[0] else None
live.snapshot = lambda: {"markets": {"gold": {"time": T0 + 4 * DAY}}}


def read():
    live._cal.update(at=0, v=None)
    return live.calendar()


def day(v, d):
    return round(sum(r[4] for r in v["rows"] if (r[0] - T0) // DAY == d), 2)


v = read()
assert [day(v, d) for d in range(5)] == [-4.5, 18.5, 0, -2.0, 0], "daily totals"
assert [m[1] for m in v["money"]] == [1000.0, -300.0], "deposits are kept apart"
assert round(sum(r[4] for r in v["rows"]) + sum(m[1] for m in v["money"]), 2) == v["balance"], "adds up to the balance"
closed = [r for r in v["rows"] if r[6] == 1]
assert [(r[1], r[2], r[5]) for r in closed] == [("gold", -1, ""), ("gold", 1, "t55")], "side and bot come from the opening deal"
on[0] = False
w = read()
assert not w["ok"] and w["rows"] == [list(r) for r in v["rows"]], "the last copy shows when MetaTrader is closed"
on[0], fake.login, fake.deals = True, 2, []
assert read()["rows"] == [], "another account never shows the first one's days"
saved = (Path(os.environ["DESK_DATA"]) / "calendar.json").read_text()
assert "login" not in saved
print("calendar: all ok")
