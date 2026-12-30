"""Forward test of the 14 systems, with the rules and the pass marks locked in advance. IT CANNOT PLACE ORDERS.

  py forward_test.py --begin      start the test today (once; it can't be moved afterwards)
  py forward_test.py              the scorecard: run it once a week with MetaTrader open
  py forward_test.py --try 30     show the scorecard for the last 30 days without starting anything

Each run reads prices from MetaTrader 5 and puts every candle since the start through the same code as the practice
bot, so days when the laptop was off still count. It then checks the trades the practice bot wrote down against them.
Run it at least every 8 weeks, or MetaTrader's price history gets too short to fill the gap.
"""
import argparse, csv, hashlib, json, math, os, time
from datetime import date, datetime, timedelta, timezone
import practice_bot as bot
from systems import MARKETS, SYSTEMS, RISK_PER_NORMAL_DAY

RULES = {
    'measure': 'daily profit of all 14 systems together after costs, 0.41% of the account per normal day',
    'behaviour_check_days': 60,     # about 3 months: does the live bot match the rebuilt trades?
    'match_needed': .95,            # share of the live bot's trades that must match
    'entry_slip_allowed': .02,      # normal days: how much worse live entries may be than the costs already charged
    'early_check_days': 250,        # about 1 year: fail early if t is this low
    'early_fail_t': -1.0,
    'max_drop': 15.0,               # % of the account: fail at any time
    'decide_days': 500,             # about 2 years
    'pass_t': 1.65,                 # pass needs a profit and this t; no profit is a fail; in between, wait for the last look
    'last_look_days': 750,          # about 3 years: same pass mark, and anything less is a fail
    'locked_on': '2026-12-30',
}
EXPECTED = 'cada45c47442'
HERE = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.join(bot.ROOT, 'results', 'momentum_portfolio', 'forward_test')    # no prices in here, safe for GitHub
START, REPORT = os.path.join(PUBLIC, 'start.json'), os.path.join(PUBLIC, 'scorecard.txt')
TRADES = os.path.join(bot.OUT, 'forward_trades.csv')                                # prices inside: never uploaded
COLS = 'system day opened closed side why entry exit normal_day gross cost net R'.split()

def fingerprint():
    """Changes if a rule, a market, a cost, a size or a pass mark changes, or if the trading code itself is edited."""
    code = open(os.path.join(HERE, 'systems.py'), encoding='utf-8').read().replace('\r\n', '\n')
    return hashlib.sha256((json.dumps(RULES, sort_keys=True) + code).encode()).hexdigest()[:12]

def rebuild(begin):
    """Every trade since `begin` (UTC seconds) that the systems would have made, and the last finished day."""
    out, last, short = [], None, []
    for name in MARKETS:
        def tell(event, s, p, d):
            if event == 'close' and p['opened'] >= begin:
                if p['warm']: out.append(dict(p, system=s['id'], R=p['net'] / s['stop']))
                else: short.append(d.symbol)
            elif event == 'open': p['warm'] = len(d.market.sigmas) >= 249      # a full year of past days is known
        d = bot.Desk(name, 10000, tell); h = bot.rows(d.symbol, bot.HISTORY)
        if len(h) < 20000: raise SystemExit(f'{d.symbol}: MetaTrader gave only {len(h)} candles. Open its chart, wait a minute and try again.')
        for r in h: d.step(r)
        if name == 'eurusd': last = d.market.day
    return out, last, sorted(set(short))

def merge(trades, save):
    """Trades already saved stay as they were first recorded; new ones are added."""
    old = {}
    if save and os.path.exists(TRADES):
        for t in csv.DictReader(open(TRADES, newline='')):
            old[(t['system'], int(t['opened']))] = {k: (t[k] if k in ('system', 'day', 'why') else int(t[k]) if k in ('opened', 'closed', 'side') else float(t[k])) for k in COLS}
    for t in trades: old.setdefault((t['system'], int(t['opened'])), {k: t[k] for k in COLS})
    rows = sorted(old.values(), key=lambda t: t['opened'])
    if save:
        with open(TRADES + '.new', 'w', newline='') as f: w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
        os.replace(TRADES + '.new', TRADES)
    return rows

def weekday(d): return d + timedelta(days=(7 - d.weekday()) % 7 if d.weekday() > 4 else 0)      # weekend Bitcoin counts on Monday

