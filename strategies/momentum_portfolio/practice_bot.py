"""Practice bot for the 14 day-trading systems. IT CANNOT PLACE ORDERS: it reads prices from MetaTrader 5,
decides what it would trade, and writes that down. There is no order code in this file.

  py practice_bot.py --check          connect, test every market, show the trade size each system would need
  py practice_bot.py --replay 30      run the last 30 days through the bot now and list its trades
  py practice_bot.py                  run live in practice mode (Ctrl+C stops it; start it again any time)

  py forward_test.py                  the weekly scorecard (see FORWARD_TEST.md)

  --balance 10000                     the pretend account size, in your account's currency
"""
import argparse, csv, json, os, time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import MetaTrader5 as mt5
from systems import MARKETS, SYSTEMS, RISK_PER_NORMAL_DAY, Market

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = os.path.join(ROOT, 'data', 'momentum_portfolio')          # data/ is never uploaded to GitHub
NY, UK, HISTORY = ZoneInfo('America/New_York'), ZoneInfo('Europe/London'), 95000

def to_utc(server):      # the broker's clock is New York + 7 hours all year
    return int((datetime.fromtimestamp(int(server), timezone.utc).replace(tzinfo=None) - timedelta(hours=7)).replace(tzinfo=NY).timestamp())
def uk(utc): return datetime.fromtimestamp(utc, UK).strftime('%d %b %H:%M')
def stamp(utc): return datetime.fromtimestamp(utc, UK).strftime('%Y-%m-%d %H:%M')      # UK time, with the year
def rows(symbol, n):
    r = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 0, n)
    return [] if r is None else r

