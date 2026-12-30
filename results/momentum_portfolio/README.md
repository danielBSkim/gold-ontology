# Intraday momentum across markets: selection, costs and out-of-sample evidence from a portfolio of day-trading rules

**Daniel Byung Soo Kim**, BSc Economics, University of Westminster

December 2026 · [PDF version](momentum_portfolio.pdf) · [Code](../../strategies/momentum_portfolio)

## Abstract

This paper tests whether simple rules that join an existing intraday price move, and close the same day, earn money after trading costs. The rules cover equity indices, gold, Bitcoin and currencies. A mechanical procedure searches 5,774 groups of settings on 24 markets using prices from 2016 to 2023, selects 18 systems, and fixes the list before their 2024 to 2026 results are opened. The equal-risk portfolio of all 18 has an annualised Sharpe ratio of 1.29 after costs in 2024 to 2026 (t = 2.28; 95% bootstrap interval 0.18 to 2.28), against 2.42 in the selection period. Fourteen of the 18 systems are profitable in the later period. When the same search is run on price histories with their direction randomised, it finds 1 to 9 groups that pass the first statistical filter, against 147 in the real data. The evidence supports a real intraday momentum effect, but a weaker one than the selection period suggests. The result is sensitive to costs and depends on a few large days: one day of official currency intervention supplies about a quarter of the evaluation-period profit. A trading program that uses the same rules one candle at a time reproduces 99.85% of the backtest trades. The program runs only in a practice mode that cannot place orders.

## 1. Introduction

Intraday momentum is the tendency of a price move early in the day to continue later the same day. Gao, Han, Li and Zhou (2018) show that the first half-hour return of the S&P 500 exchange-traded fund predicts its last half-hour return. Baltussen, Da, Lammers and Martens (2021) find related behaviour in more than 60 futures markets from 1974 to 2020 and link it to hedging by option dealers and leveraged funds. Zarattini, Aziz and Barbon (2024) turn the idea into a trading rule for the same fund and report a Sharpe ratio of 1.33 after costs from 2007 to early 2024. At horizons of months rather than hours, Moskowitz, Ooi and Pedersen (2012) document time-series momentum across asset classes.

Two problems make such results hard to trust in practice. The first is selection: when many rules are tried, some look good by luck (Harvey, Liu and Zhu, 2016; Bailey and López de Prado, 2014). The second is cost: a rule that trades daily pays the bid-ask spread hundreds of times a year.

This project asks one question. **Does a portfolio of intraday momentum rules, chosen by a fixed procedure on one period, make money after realistic costs in a later period?** It makes three practical contributions:

1. a selection procedure that judges families of settings by their average, not their best member;
2. a control experiment that runs the entire search on prices with no direction to find;
3. a working program that uses the same rules in real time, tested against the backtest trade by trade.

## 2. Data

The prices are five-minute candles with recorded spreads from one retail broker's MetaTrader 5 feed. They cover 24 markets: nine equity indices from the United States, Europe and Asia, nine currency pairs, gold, silver, two crude oils and two cryptocurrencies. The sample starts in 2016, or in the first year available for the market, and ends in December 2026. Before 2018, only 30-minute candles exist for several indices and gold, so rules on 5 and 15-minute candles start later in those markets.

The data belong to the broker and are not republished here. Figures therefore show distances in *normal days* instead of prices. For market $m$ on day $d$, one normal day is

$$\sigma_{m,d} = \mathrm{sd}\left(r_{m,d-20},\dots,r_{m,d-1}\right),$$

where $r$ is the daily log price change. It uses only days that have already ended.

## 3. Method

### 3.1 Trading rules

Every rule follows the same template. A signal from completed candles opens a position in the direction of the move at the next candle's opening price. Each system takes at most one trade a day. The position closes at a stop loss or at a fixed time before the session ends, so nothing is held overnight. Twelve signal families were searched. Seven appear in the final list:

