# Result (27 Dec 2026): both fixed verdicts FAILED

**Edge survives? Not passed, narrowly.** No-edge histories reached the real +497R 3.3% of the time (limit 2.5%), and 2.8% of
redrawn four-year histories lost money (limit 2.5%). With 1-week blocks: 3.4% and 3.5%. With 13-week blocks: 0.8% and 0.8%.

**Risk acceptable at current sizes? Failed clearly.** With 2% on gold and 1% on the others, 99% of one-year paths fell 50%
from a peak at some point (limit 10%). At 1% everywhere, 92%.

- One year, in R: middle +123, 90% range -89 to +347, losing year 17% (32% with half the edge).
- Worst drop over the full history: real 135R; shuffled weeks give a middle of 171R, and 84% were as bad or worse. The real order was lucky.
- The real order compounded at 1% per unit: +433% over four years, but with an 80% fall on the way.

Added after seeing these results, so exploratory: at 0.25% per unit the chance of a 50% fall in a year is 0.5% (2.3% with half
the edge). At 0.5% it is 26% (45%). See output_sizes.txt.

Limits: closed trades only, exact lots not modelled, and overnight fees count at most four nights a trade, so long trades are
slightly flattered. The same backtest is being redrawn, so this is not new evidence of an edge.
