# Result (27 Dec 2026): edge check PASSED narrowly, risk check FAILED clearly

| | 24-hour | 55-hour | Limit |
|---|---|---|---|
| Real total | +591R | +497R | |
| No-edge luck reaches the real total | 2.3% | 3.3% | under 2.5% |
| Four-year histories that lose | 1.8% | 2.8% | under 2.5% |
| One-year paths that halve, 2% gold / 1% others | 100.0% | 99.1% | under 10% |
| One-year paths that halve, 1% everywhere | 98.0% | 91.9% | |
| One year, middle and 90% range | +147R (-84 to +393) | +123R (-89 to +347) | |
| Losing years (with half the edge) | 15% (31%) | 17% (32%) | |

**The pass is fragile.** With 1-week blocks it would fail (2.95% and 2.8%); with 13-week blocks it passes (0.86% and 0.6%).
24 hours was also one of several entry lengths tried earlier, which makes a lucky pass more likely.

The real order compounded at 1% per unit: +394% with an 88% fall on the way. Shuffled weeks were as bad or worse than the
real 140R worst drop 92% of the time, so the real order was lucky.

Added after seeing the results, so exploratory:
- 24 against 55 on the same redrawn weeks: 24 is ahead in 70% of histories, 90% range -191R to +395R. Not shown to be better.
- Chance of halving in a year at 0.25% per unit: 1.1% (4.8% with half the edge). At 0.5%: 39% (59%).

Limits: closed trades only, exact lots not modelled, overnight fees count at most four nights a trade, and this redraws the
same backtest, so it is not new evidence.