| Signal | A trade opens in the direction of the move when |
|---|---|
| Stretch | the price is more than 0.4 normal days from the day's average price |
| Big candle | a candle is over 2.5 times its usual range, and at least 60% of it is body |
| Four in a row | four candles in a row close in the same direction |
| Band ride | the price closes outside a 20-candle, two-standard-deviation Bollinger band |
| Breakout | the price closes beyond the range of the last 24 candles |
| Squeeze breakout | the same, but only when that range is unusually narrow for the market |
| Opening range | the price closes outside the range of the session's first 30 minutes |

A signal may also need one condition: the 20-day trend agrees, volatility is low against the past year, or the previous day was quiet.

### 3.2 Costs

Each round trip pays the recorded spread, with a minimum floor for each market, plus an allowance for commission and slippage. If a stop is jumped by a gap, the exit uses the worse opening price. All results are after these costs unless stated otherwise. Tests at 1.5 and 2 times the costs are reported because live execution may be worse.

### 3.3 Selection

The selection uses data up to the end of 2023 and has four steps.

1. Settings are grouped by market, signal family, candle size, condition and time window. A group holds 8 to 32 variants that differ only in signal threshold, stop distance and trailing stop.
2. Each group is judged by the **average** daily result of all its variants. It must have at least 120 trades, a t-statistic of at least 2, a profit in both halves of the period, and a profit with costs 50% higher.
3. Up to two groups per market are kept. They must use different signals, and their daily results must correlate below 0.5.
4. The variant that is traded is the one that moves most like its group's average, not the most profitable one.

Judging groups instead of single variants makes it harder for one lucky setting to be chosen. The procedure produced 18 systems from 13 markets. The list was written down before the 2024 to 2026 results of these systems were calculated. No system was then removed from the headline portfolio.

### 3.4 Portfolio and inference

Each system risks the same amount per normal day of movement. The portfolio is scaled so that its volatility in the selection period is 10% a year, and the same scale is used afterwards. Returns are added, not compounded. Sharpe ratios are annualised with 252 days. Confidence intervals come from a moving-block bootstrap with blocks of 20 days and 10,000 draws.

## 4. Results

### 4.1 Portfolio

Results are also given in R, where 1R is the distance from the entry to the stop: a trade that is stopped out at its stop price loses 1R before costs. *Reward to risk* is the average winning trade divided by the average losing trade. There is no fixed profit target, so it is measured, not planned.

*Table 1. Overall results of all 18 systems together, after costs.*

| Measure | Selection, 2016-2023 | Evaluation, 2024-2026 |
|:---|---:|---:|
| **Trades** | | |
| Number of trades | 8,220 | 3,709 |
| Trades per week | 20 | 24 |
| Win rate | 42.8% | 40.2% |
| Win rate needed to break even | 36.1% | 37.0% |
| Reward to risk (average win ÷ average loss) | 1.77 | **1.70** |
| Average winning trade | +1.56R | +1.49R |
| Average losing trade | -0.89R | -0.88R |
| Average trade | +0.16R | +0.08R |
| Total | +1,326R | +284R |
| Profit factor | 1.32 | 1.15 |
| **Portfolio** | | |
| Return per year | 24.2% | 13.6% |
| Volatility per year | 10.0% | 10.5% |
| Sharpe ratio | 2.42 | **1.29** |
| 95% bootstrap interval | 1.96 to 2.91 | 0.18 to 2.28 |
| t-statistic | 6.98 | 2.28 |
| Largest drawdown | 6.2% | 11.0% |
| Profitable months | 83% | 64% |
| Worst month / best month | -2.9% / +9.0% | -6.3% / +13.1% |
| Worst day / best day | -1.4% / +6.8% | -1.1% / +10.3% |
| Longest run of losing days | 11 | 9 |

The Sharpe ratio roughly halves outside the selection period, and the average profit per trade falls from 0.067 to 0.031 normal days. This is the usual sign of selection bias, so the selection-period figures should not be read as an expected return. In the evaluation period the systems lose more often than they win. They profit because the average win is 1.7 times the average loss, which puts the break-even win rate at 37% against the 40% achieved. That margin of three points is thin.

