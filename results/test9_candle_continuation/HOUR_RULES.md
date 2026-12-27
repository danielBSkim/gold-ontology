# 1-hour test: rules written 23 December 2026, before any 1-hour result

Danky's entry and trailing stop on 1-hour candles, with the scaled distances from TIMEFRAME_RULES.md and nothing else changed.
- Stop: the average high-to-low range of the last 60 one-hour candles. Trigger: 0.4 x the stop from the hour's open.
- Main exit (T1): break-even at 1R, then 1R behind the best price, no target. Also shown: T2 (T1 with a 3R target) and a fixed 3R exit.
- One trade at a time; after a close, wait for the next hour. No trades 20:40 to 23:15 UK, everything closed at 20:40. Same costs as before.
- Followed on 1-minute candles. Four assumed price orders inside each minute, and random prices with the same candle sizes as a check.

**Periods:** 2018-23, 2024, and 2025 to 18 December 2026. All have been used by earlier versions, so none is a clean final check.
**Pass mark, main exit, after costs:** average above 0 in all three periods, in all four price orders, and with costs 50% higher, plus t at least
2.5 over the whole of 2018 to 2026 (many versions have been tried). A pass would earn a demo forward test, not real money.

## Result, 23 December 2026: FAIL
Main exit, average a trade after costs, middle guess (range over the four price orders):

| Period | Trades | Average | Range | Costs 50% higher, worst order |
|---|---|---|---|---|
| 2018-23 | 7,939 | -0.038R | -0.065 to -0.038 | -0.088R |
| 2024 | 1,447 | +0.003R | -0.025 to +0.003 | -0.040R |
| 2025-26 | 2,788 | +0.021R (t 0.4) | +0.011 to +0.021 | +0.004R |
| All | 12,205 | -0.019R (t -1.8) | -0.042 to -0.019 | -0.061R |

About 5.5 trades a day. Costs fell from 0.046R (2018-23) to 0.014R (2025-26) as gold's candles grew, which explains much of the improvement.
Before costs the average was 0.01R to 0.04R. The 3R target and the fixed 3R exit also lost over the whole period (-0.021R and -0.015R).