class Desk:
    """One market, its candles from MetaTrader and the trades the bot would have made."""
    def __init__(self, name, balance, tell):
        self.name, self.balance, self.tell = name, balance, tell; self.symbol = MARKETS[name]['symbol']
        if not mt5.symbol_select(self.symbol, True): raise RuntimeError(f'{self.symbol} is not available at this broker')
        self.info = mt5.symbol_info(self.symbol); self.live = False; self.opened = None; self.row = None
        self.market = Market(name, SYSTEMS, self.trade)
    def money(self, distance): return distance * self.info.trade_tick_value / self.info.trade_tick_size     # one lot, account currency
    def size(self, normal_day):
        want = self.balance * RISK_PER_NORMAL_DAY / self.money(normal_day); step = self.info.volume_step
        lots = round(int(want / step + 1e-9) * step, 4); return max(lots, self.info.volume_min), want
    def trade(self, event, s, p):
        if event == 'open':
            p['lots'], want = self.size(p['normal_day']); p['too_big'] = p['lots'] > want * 1.5
            q = mt5.symbol_info_tick(self.symbol) if self.live and time.time() - p['opened'] < 60 else None;     # no quote when catching up after a restart
            p['quote'] = (q.ask if p['side'] > 0 else q.bid) if q else None
        else: p['money'] = p['net'] * self.money(p['normal_day']) * p['lots']
        self.tell(event, s, p, self)
    def step(self, r):
        """r: one MetaTrader candle. The newest one is still forming, so only its opening price is used."""
        if self.opened is not None and r['time'] <= self.opened:
            if r['time'] == self.opened: self.row = r
            return
        if self.row is not None:
            x = self.row; self.market.close_candle(to_utc(x['time']), float(x['open']), float(x['high']), float(x['low']), float(x['close']), x['spread'] * self.info.point)
        self.market.open_candle(to_utc(r['time']), float(r['open']), r['spread'] * self.info.point); self.opened, self.row = r['time'], r
    def poll(self):
        n = 12 if self.opened is None else 12 + min(HISTORY, int(max(0, time.time() + 3 * 3600 - self.opened) // 300))
        for r in rows(self.symbol, n): self.step(r)

def connect():
    if not mt5.initialize(): raise SystemExit('MetaTrader 5 did not answer. Open it, log in, and try again.')
    a = mt5.account_info()
    if a is None: raise SystemExit('MetaTrader 5 is open but not logged in.')
    return a.currency

def save(desks):
    s = {d.name: dict(opened=int(d.opened), traded={k: str(v) for k, v in d.market.traded.items()}, pos=d.market.pos) for d in desks}
    t = os.path.join(OUT, 'state.json'); open(t + '.new', 'w').write(json.dumps(s, indent=1, default=float)); os.replace(t + '.new', t)

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--check', action='store_true'); a.add_argument('--replay', type=int, default=0); a.add_argument('--balance', type=float, default=10000)
    a = a.parse_args(); cur = connect(); os.makedirs(OUT, exist_ok=True); log = os.path.join(OUT, 'practice_trades.csv'); done = []
    def tell(event, s, p, d):
        when = p['opened'] if event == 'open' else p['closed']
        if not d.live and not (a.replay and p['opened'] >= time.time() - a.replay * 86400): return
        word = 'BUY ' if p['side'] > 0 else 'SELL'
        if event == 'open': print(f"{uk(when)}  {word} {d.symbol:7s} {s['name']}: {p['lots']:g} lots at {p['entry']:g}, stop {p['stop']:g}" + ('  (smallest size, bigger than planned)' if p['too_big'] else ''), flush=True)
        else:
            done.append(p['money']); print(f"{uk(when)}  close {d.symbol:6s} {s['name']}: {p['exit']:g} ({p['why']}), {p['money']:+.2f} {cur}. Total {sum(done):+.2f} from {len(done)} trades", flush=True)
            if d.live:
                new = not os.path.exists(log)
                with open(log, 'a', newline='') as f:
                    w = csv.writer(f); 
                    if new: w.writerow('system market side opened_uk closed_uk entry quote_at_entry exit why lots net_normal_days money'.split())
                    w.writerow([s['id'], d.symbol, word.strip(), stamp(p['opened']), stamp(p['closed']), p['entry'], p.get('quote'), p['exit'], p['why'], p['lots'], round(p['net'], 4), round(p['money'], 2)])
    print('PRACTICE MODE: this program has no code that can place an order.\nLoading about a year of prices for 11 markets, please wait...', flush=True)
    old = json.load(open(os.path.join(OUT, 'state.json'))) if os.path.exists(os.path.join(OUT, 'state.json')) and not (a.check or a.replay) else {}
    desks = []
    for name in MARKETS:
        d = Desk(name, a.balance, tell); h = rows(d.symbol, HISTORY); st = old.get(name); d.bars = len(h)
        if len(h) < 20000: print(f'  {d.symbol}: only {len(h)} candles, skipped'); continue
        fresh = st and h[0]['time'] < st['opened'] and time.time() - to_utc(st['opened']) < 5 * 86400
        for r in h:
            if fresh and not d.live and r['time'] > st['opened']:     # carry on from where the last run stopped
                d.market.pos = st['pos']; d.market.traded = {k: datetime.strptime(v, '%Y-%m-%d').date() for k, v in st['traded'].items()}; d.live = True
            d.step(r)
        if fresh and not d.live: d.market.pos = st['pos']; d.market.traded = {k: datetime.strptime(v, '%Y-%m-%d').date() for k, v in st['traded'].items()}
        if not fresh and not a.replay: d.market.pos = {}              # never join a trade halfway
        desks.append(d)
    if a.check:
        print(f"\n{'System':27s}{'Market':9s}{'Planned lots':>13s}{'Smallest':>10s}{'Loss at stop':>14s}   on a {a.balance:g} {cur} account")
        for s in SYSTEMS:
            d = next((x for x in desks if x.name == s['market']), None)
            if not d or not d.market.sigma: print(f"{s['name']:27s}no prices"); continue
            nd = d.market.sigma * float(d.row['open']); lots, want = d.size(nd); loss = d.money(nd) * lots * s['stop']; q = mt5.symbol_info_tick(d.symbol)
            print(f"{s['name']:27s}{d.symbol:9s}{want:13.3f}{d.info.volume_min:10g}{loss:14.2f}   {'OK' if lots <= want * 1.5 else 'TOO BIG: needs about %d' % round(a.balance * lots / want, -2)}   spread now {(q.ask - q.bid) / nd:.2%} of a normal day")
        return
    if a.replay: print(f'\n{len(done)} finished trades in {a.replay} days, {sum(done):+.2f} {cur} on a {a.balance:g} account. Practice only.'); return
    for d in desks: d.live = True
    print(f'Watching {len(desks)} markets. Trades go to {log}\nPress Ctrl+C to stop.', flush=True); beat, seen = 0, None
    try:
        while True:
            for d in desks: d.poll()
            now = [d.opened for d in desks]
            if now != seen: save(desks); seen = now
            if time.time() - beat > 1800: beat = time.time(); print(f"{uk(beat)}  running, {sum(len(d.market.pos) for d in desks)} practice trades open", flush=True)
            time.sleep(3)
    except KeyboardInterrupt: save(desks); print('Stopped. Open practice trades are saved and carry on when you start it again within five days.')

if __name__ == '__main__': main()