![Cumulative return and drawdown](figures/fig1_equity.png)

*Figure 1. Sum of daily returns, not compounded, and drawdown. The shaded area is the evaluation period.*

![Return by year](figures/fig2_years.png)

*Figure 2. Return by calendar year. Every year is positive, but 2024 only slightly.*

### 4.2 Individual systems

Fourteen of the 18 systems make money in the evaluation period, and four lose. The average correlation between two systems' daily results is 0.05 and the portfolio's correlation with the Nasdaq 100 is -0.08, so most of the benefit comes from combining weak, nearly independent sources. No single system is strong enough to rely on alone.

*Table 2. Results of each system in the evaluation period, 2024 to 2026, after costs. Return is the total over the three years at the portfolio's position size.*

| System | Trades | Win rate | Reward to risk | Profit factor | Average trade | Total | Return | Sharpe | Largest drawdown |
|:---------------|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| DAX, four in a row | 758 | 41% | 1.73 | 1.18 | +0.10R | +75R | +10.9% | 1.02 | 2.4% |
| Nasdaq 100, big candle | 286 | 44% | 1.73 | 1.36 | +0.17R | +49R | +7.2% | 1.03 | 2.5% |
| DAX, band ride | 232 | 42% | 1.96 | 1.41 | +0.21R | +49R | +7.2% | 1.13 | 1.6% |
| Nasdaq 100, stretch | 340 | 45% | 1.57 | 1.27 | +0.13R | +46R | +6.6% | 0.97 | 3.0% |
| GBP/USD, opening range | 226 | 42% | 1.59 | 1.17 | +0.10R | +22R | +3.2% | 0.55 | 2.9% |
| Dow, breakout | 178 | 35% | 2.27 | 1.22 | +0.07R | +12R | +2.6% | 0.54 | 2.3% |
| Gold, stretch | 183 | 39% | 1.84 | 1.16 | +0.10R | +18R | +2.6% | 0.44 | 3.1% |
| EUR/USD, four in a row | 67 | 48% | 1.62 | 1.48 | +0.26R | +17R | +2.5% | 0.74 | 1.5% |
| USD/JPY, stretch | 300 | 37% | 1.80 | 1.07 | +0.04R | +12R | +1.8% | 0.22 | 3.5% |
| S&P 500, stretch | 320 | 44% | 1.36 | 1.07 | +0.03R | +11R | +1.6% | 0.28 | 4.2% |
| Bitcoin, stretch | 316 | 40% | 1.59 | 1.07 | +0.03R | +11R | +1.6% | 0.20 | 3.2% |
| GBP/JPY, big candle | 24 | 25% | 3.95 | 1.32 | +0.25R | +6R | +0.9% | 0.24 | 1.3% |
| USD/JPY, big candle | 125 | 33% | 2.19 | 1.07 | +0.04R | +5R | +0.7% | 0.12 | 1.8% |
| EUR/JPY, big candle | 57 | 42% | 1.56 | 1.14 | +0.07R | +4R | +0.6% | 0.15 | 1.7% |
| USD/CHF, big candle | 63 | 40% | 1.37 | 0.90 | -0.02R | -1R | -0.4% | -0.17 | 1.7% |
| S&P 500, four in a row | 97 | 37% | 1.29 | 0.76 | -0.14R | -14R | -2.0% | -0.65 | 2.8% |
| GBP/USD, big candle | 68 | 25% | 1.89 | 0.63 | -0.27R | -19R | -2.7% | -0.86 | 3.1% |
| Russell 2000, squeeze breakout | 69 | 26% | 1.61 | 0.57 | -0.29R | -20R | -2.9% | -1.04 | 4.2% |
| **All 18 together** | **3,709** | **40%** | **1.70** | **1.15** | **+0.08R** | **+284R** | **+42.1%** | **1.29** | **11.0%** |

