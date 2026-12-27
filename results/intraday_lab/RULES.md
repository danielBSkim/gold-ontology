# Intraday lab: rules written 27 December 2026, before any strategy result

Goal (Danky): an intraday system whose result is not luck, Sharpe above 1, and a Monte Carlo chance of a blown account
below 50%. Many trades, and more made than lost. "High hit rate, high win rate not necessary" is read as: trade often;
winners must outweigh losers in total.

## Data: IC Markets 1-minute candles, gold, Nasdaq (USTEC), Bitcoin, Brent, silver
| Part | Dates | Use |
|---|---|---|
| Design | start of data (mid 2018, Bitcoin Feb 2021) to 31 Dec 2023 | test every family |
| Check | 2024 | second hurdle |
| Lockbox | 1 Jan 2025 to 18 Dec 2026 | opened once, for one fully fixed system |

Not perfectly unseen: gold 2025-26 was opened by an earlier test, and articles read today report that Nasdaq noise-area momentum
worked up to 2026. The files hold no volume, so VWAP is replaced by the plain session average price (TWAP) and Wyckoff rules use price only.

## Trading assumptions
- Signal on a finished 1-minute candle, fill at the next candle's open. Stops are checked before targets; a stop gapped through fills at the open.
  No tight trailing stops inside a candle (they gave false profits before). Everything closes at the session end: no overnight financing.
- Round-trip cost: recorded spread with a floor (gold $0.05, Nasdaq 1.0, Bitcoin $12, Brent $0.02, silver $0.01), half paid on each side, plus
  commission and slippage: gold $0.10, Nasdaq 0.5, Bitcoin 0.01%, Brent $0.01, silver $0.006.
- Size: every trade is scaled to the market's own daily volatility (20 days, known beforehand). Result unit = one day's typical move (D).
- Sessions: Nasdaq 09:30-16:00 New York. Gold and silver 08:00-16:30 London, and 08:20-16:00 New York. Brent 08:00-16:30 London, and
  09:00-14:30 New York. Bitcoin 00:00-20:00 UTC, and 09:30-16:00 New York. Nine market-sessions.

## How overfitting is held down
Each family has 2 to 4 settings fixed now. **The settings are averaged, never picked.** One family on one market-session = one trial.

## Families
Momentum: noise area (published), noise area only when a HAR volatility forecast is high, opening range breakout, last half hour follows the day,
first half hour predicts the last, gap and go, channel breakout, squeeze breakout, regression trend, Kalman trend, big-move continuation,
TWAP trend, previous-day high/low breakout.
Mean reversion: gap fade, big-move fade, TWAP band fade, regression channel fade, RSI(2) with trend filter, Bollinger fade,
Ornstein-Uhlenbeck fade (rolling AR(1) half-life), Wyckoff spring/upthrust, previous-day high/low sweep, gold/silver cointegration pair.
Regime and statistics: variance-ratio switch between following and fading, same-half-hour seasonality, walk-forward machine learning
(ridge regression and boosted trees), and published clock effects (gold Asia long, gold short into the London afternoon fix, Bitcoin 21-23 UTC, Brent
Wednesday inventory half hour).

## Choosing members (design and check years only)
A trial becomes a member if, after costs: design t at least 2.0; both halves of the design years positive; still positive in the design years with costs 50% higher;
2024 positive. If two members on the same market correlate above 0.7, the one with the higher design t stays.
The system = all members at equal risk (each scaled by its own past volatility). No weights are tuned.

## Pass marks for the fixed system
| Measure | Mark |
|---|---|
| Lockbox Sharpe (daily, after costs) | at least 1.0 |
| Lockbox t | at least 2.0 |
| All years t | at least 3.0 |
| Deflated Sharpe, counting every trial | at least 95% |
| Lockbox profit factor | above 1, also with costs 50% higher |
| Trades | at least 1 a day on average |
| Monte Carlo, 10,000 one-year paths, 4-week blocks | chance the account halves from a peak below 50% at the stated risk; reported also with half the edge |

PASS needs all. If there are no members the lockbox stays shut and the result is FAIL.

## Design and check result, 27 December 2026 (lockbox still shut)
231 trials on the design years. Four met the design marks; the check year removed one.
| Trial | Design t | Design Sharpe | 2024 t | Outcome |
|---|---|---|---|---|
| Noise area, Nasdaq, New York | 2.39 | 1.03 | 2.00 | member |
| Noise area, Bitcoin, New York | 2.50 | 1.47 | 1.20 | member |
| Opening range breakout, Bitcoin, New York | 3.15 | 1.85 | 1.56 | member |
| Previous-day sweep, Bitcoin, UTC day | 2.01 | 1.18 | -0.45 | dropped |
The two Bitcoin members correlate 0.66, under the 0.7 limit, so both stay.

## The fixed system, "Open Drive" (written before the lockbox is opened)
- Members: the three above, all settings averaged exactly as tested. Costs unchanged.
- Each member's daily result is divided by its own standard deviation over the previous 120 session days (at least 60 needed). The available members are
  summed and divided by the square root of their number, times 1% of the account. So a typical day moves the account by about 1%.
- Lockbox: 1 January 2025 to 18 December 2026, once. Sharpe and t use every weekday, including days without trades.
- Deflated Sharpe: all years together, 231 trials, each trial's Sharpe spread taken as its sampling error (the raw spread is inflated by families that lose to costs).
- Monte Carlo is run twice, drawing from the lockbox years alone and from all years. The worse one decides. Blown = the account halves from a peak within a year.

## Lockbox result, 27 December 2026: FAIL (opened once, 1 Jan 2025 to 18 Dec 2026)
| Measure | Mark | Result | |
|---|---|---|---|
| Lockbox Sharpe | 1.0 | 0.73 (0.55 with costs 50% higher) | fail |
| Lockbox t | 2.0 | 1.04 | fail |
| All years t (includes the years used to choose) | 3.0 | 4.20 | pass |
| Deflated Sharpe, 231 trials | 95% | 94.8% | fail, narrowly |
| Lockbox daily profit factor, normal / higher costs | 1.0 | 1.18 / 1.13 | pass |
| Trades a day (average setting) | 1 | about 2.3 | pass |
| Monte Carlo, halved within a year, 1% a day, lockbox draws | 50% | under 0.1% (half the edge: 0.1%) | pass |

Members in the lockbox: Nasdaq noise area Sharpe 0.85, Bitcoin noise area 0.29, Bitcoin opening range 0.51. By year: 2025 0.44, 2026 1.01.
At 2% a day 6.6% of simulated years halve, at 3% a day 30%. 26% of simulated years end with a loss.
Checks: random prices with no edge gave t near 0 for every family; a separate plain re-write reproduced the Nasdaq (438) and Bitcoin (512) trades exactly.
The 2025-26 data is now used for these ideas. Any later version needs new markets or a forward test. Minimum lot sizes were not modelled.
