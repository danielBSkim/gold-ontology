# 24-hour Turtle trades, 2023 to 2026

23 December 2026. Part of [Test 6](../../../README.md#test-6-follow-up-a-24-hour-breakout-instead-of-55).

The 24-hour Turtle won only 583 of its 2,943 backtest trades (20%), but still made 591R after costs. Its average win was +8.9R and its average loss was −1.9R.

Every trade here is simulated on past IC Markets prices for gold, Bitcoin and Brent. None was placed with money. The charts show moves in R instead of prices, because the broker's price data is not published here. Trades opened from 1 January 2023 to 18 December 2026 are included.

**What R means:** 1R is the money one unit loses if its first stop is hit. A full position is four units, so a trade can lose more than 1R.

## Results

Gold and Bitcoin made almost all of the profit. Brent only broke even.

![Running total of results by market, 2023 to 2026](images/results-growth.png)

| Market | Trades | Won | Average win | Average loss | Average trade | Total |
| --- | --- | --- | --- | --- | --- | --- |
| Gold | 868 | 20% | +9.3R | −1.9R | +0.34R | +293R |
| Bitcoin | 1,274 | 20% | +9.0R | −2.0R | +0.22R | +286R |
| Brent | 801 | 19% | +8.1R | −1.9R | +0.02R | +12R |
| All | 2,943 | 20% | +8.9R | −1.9R | +0.20R | +591R |

| Opened in | Gold | Bitcoin | Brent | All |
| --- | --- | --- | --- | --- |
| 2023 | +52R | +49R | +9R | +110R |
| 2024 | +30R | +114R | −37R | +107R |
| 2025 | +115R | +93R | +2R | +211R |
| 2026 | +96R | +29R | +38R | +163R |

Most trades end as small losses, and the 20 biggest wins made more than the whole profit.

![Number of trades by size of result](images/results-spread.png)

## How one trade works

This gold trade has a middle-sized win for gold, so it shows what a normal good trade looks like.

![A normal winning gold trade, May 2024](images/trade-01-anatomy.png)

Each candle is one hour. White candles closed up and grey candles closed down.

1. **Entry.** Price broke above the highest price of the last 24 hours (purple line), so the system bought unit 1. For a sell, it waits for a break below the 24-hour low.
2. **Adding.** Each time price moved another 0.25R in its favour, it bought another unit, up to four. Here all four were in within 15 minutes.
3. **Stop.** The stop (orange line) starts 1R behind the newest unit. If all four units are stopped straight away, the trade loses about 2.5R.
4. **Trailing.** As price rises, the stop follows 2R behind the best price. It updates at the end of each hour and never moves back.
5. **Exit.** There is no profit target. Price fell back to the stop after 3.5 days, and the trade closed at +7.0R. At its best it was up about 15R.

In the rules, 1R is twice the ATR, which is the average size of recent hourly candles.

## Losing trades

Four in five trades end like these. The first two are the middle result of their kind, and the other two are the extremes.

### The false start

![Gold trade that lost 1R](images/trade-02-one-unit-loss.png)

Price broke the 24-hour high and turned back before a second unit was added. A one-unit loss costs about 1R. This happened 501 times.

### Full position, then a reversal

![Bitcoin trade that lost 2.5R with four units](images/trade-03-four-unit-loss.png)

All four units were added, then price fell through the stop. This is the usual price of a failed breakout: about 2.5R.

### A big profit that slipped away

![Brent trade that was up about 10R and closed at a small loss](images/trade-04-gave-it-back.png)

This sell was up about 10R at its best, the most of any trade that ended as a loss. Price bounced back to the trailing stop, and overnight fees of 2.4R turned a small win into a small loss.

### The worst loss

![Brent trade that lost 11.8R on a weekend gap](images/trade-05-worst-loss.png)

Units 2 and 3 were added minutes before Friday’s close. Brent opened far lower on Monday, past the stop, so the trade closed at the first price available. A stop can’t protect you while the market is shut.

## Winning trades

These are the best trades in each market. All three filled four units early, then price kept going without falling back to the stop.

### Gold: +44.4R

![Gold's best trade, a sell in March 2026](images/trade-06-best-gold.png)

The price went sideways for two days in the middle of this sell. The stop stayed where it was, which kept the trade open for the big fall that followed.

### Bitcoin: +41.0R

![Bitcoin's best trade, a buy in February 2023](images/trade-07-best-bitcoin.png)

Price did almost nothing for the first day and came close to the stop. Most of the profit came from a few hours on the second day.

### Brent: +56.5R

![Brent's best trade, a buy in March 2026](images/trade-08-best-brent.png)

This is the biggest win of all 2,943. Brent jumped over a weekend in the trade’s favour, the opposite of the worst loss above.

## Every trade on the price chart

There is one picture for each market and year, with one panel a quarter: [gold](#gold-trades), [Bitcoin](#bitcoin-trades) and [Brent](#brent-trades). Blue lines are wins and orange lines are losses, drawn from entry to exit.

The pattern is the same in all three. Small orange losses bunch up while price moves sideways, and long blue wins appear when it starts to run.

## Patterns worth studying

- **Winners fill all four units.** 582 of the 583 wins did. Of the 1,371 trades that never got that far, only one won.
- **Losses are quick and wins are slow.** The middle loss lasted 6.5 hours and the middle win lasted 41 hours. 87% of losing trades closed within a day.
- **Every big win gives some back.** The stop trails 2R behind on each of four units, so a full position hands back about 8R from its best point. The middle win reached about 14.6R and kept 6.4R.
- **A trade that gets well ahead usually wins.** 590 trades were up 8R or more at some point, and 97% of them closed with a profit.
- **A few trades carry everything.** Without the best 30 trades, about 1% of them, the result falls from +591R to −406R. Skipping trades by hand risks missing those.
- **Buying did far better than selling.** Buys made +842R and sells lost 251R. Gold doubled and Bitcoin rose about 180% over these years, so this may be the market rather than the rules.
- **Weekend gaps cause the worst losses.** Four of the five biggest losses closed at Monday’s open, past their stops. Gaps can help too, as in Brent’s best trade.
- **Long bad spells are normal.** The longest losing run was 30 trades in a row. The deepest fall was 140R, from December 2023 to May 2024.

## What this backtest can’t tell you

- **It isn’t proof.** The t-statistic, which measures how hard a result is to explain by luck, is 1.9. The usual bar is 2.
- **24 hours wasn’t shown to beat 55.** From 2024 on, the 24-hour version made +0.22R a trade and the 55-hour version made +0.25R.
- **These years aren’t unseen.** They were part of the test that compared 24 hours with 55. Only the demo account can give new evidence.
- **Real fills will be worse.** The backtest charges spread, commission and overnight fees, but assumes stops fill exactly at their price unless the market gaps. With wider spreads, the average trade since March 2021 falls from +0.18R to +0.08R.
- **Some overnight fees are missing.** The code counts at most four nights, and 108 of these trades were held longer.
- **The patterns above were found by looking back.** They explain these trades. A new rule based on them would need its own test on new data.

## How this was made

The trades come from the simulator in [`turtle.py`](../../../strategies/turtle.py), with the settings of [`turtle_entry_hours.py`](../../../strategies/turtle_entry_hours.py) and a 24-hour entry. Times are broker server time.

## Gold trades

### Gold, 2023

![Gold trades in 2023, by quarter](images/gold-2023.png)

### Gold, 2024

![Gold trades in 2024, by quarter](images/gold-2024.png)

### Gold, 2025

![Gold trades in 2025, by quarter](images/gold-2025.png)

### Gold, 2026

![Gold trades in 2026, by quarter](images/gold-2026.png)

## Bitcoin trades

### Bitcoin, 2023

![Bitcoin trades in 2023, by quarter](images/btc-2023.png)

### Bitcoin, 2024

![Bitcoin trades in 2024, by quarter](images/btc-2024.png)

### Bitcoin, 2025

![Bitcoin trades in 2025, by quarter](images/btc-2025.png)

### Bitcoin, 2026

![Bitcoin trades in 2026, by quarter](images/btc-2026.png)

## Brent trades

### Brent, 2023

![Brent trades in 2023, by quarter](images/brent-2023.png)

### Brent, 2024

![Brent trades in 2024, by quarter](images/brent-2024.png)

### Brent, 2025

![Brent trades in 2025, by quarter](images/brent-2025.png)

### Brent, 2026

![Brent trades in 2026, by quarter](images/brent-2026.png)
