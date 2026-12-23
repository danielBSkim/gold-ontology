# 55-hour Turtle trades, 2023 to 2026

23 December 2026. Part of [Test 6](../../../README.md).

The 55-hour Turtle won only 424 of its 2,164 backtest trades (20%), but still made 497R after costs. Its average win was +9.2R and its average loss was −2.0R.

Every trade here is simulated on past IC Markets prices for gold, Bitcoin and Brent. None was placed with money. The charts show moves in R instead of prices, because the broker's price data is not published here. Trades opened from 1 January 2023 to 19 December 2026 are included.

**What R means:** 1R is the money one unit loses if its first stop is hit. A full position is four units, so a trade can lose more than 1R.

## Results

Gold made most of the profit and Bitcoin made the rest. Brent lost money because of a very bad 2024.

![Running total of results by market, 2023 to 2026](images/results-growth.png)

| Market | Trades | Won | Average win | Average loss | Average trade | Total |
| --- | --- | --- | --- | --- | --- | --- |
| Gold | 604 | 22% | +9.5R | −1.9R | +0.60R | +362R |
| Bitcoin | 951 | 20% | +9.3R | −2.0R | +0.20R | +189R |
| Brent | 609 | 17% | +8.8R | −2.0R | −0.09R | −54R |
| All | 2,164 | 20% | +9.2R | −2.0R | +0.23R | +497R |

| Opened in | Gold | Bitcoin | Brent | All |
| --- | --- | --- | --- | --- |
| 2023 | +74R | +19R | +2R | +95R |
| 2024 | +49R | +96R | −103R | +42R |
| 2025 | +146R | +54R | −14R | +186R |
| 2026 | +93R | +20R | +60R | +173R |

Most trades end as small losses, and the 14 biggest wins made more than the whole profit.

![Number of trades by size of result](images/results-spread.png)

## How one trade works

This gold trade has a middle-sized win for gold, so it shows what a normal good trade looks like.

![A normal winning gold trade, July 2024](images/trade-01-anatomy.png)

Each candle is one hour. White candles closed up and grey candles closed down.

1. **Entry.** Price broke above the highest price of the last 55 hours (purple line), so the system bought unit 1. For a sell, it waits for a break below the 55-hour low.
2. **Adding.** Each time price moved another 0.25R in its favour, it bought another unit, up to four. Here three were in within a minute, and the fourth came about three hours later.
3. **Stop.** The stop (orange line) starts 1R behind the newest unit. If all four units are stopped straight away, the trade loses about 2.5R.
4. **Trailing.** As price rises, the stop follows 2R behind the best price. It updates at the end of each hour and never moves back.
5. **Exit.** There is no profit target. Price fell back to the stop after 40 hours, and the trade closed at +7.7R. At its best it was up about 16R.

In the rules, 1R is twice the ATR, which is the average size of recent hourly candles.

## Losing trades

Four in five trades end as a loss. The first two here are the middle result of their kind, and the other two are the extremes.

### The false start

![Gold trade that lost 1R](images/trade-02-one-unit-loss.png)

Price broke the 55-hour low and turned back up before a second unit was added. A one-unit loss costs about 1R. This happened 340 times.

### Full position, then a reversal

![Bitcoin trade that lost 2.6R with four units](images/trade-03-four-unit-loss.png)

All four units were added within seven minutes, then price fell through the stop in the next hour. A failed breakout with four units usually costs this much, about 2.5R.

### A big profit that slipped away

![Brent trade that was up about 9R and closed at a small loss](images/trade-04-gave-it-back.png)

This sell was up about 9R at its best, the most of any trade that ended as a loss. Price bounced back to the trailing stop, and overnight fees of 1.3R turned a small win into a small loss.

### The worst loss

![Gold trade that lost 9.6R on a weekend gap](images/trade-05-worst-loss.png)

All four units were bought on a Friday afternoon, and the week closed just above the stop. Gold opened far lower on Monday, past the stop, so the trade closed at the first price available. A stop can’t protect you while the market is shut.

## Winning trades

These are the best trades in each market. All three filled four units within four hours, then price kept going without falling back to the stop.

### Gold: +44.4R

![Gold's best trade, a sell in March 2026](images/trade-06-best-gold.png)

The price went sideways for two days in the middle of this sell. The stop stayed where it was, which kept the trade open for the big fall that followed.

### Bitcoin: +39.2R

![Bitcoin's best trade, a buy in January 2023](images/trade-07-best-bitcoin.png)

All four units were in within a minute. Price then went sideways for most of a day, a little above the stop, before most of the profit came in a few hours.

### Brent: +56.5R

![Brent's best trade, a buy in March 2026](images/trade-08-best-brent.png)

This is the biggest win of all 2,164. Brent jumped over a weekend in the trade’s favour, the opposite of the worst loss above.

## Every trade on the price chart

There is one picture for each market and year, with one panel a quarter: [gold](#gold-trades), [Bitcoin](#bitcoin-trades) and [Brent](#brent-trades). Blue lines are wins and orange lines are losses, drawn from entry to exit.

The pattern is the same in all three. Small orange losses bunch up while price moves sideways, and long blue wins appear when it starts to run.

## Patterns worth studying

- **Winners fill all four units.** 423 of the 424 wins did. Of the 998 trades that never got that far, only one won.
- **Losses are quick and wins are slow.** The middle loss lasted 5 hours and the middle win lasted 36 hours. 90% of losing trades closed within a day.
- **Every big win gives some back.** The stop trails 2R behind on each of four units, so a full position hands back about 8R from its best point. The middle win reached about 14.7R and kept 6.6R.
- **A trade that gets well ahead usually wins.** 428 trades were up 8R or more at some point, and 98% of them closed with a profit.
- **A few trades carry everything.** Without the best 30 trades, about 1% of them, the result falls from +497R to −458R. Skipping trades by hand risks missing those.
- **Buying did far better than selling.** Buys made +664R and sells lost 168R. Gold doubled and Bitcoin rose about 180% over these years, so this may be the market rather than the rules.
- **Weekend gaps cause the worst losses.** Three of the five biggest losses closed at Monday’s open, past their stops. Gaps can help too, as in Brent’s best trade.
- **Long bad spells are normal.** The longest losing run was 29 trades in a row. The deepest fall was 135R, from April to August 2023.

## What this backtest can’t tell you

- **It isn’t proof.** The t-statistic, which measures how hard a result is to explain by luck, is 1.8. The usual bar is 2.
- **These years aren’t unseen.** Earlier Turtle tests already used them. The demo bot now trades these 55-hour rules, and only its trades can give new evidence.
- **Real fills will be worse.** The backtest charges spread, commission and overnight fees, but assumes stops fill exactly at their price unless the market gaps. With wider spreads, the average trade since March 2021 falls from +0.14R to +0.03R.
- **Some overnight fees are missing.** The code counts at most four nights, and 66 of these trades were held longer.
- **The patterns above were found by looking back.** They explain these trades. A new rule based on them would need its own test on new data.

## How this was made

The trades come from the simulator in [`turtle.py`](../../../strategies/turtle.py), with its 55-hour entry and a 4 ATR trailing stop. Times are broker server time.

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
