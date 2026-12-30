"""The 14 day-trading systems, written once and used by both the practice bot and the replay test.

Every system joins a move that has already started, holds one position at most, takes one trade a day,
and is flat before its session ends. All distances are in "normal days": the standard deviation of the
last 20 daily changes, known before the day starts.

The market is fed one 5-minute candle at a time through Market.step(). Nothing in here can see a later candle.
"""
from collections import deque
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import math
import numpy as np

NY, BERLIN = 'America/New_York', 'Europe/Berlin'

# name: broker symbol, clock, hours added so the trading day starts at 00:00, fewest candles in a full day,
#       trading window (first candle, last candle, flat) in 5-minute steps, cost floor and extra cost (round trip), cost unit
MARKETS = {
    'nasdaq':  dict(symbol='USTEC',  clock=NY, shift=7, full=60, window=(198, 264, 276), cost=(1.0, .5, 'price')),
    'sp500':   dict(symbol='US500',  clock=NY, shift=7, full=60, window=(198, 264, 276), cost=(.4, .2, 'price')),
    'dow':     dict(symbol='US30',   clock=NY, shift=7, full=60, window=(198, 264, 276), cost=(1.5, 1.0, 'price')),
    'dax':     dict(symbol='DE40',   clock=BERLIN, shift=1, full=60, window=(120, 210, 222), cost=(1.0, .5, 'price')),
    'gold':    dict(symbol='XAUUSD', clock=NY, shift=7, full=60, window=(120, 228, 240), cost=(.05, .10, 'price')),
    'bitcoin': dict(symbol='BTCUSD', clock=NY, shift=7, full=200, window=(198, 264, 276), cost=(12.0, 1e-4, 'mixed'), weekends=True),
    'eurusd':  dict(symbol='EURUSD', clock=NY, shift=7, full=60, window=(120, 228, 240), cost=(.2e-4, .8e-4, 'share')),
    'usdjpy':  dict(symbol='USDJPY', clock=NY, shift=7, full=60, window=(120, 228, 240), cost=(.2e-4, .8e-4, 'share')),
    'gbpusd':  dict(symbol='GBPUSD', clock=NY, shift=7, full=60, window=(120, 228, 240), cost=(.2e-4, .8e-4, 'share')),
    'eurjpy':  dict(symbol='EURJPY', clock=NY, shift=7, full=60, window=(120, 228, 240), cost=(.5e-4, .8e-4, 'share')),
    'gbpjpy':  dict(symbol='GBPJPY', clock=NY, shift=7, full=60, window=(120, 228, 240), cost=(.5e-4, .8e-4, 'share')),
}

# id, plain name, market, candle in minutes, signal, filter, only the first two hours?, stop, trailing stop (normal days)
SYSTEMS = [
    dict(id='nasdaq_stretch',   name='Nasdaq stretch',            market='nasdaq',  tf=15, signal='stretch',     filter='trend', early=False, stop=.4, trail=0),
    dict(id='nasdaq_big',       name='Nasdaq big candle',         market='nasdaq',  tf=60, signal='big_candle',  filter=None,    early=True,  stop=.4, trail=0),
    dict(id='sp500_stretch',    name='S&P 500 stretch',           market='sp500',   tf=60, signal='stretch',     filter='trend', early=False, stop=.4, trail=0),
    dict(id='dow_breakout',     name='Dow breakout',              market='dow',     tf=15, signal='breakout',    filter='calm',  early=True,  stop=.6, trail=.5),
    dict(id='dax_band',         name='DAX band ride',             market='dax',     tf=30, signal='band_ride',   filter='trend', early=True,  stop=.4, trail=0),
    dict(id='dax_four',         name='DAX four in a row',         market='dax',     tf=5,  signal='four_in_row', filter=None,    early=False, stop=.4, trail=0),
    dict(id='gold_stretch',     name='Gold stretch',              market='gold',    tf=15, signal='stretch',     filter='calm',  early=False, stop=.4, trail=0),
    dict(id='bitcoin_stretch',  name='Bitcoin stretch',           market='bitcoin', tf=15, signal='stretch',     filter='calm',  early=False, stop=.4, trail=0),
    dict(id='eurusd_four',      name='Euro-dollar four in a row', market='eurusd',  tf=30, signal='four_in_row', filter='quiet', early=True,  stop=.4, trail=0),
    dict(id='usdjpy_big',       name='Dollar-yen big candle',     market='usdjpy',  tf=30, signal='big_candle',  filter='calm',  early=False, stop=.4, trail=0),
    dict(id='usdjpy_stretch',   name='Dollar-yen stretch',        market='usdjpy',  tf=30, signal='stretch',     filter='calm',  early=False, stop=.4, trail=0),
    dict(id='gbpusd_range',     name='Pound-dollar opening range', market='gbpusd', tf=5,  signal='open_range',  filter='quiet', early=False, stop=.4, trail=0),
    dict(id='eurjpy_big',       name='Euro-yen big candle',       market='eurjpy',  tf=60, signal='big_candle',  filter='quiet', early=False, stop=.4, trail=0),
    dict(id='gbpjpy_big',       name='Pound-yen big candle',      market='gbpjpy',  tf=30, signal='big_candle',  filter='quiet', early=True,  stop=.4, trail=0),
]
RISK_PER_NORMAL_DAY = .0041      # share of the account won or lost when price moves one normal day (about 10% swings a year for all 14)