![Sharpe ratio of each system](figures/fig3_systems.png)

*Figure 3. Sharpe ratio of each system in the two periods.*

### 4.3 Robustness

**Costs.** The evaluation-period Sharpe ratio falls as costs rise:

| Costs | Sharpe ratio | t-statistic | 95% interval |
|---|---:|---:|---:|
| As recorded | 1.29 | 2.28 | 0.18 to 2.28 |
| 1.5 times | 0.99 | 1.74 | -0.18 to 2.00 |
| 2 times | 0.69 | 1.21 | -0.55 to 1.72 |

At 1.5 times the recorded costs the result is no longer significant at the 5% level.

**Dependence on large days.** On 30 April 2026 the four yen systems were positioned for a stronger yen when Japan's Ministry of Finance bought 6.28 trillion yen (Ministry of Finance, 2026). That day alone returned 10.3%, about a quarter of the three-year profit. Without it the Sharpe ratio is 1.18; without the five best days it is 0.85, and without the ten best it is 0.48. Large gains with small, frequent losses are normal for momentum rules, but they mean that the average depends on rare events.

**Control experiment.** The full selection was repeated on five artificial histories. In each one, every five-minute candle is flipped up or down at random. This keeps the volatility pattern and the costs but removes any direction to find. The real data gave 147 groups with a t-statistic of 2 or more, and 18 systems. The artificial data gave 7, 1, 6, 9 and 1 groups and 3, 1, 1, 3 and 1 systems. The search does not manufacture results of this size from noise alone.

**Independent check.** Four systems were programmed a second time with no shared code. The two versions agreed on every trade from 2023 to 2026.

### 4.4 Example trades

Figure 4 shows three winners and three losers from the evaluation period. To avoid showing only flattering cases, each example was chosen by rule: it is the trade whose result is closest to that system's median winner or median loser.

![Six example trades](figures/fig4_examples.png)

*Figure 4. Example trades, in normal days from the entry price. White candles rose and grey candles fell. Times are New York, or Berlin for the DAX.*

## 5. Implementation

The program in [`strategies/momentum_portfolio`](../../strategies/momentum_portfolio) runs the 14 systems that were profitable in both periods. Dropping the other four uses hindsight, so the 14-system Sharpe ratio for 2024 to 2026 (1.61) is **not** an estimate of future performance. The 18-system figure is the fair one.

The program receives one candle at a time and cannot see later data. Two tests were made:

- **Replay.** Feeding it every five-minute candle since 2016 reproduced 10,881 of the 10,897 backtest trades (99.85%) with the same result. The remaining 16 come from the first weeks of 2016 and from incomplete days.
- **Live loop.** A simulated two-week run, with a stop and restart in the middle, produced the same 49 trades as the replay.

The program contains no code that can place an order. It records the trades it would have made, together with the quoted price at that moment, so that the cost assumptions can be checked against live quotes.

## 6. Limitations

- **The evaluation period is not fully clean.** An earlier, wider search by the same author, with about 12 million tests, had already used 2025 and 2026 data and pointed towards momentum signals. The 18 systems and their settings were chosen without 2024 to 2026 data, but the choice of signal type was not. A forward test is the only clean remaining evidence.
- **An older check disagrees.** An earlier test of a related dollar-yen big-candle rule on prices before June 2018 found no profit (958 trades, t = -0.57). Some of these effects may be recent.
- **Three years is short.** The bootstrap interval runs from 0.18 to 2.28. It excludes zero but is wide.
- **One broker.** Spreads, trading hours and candles come from a single retail feed. Results may differ elsewhere.
- **Execution is simulated.** Entries use the candle's opening price. Slippage in fast markets, such as the intervention day, could be worse than the allowance.
- **Account size.** The smallest contract sizes fit the planned risk on an account of about £10,000, but only just for the Nasdaq, the Dow and gold. A smaller account would take more risk than planned.

