# Round 2: the same rules on untouched markets. Written 27 December 2026, before any of these prices were downloaded

Question: do the noise area and the opening range breakout, exactly as coded in round 1, also work on markets this project has never tested on
minute data? Nothing about the two strategies changes: same settings, all averaged. No other family is run.

## Markets and sessions (local time of the main exchange)
| Market | Session | Spread floor | Slippage, round trip |
|---|---|---|---|
| S&P 500, US500 | 09:30-16:00 New York | 0.4 | 0.2 |
| Dow, US30 | 09:30-16:00 New York | 1.5 | 1.0 |
| Russell 2000, US2000 | 09:30-16:00 New York | 0.3 | 0.1 |
| DAX, DE40 | 09:00-17:30 Berlin | 1.0 | 0.5 |
| Euro Stoxx 50, STOXX50 | 09:00-17:30 Berlin | 1.5 | 0.5 |
| CAC 40, F40 | 09:00-17:30 Berlin | 1.0 | 0.5 |
| FTSE 100, UK100 | 08:00-16:30 London | 1.0 | 0.5 |
| Nikkei, JP225 | 09:00-15:00 Tokyo | 6 | 2 |
| Hang Seng, HK50 | 09:30-16:00 Hong Kong | 5 | 2 |
| ASX 200, AUS200 | 10:00-16:00 Sydney | 1.0 | 0.5 |
| Ether, ETHUSD | 09:30-16:00 New York | larger of $1 and 0.03% | 0.01% |
| US crude, XTIUSD | 09:00-14:30 New York | 0.02 | 0.01 |
The recorded spread is used when it is larger than the floor. A market is dropped only if the broker has no symbol for it or its 1-minute history starts after
1 July 2022, and every dropped market is named. 12 markets x 2 strategies = up to 24 trials, on top of 231.

## Periods: design to 31 Dec 2023, check 2024, lockbox 1 Jan 2025 to 18 Dec 2026

## Test A, does the idea travel? (no choosing)
All new trials together, equal risk, whether good or bad. PASS: t at least 2.0 over all years AND above zero in the lockbox, after costs.

## Test B, the extended system
- New members must meet the round 1 rule: design t at least 2.0, both design halves positive, positive with costs 50% higher, 2024 positive; if two members on
  the same market correlate above 0.7 keep the higher design t. New rule for look-alike markets: the same strategy on two markets correlating above 0.7 also keeps only one.
  The Nasdaq noise area counts in this comparison and always stays.
- System = the three round 1 members plus the new members, combined by the round 1 formula.
- The three old members' 2025-26 results are already known, so the new members on their own are also reported for 2025-26. That is the clean part.

PASS needs all: extended system 2025-26 Sharpe at least 1.0 and t at least 2.0; the new members alone positive in 2025-26; all-years t at least 3.0;
deflated Sharpe at least 95% counting every trial of both rounds; 2025-26 profit factor above 1 with costs 50% higher; at least 1 trade a day;
Monte Carlo as in round 1 (1% a day, chance of halving within a year below 50%). If there are no new members, Test B fails and nothing is retuned.

## Design and check result, 27 December 2026 (2025-26 still shut for these markets)
ASX 200 dropped: its 1-minute history starts in January 2025. 11 markets, 22 trials. Costs, clocks and coverage were checked first.
One trial met the marks: **noise area on the S&P 500** (design t 2.02, 2024 t 1.09). It correlates 0.69 with the Nasdaq noise area, just under the 0.7 limit, so it joins.
Extended system, fixed now: Nasdaq noise area, S&P 500 noise area, Bitcoin noise area, Bitcoin opening range. Same formula as round 1. Total trials: 253.

## Result, 27 December 2026: both tests FAIL (2025-26 opened once)
**Test A, does the idea travel? No.** All 22 new trials together: t -0.83 over all years, Sharpe -0.48 in 2025-26. Every one made money before costs in
the design years, but the gain was about the size of the costs.

**Test B, extended system**
| Measure | Mark | Result | |
|---|---|---|---|
| 2025-26 Sharpe | 1.0 | 0.57 (round 1 system: 0.73) | fail |
| 2025-26 t | 2.0 | 0.81 | fail |
| New member alone, 2025-26 | above 0 | Sharpe 0.07, average trade -0.002 of a day's move: effectively zero | no real help |
| All-years t | 3.0 | 3.92 | pass |
| Deflated Sharpe, 253 trials | 95% | 90.7% | fail |
| 2025-26 profit factor, costs 50% higher | 1.0 | 1.10 | pass |
| Monte Carlo, halved in a year at 1% a day | below 50% | 0.1% (2% a day: 13%) | pass |

Best new markets in 2025-26 were the DAX pair (t 1.61 and 1.36). They missed the design marks, so choosing them now would be hindsight. They are only a lead for a forward test.
