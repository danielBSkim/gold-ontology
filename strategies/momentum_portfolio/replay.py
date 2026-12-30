"""Test the bot's own code on history: feed it every 5-minute candle in order, as it would arrive live, and keep the trades.
python replay.py FOLDER [START]    FOLDER holds one {market}.npz per market with t (UTC seconds), o, h, l, c, sp"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
from systems import MARKETS, SYSTEMS, Market
FILES = dict(nasdaq='ustec', sp500='us500', dow='us30', dax='de40', bitcoin='btc')   # file names that differ from the market's name

def run(a):
    name, folder = a; out = []
    m = Market(name, SYSTEMS, lambda e, s, d: out.append(dict(system=s['id'], **d)) if e == 'close' else None)
    q = np.load(os.path.join(folder, FILES.get(name, name) + '.npz')); w = q['t'] >= pd.Timestamp('2016-01-01').timestamp()
    for t, o, h, l, c, sp in zip(*[q[k][w].tolist() for k in ('t', 'o', 'h', 'l', 'c', 'sp')]):
        sp = sp if sp == sp else 0.
        m.open_candle(t, o, sp); m.close_candle(t, o, h, l, c, sp)
    return pd.DataFrame(out)

if __name__ == '__main__':
    with Pool(max(1, min(4, os.cpu_count() or 1))) as p: T = pd.concat(p.map(run, [(m, sys.argv[1]) for m in MARKETS], chunksize=1))
    T.to_pickle('replay_trades.pkl'); g = T.groupby('system')
    print(pd.DataFrame(dict(trades=g.size(), won=(T.net > 0).groupby(T.system).mean().round(2), total=g.net.sum().round(1))).to_string())