def score(trades, first, last):
    """Daily results in % of the account for every weekday from the first day to the last finished one."""
    days = {}; d = weekday(first)
    while d < last: days[d] = 0.; d = weekday(d + timedelta(days=1))
    kept = [t for t in trades if weekday(date.fromisoformat(t['day'])) in days]
    for t in kept: days[weekday(date.fromisoformat(t['day']))] += t['net'] * RISK_PER_NORMAL_DAY * 100
    x = list(days.values()); n = len(x); run = top = drop = 0.
    for v in x: run += v; top = max(top, run); drop = max(drop, top - run)
    t = t_of(x) if n > 1 else 0.
    return dict(days=n, daily=x, trades=kept, total=run, t=t, sharpe=t * math.sqrt(252 / n) if n else 0., drop=drop)

def t_of(x):
    m = sum(x) / len(x); sd = math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1)); return m / sd * math.sqrt(len(x)) if sd else 0.

def verdict(x):
    """Walks through the daily results in order, so the answer is fixed on the day it is reached and can't drift later."""
    R = RULES; run = top = 0.
    for i, v in enumerate(x, 1):
        run += v; top = max(top, run)
        if top - run > R['max_drop']: return f"FAIL on day {i}: the account fell {top - run:.1f}% from its best point (limit {R['max_drop']:g}%)."
        if i == R['early_check_days'] and t_of(x[:i]) <= R['early_fail_t']: return f"FAIL on day {i}: t was {t_of(x[:i]):+.2f} (limit {R['early_fail_t']:g})."
        if i in (R['decide_days'], R['last_look_days']):
            t = t_of(x[:i])
            if run > 0 and t >= R['pass_t']: return f"PASS on day {i}: {run:+.1f}% after costs with t {t:+.2f}."
            if run <= 0: return f"FAIL on day {i}: no profit after costs."
            if i == R['last_look_days']: return f"FAIL on day {i}: a profit, but t {t:+.2f} is still under {R['pass_t']}, so luck can't be ruled out."
    n = len(x); goal = R['decide_days'] if n < R['decide_days'] else R['last_look_days']
    return f"NOT DECIDED YET: day {n} of {goal}. Carry on without changing anything."

def live_check(trades, begin):
    """The practice bot's own trades against the rebuilt ones."""
    f = os.path.join(bot.OUT, 'practice_trades.csv')
    if not os.path.exists(f): return ["The practice bot hasn't written any trades yet."], None
    known = {(t['system'], bot.stamp(t['opened'])): t for t in trades}; first = bot.stamp(begin); newest = max([t['closed'] for t in trades], default=begin)
    live = [r for r in csv.DictReader(open(f, newline='')) if r['opened_uk'] >= first and r['closed_uk'] <= bot.stamp(newest)]
    if not live: return ["The practice bot has no finished trades in this period yet."], None
    ok = 0; slip = []; odd = []
    for r in live:
        t = known.get((r['system'], r['opened_uk']))
        if t and t['why'] == r['why'] and abs(t['net'] - float(r['net_normal_days'])) < .05: ok += 1
        else: odd.append(f"  differs: {r['system']} opened {r['opened_uk']}")
        if t and r['quote_at_entry']: slip.append(t['side'] * (float(r['quote_at_entry']) - t['entry']) / t['normal_day'] - t['cost'] / 2)
    share = ok / len(live); out = [f"Live bot: {ok} of {len(live)} trades match the rebuilt ones ({share:.0%}, needs {RULES['match_needed']:.0%})."] + odd[:5]
    if slip:
        m = sum(slip) / len(slip); out.append(f"Live entry prices were {abs(m):.3f} normal days {'worse' if m > 0 else 'better'} than the test assumes (limit {RULES['entry_slip_allowed']:g} worse).")
        return out, share >= RULES['match_needed'] and m <= RULES['entry_slip_allowed']
    return out, share >= RULES['match_needed']

