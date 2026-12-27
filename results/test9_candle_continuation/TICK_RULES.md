# Tick-by-tick check: rules written 23 December 2026, before any tick result

On 1-minute candles the 5-tick trailing stop showed a large profit in 2025 and 2026, but random prices with the same candle sizes showed a
false profit too. Gold's average minute is now several times bigger than the $0.50 stop, so candles cannot settle it. Real ticks can.

- **Data:** IC Markets XAUUSD ticks (bid and ask) from MT5. One week in every second month: the week containing the 8th of January, March,
  May, July, September and November, 2025 and 2026. Whatever MT5 has for those weeks is used, and missing weeks are listed.
- **Rules:** Danky's, unchanged: $0.20 trigger from the open of each 1, 5 or 15-minute candle, $0.50 stop, break-even at 1R, then 1R behind
  the best price. Exits: trail with no target, trail with a 3R target, fixed 3R. One trade at a time, next candle after a close, not 20:40 to 23:15 UK.
- **Prices:** candles are built from the bid, as on MT5 charts. Buys open at the ask and close at the bid, sells the reverse, so the real
  spread is paid. The stop and target are measured from the fill. $0.07 commission. No other slippage is added.
- **Speed:** each order fills at the price of the tick that triggers it (**instant**, better than real life) and at the first tick at least
  250 milliseconds later (**realistic**). The realistic figure decides. Targets fill at the target price, stops at the market.
- **Pass mark:** average above 0 on the realistic fill in both 2025 and 2026, with t at least 2.5 by day.

## Result, 23 December 2026: FAIL
MT5 had ticks for 4 of the 12 weeks: 4 May, 6 July, 7 September and 2 November 2026 (20 trading days). It returned none for 2025, January 2026
or March 2026, so 2025 is untested on ticks. Median spread $0.09. Average a trade after costs, in R:

| Candle | Exit | Instant fill | Realistic fill (250 ms) | t by day, realistic |
|---|---|---|---|---|
| 1 min | trail, no target | -0.054 | -0.279 | -13.6 |
| 1 min | trail, 3R target | -0.096 | -0.305 | -15.9 |
| 1 min | fixed 3R | -0.156 | -0.347 | -14.4 |
| 5 min | trail, no target | -0.043 | -0.294 | -7.9 |
| 5 min | trail, 3R target | -0.080 | -0.300 | -9.8 |
| 5 min | fixed 3R | -0.161 | -0.363 | -10.2 |
| 15 min | trail, no target | +0.018 | -0.309 | -3.9 |
| 15 min | trail, 3R target | -0.040 | -0.301 | -6.6 |
| 15 min | fixed 3R | -0.155 | -0.387 | -6.8 |

All nine lose on realistic fills, which is enough to fail without 2025. The large profits seen on 1-minute candles were false.