## 7. Conclusion

A fixed procedure applied to 2016 to 2023 prices selected 18 intraday momentum systems. Together they stayed profitable after costs in the following three years, at about half the earlier Sharpe ratio. A control with randomised prices suggests that the selection found more than noise. The effect is modest, sensitive to costs and dependent on rare large days, so it is best described as promising and not yet proven. The next step is a forward test in practice mode, with the rules unchanged. Its rules, length and pass marks were [fixed on 30 December 2026](../../strategies/momentum_portfolio/FORWARD_TEST.md), before any forward data existed. It covers the 14 systems that the program runs and is decided after 500 weekdays, or 750 at the latest.

## References

Bailey, D. H. and López de Prado, M. (2014). The deflated Sharpe ratio: correcting for selection bias, backtest overfitting and non-normality. *Journal of Portfolio Management*, 40(5), 94-107. [SSRN](https://papers.ssrn.com/abstract=2460551)

Baltussen, G., Da, Z., Lammers, S. and Martens, M. (2021). Hedging demand and market intraday momentum. *Journal of Financial Economics*, 142(1), 377-403. [RePEc](https://ideas.repec.org/a/eee/jfinec/v142y2021i1p377-403.html)

Gao, L., Han, Y., Li, S. Z. and Zhou, G. (2018). Market intraday momentum. *Journal of Financial Economics*, 129(2), 394-414. [RePEc](https://ideas.repec.org/a/eee/jfinec/v129y2018i2p394-414.html)

Harvey, C. R., Liu, Y. and Zhu, H. (2016). … and the cross-section of expected returns. *Review of Financial Studies*, 29(1), 5-68. [NBER](https://nber.org/papers/w20592)

Ministry of Finance, Japan (2026). Foreign exchange intervention operations, April to June 2026. [Ministry of Finance](https://www.mof.go.jp/english/policy/international_policy/reference/feio/quarter/2026_2Qe.html)

Moskowitz, T. J., Ooi, Y. H. and Pedersen, L. H. (2012). Time series momentum. *Journal of Financial Economics*, 104(2), 228-250. [RePEc](https://ideas.repec.org/a/eee/jfinec/v104y2012i2p228-250.html)

Zarattini, C., Aziz, A. and Barbon, A. (2024). Beat the market: an effective intraday momentum strategy for S&P500 ETF (SPY). *Swiss Finance Institute Research Paper* 24-97. [RePEc](https://ideas.repec.org/p/chf/rpseri/rp2497.html)

## Appendix A: rules of the 18 systems

*Table 3. The fixed list, as written down before the evaluation period was opened.*

| Market | Signal | Candle | Condition | Window | Stop |
|---|---|---|---|---|---:|
| Nasdaq 100 | Stretch | 15 min | trend | session | 0.4 |
| Nasdaq 100 | Big candle | 60 min | none | first 2h | 0.4 |
| S&P 500 | Four in a row | 30 min | low volatility | first 2h | 0.4 |
| S&P 500 | Stretch | 60 min | trend | session | 0.4 |
| Dow | Breakout | 15 min | low volatility | first 2h | 0.6 (trailing 0.5) |
| Russell 2000 | Squeeze breakout | 30 min | low volatility | session | 0.4 |
| DAX | Band ride | 30 min | trend | first 2h | 0.4 |
| DAX | Four in a row | 5 min | none | session | 0.4 |
| Gold | Stretch | 15 min | low volatility | session | 0.4 |
| Bitcoin | Stretch | 15 min | low volatility | session | 0.4 |
| EUR/USD | Four in a row | 30 min | quiet day | first 2h | 0.4 |
| USD/JPY | Big candle | 30 min | low volatility | session | 0.4 |
| USD/JPY | Stretch | 30 min | low volatility | session | 0.4 |
| GBP/USD | Opening range | 5 min | quiet day | session | 0.4 |
| GBP/USD | Big candle | 5 min | quiet day | first 2h | 0.4 |
| USD/CHF | Big candle | 60 min | low volatility | session | 1 (trailing 0.5) |
| EUR/JPY | Big candle | 60 min | quiet day | session | 0.4 |
| GBP/JPY | Big candle | 30 min | quiet day | first 2h | 0.4 |

Entries are allowed from 09:30 to 15:00 New York for US indices and Bitcoin, 09:00 to 16:30 Berlin for the DAX, and 03:00 to 12:00 New York for gold and currencies; systems marked "first 2h" only trade in the first two hours. Positions still open one hour after the last entry time are closed. Stops are in normal days.

## Appendix B: results in the selection period

*Table 4. Results of each system from 2016 to 2023, the years used to choose it. They are better than can be expected in future.*

| System | Trades | Win rate | Reward to risk | Profit factor | Average trade | Total | Return | Sharpe | Largest drawdown |
|:---------------|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Bitcoin, stretch | 522 | 44% | 2.16 | 1.71 | +0.33R | +170R | +24.9% | 1.15 | 2.1% |
| Nasdaq 100, big candle | 705 | 43% | 1.72 | 1.32 | +0.17R | +116R | +17.0% | 0.97 | 3.6% |
| S&P 500, stretch | 764 | 45% | 1.55 | 1.27 | +0.13R | +103R | +15.0% | 0.83 | 3.2% |
| DAX, four in a row | 1,520 | 39% | 1.77 | 1.12 | +0.07R | +102R | +14.8% | 0.59 | 4.2% |
| Nasdaq 100, stretch | 715 | 45% | 1.58 | 1.27 | +0.14R | +99R | +14.4% | 0.89 | 2.4% |
| USD/JPY, stretch | 642 | 42% | 1.70 | 1.25 | +0.14R | +88R | +12.8% | 0.79 | 3.0% |
| DAX, band ride | 514 | 42% | 1.80 | 1.31 | +0.16R | +85R | +12.4% | 0.77 | 3.7% |
| Dow, breakout | 511 | 46% | 1.62 | 1.39 | +0.10R | +52R | +11.4% | 0.98 | 1.6% |
| S&P 500, four in a row | 268 | 44% | 1.96 | 1.52 | +0.28R | +76R | +11.1% | 0.80 | 1.6% |
| GBP/USD, opening range | 358 | 41% | 1.95 | 1.35 | +0.20R | +71R | +10.3% | 0.96 | 2.3% |
| USD/JPY, big candle | 314 | 48% | 1.50 | 1.40 | +0.19R | +59R | +8.7% | 0.87 | 2.8% |
| Russell 2000, squeeze breakout | 200 | 48% | 1.72 | 1.56 | +0.27R | +54R | +7.8% | 0.85 | 1.3% |
| GBP/USD, big candle | 123 | 44% | 2.27 | 1.78 | +0.43R | +53R | +7.7% | 1.02 | 1.3% |
| GBP/JPY, big candle | 164 | 43% | 2.15 | 1.60 | +0.32R | +52R | +7.6% | 0.81 | 0.8% |
| EUR/USD, four in a row | 173 | 46% | 1.81 | 1.55 | +0.30R | +52R | +7.5% | 0.79 | 1.2% |
| Gold, stretch | 452 | 35% | 2.18 | 1.16 | +0.10R | +47R | +6.8% | 0.42 | 3.1% |
| USD/CHF, big candle | 144 | 48% | 1.84 | 1.70 | +0.11R | +16R | +5.8% | 0.99 | 1.4% |
| EUR/JPY, big candle | 131 | 50% | 1.57 | 1.59 | +0.25R | +32R | +4.7% | 0.90 | 1.2% |
| **All 18 together** | **8,220** | **43%** | **1.77** | **1.32** | **+0.16R** | **+1,326R** | **+200.7%** | **2.42** | **6.2%** |

*This is a research project, not financial advice. Past results, simulated or real, do not guarantee future results.*
