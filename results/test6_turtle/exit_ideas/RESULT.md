# Result, 23 December 2026: none of the five exits qualified (step 1). Step 2 was not run, so the pre-2023 years are still unused for exits.

Gold, Bitcoin, Brent, opened from 2023, every overnight fee counted.

| Exit | Trades | Total R | 20R+ wins | 20R+ total | Slipped away | Monthly Sharpe |
|---|---|---|---|---|---|---|
| Current (4 ATR) | 2943 | 581 | 55 | 1584 | 434 | 1.08 |
| Stall 24h | 3192 | 474 | 46 | 1334 | 457 | 0.83 |
| Keep half from 8R | 3248 | 455 | 40 | 1121 | 287 | 0.94 |
| Break-even at 3 ATR | 3193 | 380 | 51 | 1452 | 485 | 0.68 |
| Sell half at 8R | 2943 | 376 | 16 | 363 | 254 | 0.83 |
| Closer stop 3 ATR | 3497 | 371 | 34 | 946 | 455 | 0.68 |

Nearby settings (context only, can't be picked): break-even 2 ATR 287, 4 ATR 552; keep half from 6R 404, from 12R 560; keep a third from 8R 594 (Sharpe 1.15, slipped 387, drawdown 166 against 142); keep two thirds 255; stop 2.5 ATR 182, 5 ATR 649; sell half at 6R 328, at 12R 458; stall 12h 395, 48h 619.

Of the 54 trades that closed at +20R or more in the published backtest, 18 fell below half of their best profit after being up 8R, then recovered (hourly candles, approximate).
"Slipped away" = up 5R or more, closed below +3R. 434 here against 422 in RULES.md, which used hourly candles.

# "Keep a third" check, run once on 23 December 2026: PASS, but the edge is small

Opened before 2023, rules in RULES_third.md. The pre-2023 years are now used for this exit.

| Exit | Trades | Total R | Monthly Sharpe | Largest drop | 20R+ wins | 20R+ total | Slipped away | Brent | Bitcoin | Gold |
|---|---|---|---|---|---|---|---|---|---|---|
| Current | 2516 | 580 | 1.21 | 91 | 52 | 1413 | 380 | 282 | 24 | 274 |
| Keep a third | 2579 | 630 | 1.33 | 90 | 48 | 1308 | 327 | 330 | 33 | 267 |

Difference +0.79R a month, t +0.7, so luck can't be ruled out. Better in 4 of 6 years (worse in 2019 and 2020).
Second look: silver -42 to -50, Nasdaq +116 to +139.
