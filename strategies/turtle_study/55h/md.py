import re,glob,os,shutil
from PIL import Image
s=open(glob.glob('/tmp/claude-tool-results/*/*yud1d0*.md')[0]).read()
al={'Running total of results by market, 2023 to 2026': 'results-growth', 'Number of trades by size of result': 'results-spread', 'A normal winning gold trade, July 2024': 'trade-01-anatomy', 'Gold trade that lost 1R': 'trade-02-one-unit-loss', 'Bitcoin trade that lost 2.6R with four units': 'trade-03-four-unit-loss', 'Brent trade that was up about 9R and closed at a small loss': 'trade-04-gave-it-back', 'Gold trade that lost 9.6R on a weekend gap': 'trade-05-worst-loss', "Gold's best trade, a sell in March 2026": 'trade-06-best-gold', "Bitcoin's best trade, a buy in January 2023": 'trade-07-best-bitcoin', "Brent's best trade, a buy in March 2026": 'trade-08-best-brent'}
def im(m):
    a=m.group(1); return f'![{a}](images/{al[a]}.png)'
s,n=re.subn(r'\*Image: (.+?)\*',im,s); assert n==10,n
s=s.replace('Dec 23, 2026 · @Danky\n','23 December 2026. Part of [Test 6](../../../README.md).\n')
s=s.replace('None was placed with money. ','None was placed with money. The charts show moves in R instead of prices, because the broker\'s price data is not published here. ')
s=s.replace('Gold made most of the profit and Bitcoin made the rest. Brent lost money, nearly all of it in 2024.','Gold made most of the profit and Bitcoin made the rest. Brent lost money because of a very bad 2024.')
assert 'very bad 2024' in s
i=s.index('## Every trade on the price chart');j=s.index('## Patterns worth studying');k=s.index('## The full trade list')
ev='''## Every trade on the price chart

There is one picture for each market and year, with one panel a quarter: [gold](#gold-trades), [Bitcoin](#bitcoin-trades) and [Brent](#brent-trades). Blue lines are wins and orange lines are losses, drawn from entry to exit.

The pattern is the same in all three. Small orange losses bunch up while price moves sideways, and long blue wins appear when it starts to run.

'''
tail='''## How this was made

The trades come from the simulator in [`turtle.py`](../../../strategies/turtle.py), with its 55-hour entry and a 4 ATR trailing stop. Times are broker server time.

'''
for m,N in(('gold','Gold'),('btc','Bitcoin'),('brent','Brent')):
    tail+=f'## {N} trades\n\n'+''.join(f'### {N}, {y}\n\n![{N} trades in {y}, by quarter](images/{m}-{y}.png)\n\n' for y in range(2023,2027))
s=s[:i]+ev+s[j:k]+tail
o='repo/turtle_55h_trades';shutil.rmtree('repo',ignore_errors=True);os.makedirs(o+'/images')
open(o+'/README.md','w',newline='\n').write(s.rstrip()+'\n')
for f in glob.glob('git/*.png'): Image.open(f).convert('RGB').quantize(128,dither=0).save(o+'/images/'+os.path.basename(f))
