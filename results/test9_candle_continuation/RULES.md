# One-minute candle continuation: rules written 23 December 2026, before any result

**Danky's idea.** On the 1-minute gold chart, when price moves 2 ticks from the candle's open, join the move.
Stop 5 ticks from entry, target at least 3 times the stop. Risk 0.1% of the account a trade. Many trades a day.

**How it was read**
- Up 2 ticks = buy, down 2 ticks = sell. The stop is on the losing side (below a buy, above a sell).
- The trade stays open until the stop, the target or 20:40 UK time. One trade at a time, so no new entry while one is open.
- No trades from 20:40 to 23:15 UK time, when spreads blow out.
- "Tick" could mean $0.01 (the IC Markets price step) or $0.10 (the futures step). Both are tested.

**Costs, round trip, as in Test 8:** recorded spread (at least $0.05/oz) + $0.07 commission + $0.03 slippage.

**Versions, all fixed now**
| | Trigger from open | Stop | Target | Extra rule |
|---|---|---|---|---|
| A | $0.02 | $0.05 | 3R | none |
| B | $0.20 | $0.50 | 3R | none |
| C | 0.4 x stop | average 1-minute range of the last 60 candles x 3, at least $1.50 | 3R | none |
| D | as C | as C | 3R | only with the trend (last close against the close 60 minutes earlier) |
| E | as C | as C | 3R | only 13:00 to 17:00 UK |
| F | as C | as C | 3R | D and E together |
| G | as C, but trade the other way | as C | 3R | the reverse of C, as a check |

**Data.** IC Markets 1-minute candles. Design: July 2018 to 2023. Check year: 2024 (already used by Test 8).
2025 onwards stays sealed and is opened only for one version that makes money after costs in both.

**Candles hide the order of prices.** If one candle touches both triggers, or a stop and a target, the order is unknown.
Each version is run three times: worst case, best case, and a middle guess (price visits the nearer end of the candle first).

**Pass marks, check year, after costs, worst case:** Sharpe 1.0, t 2.0, at least 3 trades a day, average win / loss 1.5,
and still profitable with costs 50% higher. No hit-rate mark is set at 45%, because a 3R target breaks even near 25% before costs.

## Result, 23 December 2026: FAIL, 2025 onwards not opened
Average result a trade after costs, in R (worst case to best case):

| | Design 2018-2023 | Check 2024 |
|---|---|---|
| A | -3.60 to -1.22 | -3.23 to -0.43 |
| B | -0.34 to -0.06 | -0.25 to +0.09 (middle guess -0.23) |
| C | -0.09 to -0.08 | -0.07 to -0.06 |
| D | -0.09 to -0.08 | -0.05 to -0.04 |
| E | -0.03 to -0.01 | -0.08 to -0.06 |
| F | -0.04 to -0.03 | -0.03 to -0.01 |
| G | -0.11 to -0.10 | -0.08 to -0.05 |

- A cannot win at these costs: its $0.15 target equals the minimum $0.15 cost.
- B's one positive figure assumes the order inside every unclear candle was the lucky one. Tick data would settle it.
- Before costs, C to F made between -0.02R and +0.06R a trade, against costs of 0.06R to 0.09R.
- Fills at the exact trigger and stop prices are assumed, apart from the $0.03 slippage in the costs.
