# New system search: rules fixed on 23 December 2026, before any test

Goal: a high Sharpe ratio, a decent hit rate and a strong reward-to-risk ratio, after costs.
Nothing below is tuned to results. Any later change is a new test with a new version number.

## Data
- Daily candles. Markets: gold, silver, Brent, Bitcoin, US500, Nasdaq 100.
- Early period: start of data to 31 Dec 2019. Later period: 1 Jan 2020 onwards (changed in version 1.2). The verdict uses the later period.
- These are well-known ideas and recent market history is public, so the later period is
  not perfectly "unseen". Only a forward test is.

## Trading assumptions
- Signals use the daily close; orders fill at the next open.
- If a candle touches both stop and target, the stop counts. A gap through a stop fills at the open.
- Costs: spread, commission and slippage on every trade, plus overnight financing.
  Without broker figures, financing is the US 3-month rate plus a markup (long pays, short receives
  the rate minus the markup).

## Candidates
1. **Trend**: average sign of the 21, 63 and 252-day returns, long or short, updated weekly,
   sized to equal volatility (60-day) in all six markets.
2. **Index dip**: US500 and Nasdaq, long only. Close above the 200-day average and RSI(2) below 10.
   Exit after a close above the 5-day average. Stop 3 ATR.
3. **Trend pullback, 2R**: all markets, long and short. 50-day average above the 200-day and close above the
   200-day, RSI(2) below 10 (mirror image for shorts). Stop 1.5 ATR, target 3 ATR, out after 20 days.
4. **Squeeze breakout, 3R**: all markets, long and short. Bollinger width (20) in the lowest 20% of its last
   126 days on the previous day, then a close beyond the prior 20-day range, on the right side of the
   200-day average. Stop 1.5 ATR, target 4.5 ATR, out after 40 days.
5. **Pairs**: gold/silver and Nasdaq/US500, equal dollars each side. Enter when the 60-day z-score of the
   log price ratio passes 2, exit at 0, give up at 3.5 or after 40 days.
6. **Combination**: 1, 2 and 3 in equal risk shares (each scaled by its own past 126-day volatility).
   The members were chosen now, not after seeing which did well.

ATR is 20-day. Systems 2 to 4 risk the same amount on every trade.

## Pass marks (later period, after costs)
| Measure | Mark |
|---|---|
| Sharpe ratio | at least 1.0 |
| t-statistic | at least 2.4 (stricter than 2.0 because six systems are tried) |
| Hit rate | at least 45% |
| Average win / average loss | at least 1.5 |
| Early period | Sharpe above 0 |

- **PASS**: all five. **EDGE ONLY**: early period, t-statistic, but not the full profile. **FAIL**: anything else.

## Version 1.1, 23 December 2026 (after seeing the data's quality, before any strategy result)
- Spread floor: MT5 recorded a zero spread on many days, so costs never go below half the fallback figure.
- Overnight financing uses IC Markets' current charges for all years. Interest is only ever paid, never received.
- Brent uses the fallback charge, because its current broker rate (longs are paid about 24% a year, shorts pay
  about 45%) reflects today's oil market, not the past ten years.
- Weekend candles are ignored, and so is any candle with a zero price (Bitcoin, 17 March 2018).
- Known gaps: silver January to April 2017. Brent starts in August 2016 and the indices in August 2012, so their
  early periods are missing or short.

## Version 1.2, 23 December 2026 (before any strategy result)
- The later period, which decides the verdict, starts on 1 January 2020 instead of 2016. The years before 2020
  become the early check, so Brent and the indices now have a fuller early period.