def report(begin, first, trial=False):
    trades, last, short = rebuild(begin); trades = merge(trades, not trial); s = score(trades, first, last); k = s['trades']; L = []; say = L.append
    say(f"MOMENTUM PORTFOLIO FORWARD TEST{' (TRIAL RUN, NOT THE REAL TEST)' if trial else ''}, {datetime.now():%d %b %Y %H:%M}")
    say(f"Rules locked on {RULES['locked_on']}, fingerprint {fingerprint()}" + ('' if fingerprint() == EXPECTED else '   WARNING: THE RULES OR CODE HAVE CHANGED. This is not the locked test.'))
    say(f"First day {first:%d %b %Y}. Finished weekdays so far: {s['days']}."); say(''); say(verdict(s['daily'])); say('')
    if k:
        win = [t['net'] for t in k if t['net'] > 0]; lose = [-t['net'] for t in k if t['net'] <= 0]; avg = lambda v: sum(v) / len(v) if v else 0; rr = avg(win) / avg(lose) if lose and win else 0
        months = s['days'] / 21; say(f"{'':34s}{'Forward':>10s}{'2024-26 backtest':>19s}")
        for a, b, c in [('Trades', f"{len(k)}", ''), ('Trades a month', f"{len(k) / months:.0f}", '95'), ('Win rate', f"{len(win) / len(k):.0%}", '41%'), ('Reward to risk', f"{rr:.2f}", '1.72'),
                        ('Profit factor', f"{sum(win) / sum(lose):.2f}" if lose else '-', '1.19'), ('Average trade', f"{avg([t['R'] for t in k]):+.2f}R", '+0.10R'), ('Total result', f"{s['total']:+.1f}%", ''),
                        ('On a 10,000 account', f"{s['total'] * 100:+,.0f}", ''), ('Average a month', f"{s['total'] / months:+.1f}%", '+1.5%'), ('Biggest drop', f"{s['drop']:.1f}%", '8.2%'), ('t (luck score)', f"{s['t']:+.2f}", '2.8'), ('Sharpe ratio', f"{s['sharpe']:.2f}", '1.61')]: say(f"{a:34s}{b:>10s}{c:>19s}")
        say(''); say(f"{'System':30s}{'Trades':>7s}{'Won':>6s}{'Total':>9s}")
        for q in SYSTEMS: v = [t for t in k if t['system'] == q['id']]; say(f"{q['name']:30s}{len(v):7d}{(sum(t['net'] > 0 for t in v) / len(v) if v else 0):6.0%}{sum(t['R'] for t in v):+8.1f}R")
    else: say('No finished trades yet.')
    say(''); lines, good = live_check(trades, begin); L += lines
    if s['days'] >= RULES['behaviour_check_days'] and good is not None: say('Behaviour check: ' + ('PASSED' if good else 'FAILED. Look at this before trusting the live bot.'))
    if short: say('GAP: some trades were skipped because MetaTrader had under a year of earlier prices: ' + ', '.join(short))
    print('\n'.join(L)); return '\n'.join(L) + '\n'

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--begin', action='store_true'); a.add_argument('--try', dest='trial', type=int, default=0); a = a.parse_args(); os.makedirs(bot.OUT, exist_ok=True)
    today = datetime.fromtimestamp(time.time(), timezone.utc).date()
    if a.trial: bot.connect(); f = today - timedelta(days=a.trial); report(int(datetime(f.year, f.month, f.day, tzinfo=timezone.utc).timestamp()) - 7200, f, True); return
    if a.begin:
        if os.path.exists(START): raise SystemExit(f"The test already started on {json.load(open(START))['first_day']}. It can't be moved.")
        if fingerprint() != EXPECTED: raise SystemExit('The rules or code have changed since they were locked, so the test was not started.')
        os.makedirs(PUBLIC, exist_ok=True); f = weekday(today + timedelta(days=1)); json.dump(dict(first_day=str(f), started_on=str(today), fingerprint=fingerprint(), rules=RULES), open(START, 'w'), indent=1)
        print(f'The forward test starts with trading day {f:%A %d %B %Y}. Fingerprint {fingerprint()}.\nNow start the practice bot and leave it running. Run "py forward_test.py" once a week.'); return
    if not os.path.exists(START): raise SystemExit('The forward test has not started. Use --begin to start it, or --try 30 for a trial.')
    s = json.load(open(START)); f = date.fromisoformat(s['first_day']); bot.connect()
    if s['fingerprint'] != fingerprint(): print('WARNING: the rules or code have changed since this test began.\n')
    text = report(int(datetime(f.year, f.month, f.day, tzinfo=timezone.utc).timestamp()) - 7200, f); open(REPORT, 'w', encoding='utf-8').write(text); print(f'\nSaved to {REPORT}')

if __name__ == '__main__': main()
