# Trailing stop: rules written 23 December 2026, before any result

**Danky's request.** Move the stop to break-even once the trade is 1R in profit, then trail by the same amount.

**How it was read**
- 1R is the starting stop distance. Until the trade has been 1R in profit, the stop stays where it began.
- From then on the stop sits 1R behind the best price reached. At exactly 1R that is the entry price, so break-even.
- The stop only ever moves in the trade's favour.
- **T1**: no fixed target, so a winner can run past 3R. **T2**: as T1, but it still closes at 3R.
- Break-even means the entry price. Costs are still paid, so a "break-even" exit is a small loss.

**Applied to**
- Danky's strategy, versions A ($0.01 ticks) and B ($0.10 ticks), and the wider-stop versions C and F (see RULES.md)
- The session-open breakout, version M (see SESSION_BREAKOUT_RULES.md)

Costs, dates, sealed data and pass marks are those already written for each strategy.

**Unclear candles.** A trailing stop depends on the order of prices inside each candle. Each version is run on four assumed orders:
nearer end first (the middle guess), farther end first, best price for the trade first, worst price for the trade first.
As a check, the same simulator is run on coin-flip prices, where the true average before costs is zero.

## Result, 23 December 2026: FAIL, 2025 onwards not opened
Average result a trade after costs, in R (middle guess; range over the four assumed price orders is in trailing_results.csv):

| | Fixed 3R, design / 2024 | T1, design / 2024 | T2, design / 2024 |
|---|---|---|---|
| B ($0.10 ticks) | -0.32 / -0.23 | -0.17 / -0.06 | -0.24 / -0.13 |
| C | -0.08 / -0.07 | -0.09 / -0.06 | -0.09 / -0.07 |
| F | -0.03 / -0.02 | -0.02 / -0.04 | -0.03 / -0.03 |
| M (session breakout) | -0.01 / -0.07 | -0.03 / -0.02 | -0.03 / -0.02 |

- B's improvement is at least partly false. On coin-flip prices with gold's 2024 candle sizes, where the true average before costs is
  zero, the simulator still showed +0.15R for T1 (coinflip_check.py, added after seeing the results). Taking that off leaves B at about -0.2R in 2024.
- A cannot be measured with candles: T1 showed +4.3R before costs in 2024, but coin-flip prices showed +3.0R. Tick data would be needed.
