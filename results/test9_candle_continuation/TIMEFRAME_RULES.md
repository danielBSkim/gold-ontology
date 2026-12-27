# 5-minute and 15-minute test: rules written 23 December 2026, before any result

Danky's strategy, unchanged except for the candle size. Price moves 2 ticks from the candle's open: join the move. Stop 5 ticks from entry.
At 1R profit the stop goes to break-even, then stays 1R behind the best price.

**Two ways to set the distances, for each of 5-minute and 15-minute candles**
- **Same ticks**: 2 ticks and 5 ticks at $0.10 a tick, exactly as Danky said ($0.20 and $0.50).
- **Scaled**: stop = the average high-to-low range of the last 60 candles of that size, trigger = 0.4 x the stop.
  This keeps the 2-to-5 shape and roughly matches the 1-minute version, whose $0.50 stop is about one average candle.

**Three exits:** trailing with no target (T1, the main one, being Danky's latest rule), trailing with a 3R target (T2), fixed stop with a 3R target.

**Other rules, as before:** gold; one trade at a time; after a trade closes, wait for the next candle; no trades from 20:40 to 23:15 UK and
anything open at 20:40 is closed. Costs: recorded spread (at least $0.05/oz) + $0.07 commission + $0.03 slippage.

**Data:** entries and exits are followed on 1-minute candles, so far less is hidden than when a 5-minute candle is used whole.
Design July 2018 to 2023, check year 2024 (already used several times). 2025 onwards stays sealed unless a version passes.
Four assumed price orders inside each minute, and coin-flip prices with gold's 2024 candle sizes, show how much is guesswork.

**Pass marks, after costs, in all four price orders:** average above 0 in both periods, t at least 2.5 in the design years (strict, because
many versions have been tried), Sharpe at least 1.0 in 2024, and still profitable with costs 50% higher.

## Result, 23 December 2026: FAIL, 2025 onwards not opened
Main exit (T1), average a trade after costs, in R, middle guess for price order:

| Candle | Distances | Trades a day, 2024 | 2018-2023 | 2024 |
|---|---|---|---|---|
| 5 min | same ticks | 201 | -0.18 | -0.06 |
| 5 min | scaled | 64 | -0.15 | -0.07 |
| 15 min | same ticks | 81 | -0.17 | -0.03 |
| 15 min | scaled | 22 | -0.08 | -0.02 |

- The other two exits were worse in every row. All 12 versions lost in both periods on the middle guess.
- With the same-tick distances, coin-flip prices still showed about +0.11R before costs, so those rows look better than they are.
  With scaled distances the false gain was 0.02R or less.
- 15-minute scaled, before costs: +0.02R (design) and +0.05R (2024), against costs of 0.10R and 0.06R.

## 2025 and 2026 opened at Danky's request, 23 December 2026 (written before any 2025 or 2026 result)
Danky asked for these years to be tested, although no version had passed. Nothing is changed: the same versions, exits, costs and code.
Every version already tested is run once and all are reported: 5 and 15-minute, the 1-minute versions A, B, C and F, and the session breakout M.
The data ends on 18 December 2026. From now on these years are no longer unseen for minute-data ideas, so a final check of any later
version needs new data, such as a demo forward test. A good result here would be the best of many versions, so it would need that check too.

### Result for 2025 and 2026 (1 January 2025 to 18 December 2026), T1, average a trade after costs
| Version | Gold | Random prices, same candle sizes |
|---|---|---|
| B, 1 min, 5 ticks | +0.60R | +0.31R |
| 5 min, 5 ticks | +0.54R | +0.25R |
| 15 min, 5 ticks | +0.65R | +0.33R |
| 5 min, scaled | -0.01R | -0.02R |
| 15 min, scaled | 0.00R | -0.02R |
| C | 0.00R | -0.02R |
| F | 0.00R | +0.03R |
| M (session breakout) | -0.01R | +0.02R |

- The 5-tick profits cannot be trusted: random prices should show about -0.34R and show a profit instead. Taking the false gain off
  leaves gold at about -0.05R to -0.01R a trade. TICK_RULES.md describes the tick-by-tick check that can settle it.
- With the fixed 3R stop and target, the 5-tick versions lost 0.15R to 0.16R a trade.
- No version with a wider stop made a clear profit.
