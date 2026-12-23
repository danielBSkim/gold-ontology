# Echo: protocol, written 23 December 2026 before any result was seen

**Idea.** Markets that share a driver do not move at exactly the same instant. Every minute, estimate how far
each market *should* have moved given what the others (gold, silver, Nasdaq, Bitcoin, Brent) just did, and compare
it with how far it *did* move. Two effects are possible:
- **Echo**: the others moved and this market has not yet. Trade the catch-up.
- **Snapback**: this market jumped alone, with no support from the others. Trade the return.
A volatility forecast then decides whether the expected move is big enough to pay the costs.

**Trades** gold, Bitcoin and Brent. Silver and the Nasdaq are only listened to, never traded.

## Data split (IC Markets 1-minute candles)
| Part | Dates | Use |
|---|---|---|
| Design | start of data to 31 Dec 2023 | explore freely, choose settings |
| Rehearsal | 2024 | compare a few finished versions, choose one |
| Lockbox | 1 Jan 2025 to 18 Dec 2026 | opened once, for one fully fixed version |

## Costs, round trip
- Gold: recorded spread, at least $0.05/oz, plus $0.07 commission, plus $0.03 slippage.
- Bitcoin: recorded spread, at least $12, plus 1 basis point (0.01%) slippage.
- Brent: recorded spread, at least $0.02 (recorded values look too low to be real), plus $0.01 slippage.
- Signals use a finished candle; orders fill at the next candle's open. If a candle touches both the stop and
  the target, the stop counts. No trades from 20:45 to 23:15 UK time (spreads blow out around the rollover).
  Everything is closed before the rollover, so there is no overnight financing.

## Pass marks (lockbox, after costs, all traded markets together)
| Measure | Mark |
|---|---|
| Sharpe ratio (daily) | at least 1.0 |
| t-statistic | at least 2.0 |
| Hit rate | at least 45% |
| Average win / average loss | at least 1.5 |
| Trades | at least 3 a day on average |
| Costs 50% higher | still makes money |
PASS needs all six. If nothing in the design and rehearsal years makes money after costs, the lockbox stays shut
and the result is a fail.

## Result of version 1 (recorded 23 December 2026): FAIL, lockbox not opened
Design years: Bitcoin and Brent lost in nearly every version. Gold "snapback" was the only survivor (about 0.03R a
trade after costs). Rehearsal 2024: that version lost 0.02R a trade, and the best of its three variants made 0.00R.
A break-out filter using the same idea was also explored on the design years and showed nothing consistent.

## Version 2, "Echo Maker" (written before it was tested)
What version 1 showed: gold's lone jumps do reverse, but the effect fades within a minute, so buying at market comes
too late. Version 2 leaves **resting limit orders** around the fair price implied by the other markets and lets
the jump come to it. Same data split, pass marks and lockbox; 2024 is now being used a second time, which weakens it.
- Fair price = last price minus the market's own unexplained move, which fades with a 10-minute half-life.
- Each minute: a buy limit k one-minute SDs below fair, a sell limit k SDs above. One position at a time.
- An order only counts as filled if price trades *through* it by at least one extra spread.
- Stop S SDs, target 2S, out after T minutes. In the minute of the fill the stop can be hit but the target cannot.
- Costs: spread on the side that crosses it, commission, and exit slippage as in version 1.
- Grid, design years only: k 3, 5, 7; S 3, 6; T 30, 60. One setting per market goes to 2024, chosen by design t-statistic.

## Result of version 2 (recorded 23 December 2026): FAIL on the design years, 2024 and the lockbox not used
All 12 settings lost in all three markets. The best was gold at Sharpe -3.2. Resting orders get filled mostly when the
price is about to keep going. The opposite (joining the jump) was also tried on the design years and lost after costs.
**The lockbox (1 Jan 2025 onwards) has not been opened by this work and is still clean for a later idea.**