def round_trip_cost(market, spread, price):
    """Spread (never under the floor) plus commission and slippage, as a share of price."""
    floor, extra, unit = MARKETS[market]['cost']
    if unit == 'price':
        return (max(spread, floor) + extra) / price
    if unit == 'share':
        return max(spread / price, floor) + extra
    return max(spread, floor) / price + extra


class Bars:
    """Candles of one size, built from 5-minute candles. Keeps the last 40."""
    def __init__(self, minutes):
        self.step = minutes // 5
        self.done = deque(maxlen=40)     # (open, high, low, close, day)
        self.cur, self.key = None, None

    def add(self, day, slot, o, h, l, c):
        key = (day, slot // self.step)
        if key != self.key:
            self.key, self.cur = key, [o, h, l, c]
        else:
            self.cur[1] = max(self.cur[1], h); self.cur[2] = min(self.cur[2], l); self.cur[3] = c

    def close(self):
        self.done.append((*self.cur, self.key[0]))


class Market:
    def __init__(self, name, systems, on_trade=None):
        self.name, self.cfg = name, MARKETS[name]
        self.tz = ZoneInfo(self.cfg['clock'])
        self.systems = [s for s in systems if s['market'] == name]
        self.bars = {s['tf']: Bars(s['tf']) for s in self.systems}
        self.days = deque(maxlen=330)    # finished days: (log close, log range)
        self.sigmas = deque(maxlen=250)  # normal-day size of each day, today's included
        self.pos, self.traded = {}, {}
        self.day = None
        self.last = None                 # last finished 5-minute candle: (time, day, slot, o, h, l, c, spread)
        self.on_trade = on_trade or (lambda event, system, data: None)
        self.sigma = self.trend = self.calm = self.quiet = None

    def clock(self, utc):
        """UTC seconds -> (trading day, 5-minute step in that day) on the market's own clock."""
        loc = datetime.fromtimestamp(utc, timezone.utc).astimezone(self.tz).replace(tzinfo=None) + timedelta(hours=self.cfg['shift'])
        return loc.date(), (loc.hour * 60 + loc.minute) // 5

    # ---- once a day -------------------------------------------------------------------------------------------
    def end_day(self):
        full = self.n >= self.cfg['full'] and (self.cfg.get('weekends') or self.day.weekday() < 5)
        if full:
            self.days.append((math.log(self.last[6]), math.log(self.hi / self.lo)))
            if self.sigma:
                self.sigmas.append(self.sigma)

    def start_day(self, day, o):
        self.day, self.n, self.hi, self.lo = day, 0, -math.inf, math.inf
        self.tp_sum = {tf: [0., 0] for tf in self.bars}     # for the day's average price
        self.range_hi, self.range_lo = -math.inf, math.inf  # opening range
        c = np.array([d[0] for d in self.days]); self.sigma = self.trend = None; self.calm = self.quiet = False
        if len(c) < 21:
            return
        r = np.clip(np.diff(c[-21:]), -.2, .2); self.sigma = float(r.std(ddof=1))
        self.trend = float(np.sign(c[-1] - c[-20:].mean()))
        past = list(self.sigmas)[-249:] + [self.sigma]
        self.calm = len(past) >= 60 and self.sigma / np.median(past) < .9
        rg = [d[1] for d in self.days][-60:]
        self.quiet = len(rg) >= 30 and rg[-1] / np.median(rg) < .8

    # ---- signals: +1 buy, -1 sell, 0 nothing. Only finished candles are used ----------------------------------
    def signal(self, s):
        b = list(self.bars[s['tf']].done); o, h, l, c, _ = b[-1]; kind = s['signal']
        if kind == 'stretch':                       # far from the day's average price
            total, n = self.tp_sum[s['tf']]; z = (c - total / n) / (self.sigma * c)
            return 1 if z > .4 else -1 if z < -.4 else 0
        if kind == 'big_candle':                    # 2.5 times the usual size, and mostly body
            if len(b) < 21: return 0
            usual = sum(x[1] - x[2] for x in b[-21:-1]) / 20
            return int(np.sign(c - o)) if h - l > 2.5 * usual and abs(c - o) > .6 * (h - l) else 0
        if kind == 'breakout':                      # beyond the last 24 candles
            if len(b) < 25: return 0
            return 1 if c > max(x[1] for x in b[-25:-1]) else -1 if c < min(x[2] for x in b[-25:-1]) else 0
        if kind == 'band_ride':                     # first close outside the Bollinger band (20, 2)
            if len(b) < 21: return 0
            def side(k):
                x = np.array([y[3] for y in b[len(b) - 20 - k:len(b) - k]]); m, d = x.mean(), x.std(ddof=1)
                return 1 if x[-1] > m + 2 * d else -1 if x[-1] < m - 2 * d else 0
            now = side(0); return now if now and side(1) != now else 0
        if kind == 'four_in_row':
            if len(b) < 4: return 0
            return 1 if all(x[3] > x[0] for x in b[-4:]) else -1 if all(x[3] < x[0] for x in b[-4:]) else 0
        if kind == 'open_range':                    # outside the first 30 minutes of the session
            if self.last[2] < self.cfg['window'][0] + 6 or self.range_hi == -math.inf: return 0
            return 1 if c > self.range_hi else -1 if c < self.range_lo else 0

    def allowed(self, s, side):
        f = s['filter']
        return f is None or (f == 'trend' and self.trend == side) or (f == 'calm' and self.calm) or (f == 'quiet' and self.quiet)

    # ---- one 5-minute step ------------------------------------------------------------------------------------
    def open_candle(self, utc, price, spread=0.):
        """A new candle has just opened at this price. Act on everything known up to now."""
        day, slot = self.clock(utc); events = []
        if self.last and day != self.day:
            for sid in list(self.pos): self.exit(sid, self.last[0], self.last[6], self.last[7], 'end of day')
            for b in self.bars.values(): b.close()
            self.end_day()
        if day != self.day:
            self.start_day(day, price); return
        flat = self.cfg['window'][2]
        for sid, p in list(self.pos.items()):
            if slot >= flat: self.exit(sid, utc, price, spread, 'time')
        done = {tf: self.last is not None and (day, slot // b.step) != b.key for tf, b in self.bars.items()}
        for tf, b in self.bars.items():
            if done[tf]:
                b.close(); x = b.cur; t = self.tp_sum[tf]; t[0] += (x[0] * 0 + x[1] + x[2] + x[3]) / 3; t[1] += 1
        first, last, _ = self.cfg['window']; k = self.last[2] if self.last else -1
        for s in self.systems:
            if not done[s['tf']] or self.traded.get(s['id']) == day or not self.sigma or slot >= flat: continue
            if not first <= k < (first + 24 if s['early'] else last): continue
            side = self.signal(s)
            if side and self.allowed(s, side):
                self.traded[s['id']] = day; d = self.sigma * price
                p = dict(side=side, entry=price, opened=utc, day=str(day), normal_day=d, sigma=self.sigma, stop=price - side * s['stop'] * d, best=price, spread_in=spread)
                self.pos[s['id']] = p; self.on_trade('open', s, p)

    def close_candle(self, utc, o, h, l, c, spread=0.):
        """That candle has finished. Check stops, then store it."""
        day, slot = self.clock(utc)
        for s in self.systems:
            p = self.pos.get(s['id'])
            if not p: continue
            side = p['side']; hit = l <= p['stop'] if side > 0 else h >= p['stop']
            if hit:
                px = p['stop'] if p['opened'] == utc else (min(o, p['stop']) if side > 0 else max(o, p['stop']))
                self.exit(s['id'], utc, px, spread, 'stop'); continue
            if s['trail']:
                p['best'] = max(p['best'], h) if side > 0 else min(p['best'], l)
                t = p['best'] - side * s['trail'] * p['normal_day']; p['stop'] = max(p['stop'], t) if side > 0 else min(p['stop'], t)
        for b in self.bars.values(): b.add(day, slot, o, h, l, c)
        a = self.cfg['window'][0]
        if a <= slot < a + 6: self.range_hi, self.range_lo = max(self.range_hi, h), min(self.range_lo, l)
        self.n += 1; self.hi, self.lo = max(self.hi, h), min(self.lo, l); self.last = (utc, day, slot, o, h, l, c, spread)

    def exit(self, sid, utc, price, spread, why):
        p = self.pos.pop(sid); s = next(x for x in self.systems if x['id'] == sid)
        gross = p['side'] * (price - p['entry']) / p['normal_day']
        cost = (round_trip_cost(self.name, p['spread_in'], p['entry']) + round_trip_cost(self.name, spread, price)) / 2 / p['sigma']
        self.on_trade('close', s, dict(p, exit=price, closed=utc, why=why, gross=gross, cost=cost, net=gross - cost))
