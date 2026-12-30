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

| All 18 systems, after costs | Selection, 2016-2023 | Evaluation, 2024-2026 |
|---|---:|---:|
| Return per year | 24.2% | 13.6% |
| Volatility per year | 10.0% | 10.5% |
| Sharpe ratio | 2.42 | **1.29** |
| 95% bootstrap interval | 1.96 to 2.91 | 0.18 to 2.28 |
| t-statistic | 6.98 | 2.28 |
| Largest drawdown | 6.2% | 11.0% |
| Profitable months | 83% | 64% |
| Trades | 8,220 | 3,709 |
| Winning trades | 42.8% | 40.2% |
| Profit factor per trade | 1.32 | 1.15 |

The Sharpe ratio roughly halves outside the selection period, and the average profit per trade falls from 0.067 to 0.031 normal days. This is the usual sign of selection bias, so the selection-period figures should not be read as an expected return. In the evaluation period the systems lose more often than they win, but the average win is 1.7 times the average loss.

![Cumulative return and drawdown](figures/fig1_equity.png)

*Figure 1. Sum of daily returns, not compounded, and drawdown. The shaded area is the evaluation period.*

![Return by year](figures/fig2_years.png)

*Figure 2. Return by calendar year. Every year is positive, but 2024 only slightly.*

### 4.2 Individual systems

Fourteen of the 18 systems make money in the evaluation period, and four lose. The average correlation between two systems' daily results is 0.05 and the portfolio's correlation with the Nasdaq 100 is -0.08, so most of the benefit comes from combining weak, nearly independent sources. No single system is strong enough to rely on alone.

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

A fixed procedure applied to 2016 to 2023 prices selected 18 intraday momentum systems. Together they stayed profitable after costs in the following three years, at about half the earlier Sharpe ratio. A control with randomised prices suggests that the selection found more than noise. The effect is modest, sensitive to costs and dependent on rare large days, so it is best described as promising and not yet proven. The next step is a forward test in practice mode, with the rules unchanged.

## References

Bailey, D. H. and López de Prado, M. (2014). The deflated Sharpe ratio: correcting for selection bias, backtest overfitting and non-normality. *Journal of Portfolio Management*, 40(5), 94-107. [SSRN](https://papers.ssrn.com/abstract=2460551)

Baltussen, G., Da, Z., Lammers, S. and Martens, M. (2021). Hedging demand and market intraday momentum. *Journal of Financial Economics*, 142(1), 377-403. [RePEc](https://ideas.repec.org/a/eee/jfinec/v142y2021i1p377-403.html)

Gao, L., Han, Y., Li, S. Z. and Zhou, G. (2018). Market intraday momentum. *Journal of Financial Economics*, 129(2), 394-414. [RePEc](https://ideas.repec.org/a/eee/jfinec/v129y2018i2p394-414.html)

Harvey, C. R., Liu, Y. and Zhu, H. (2016). … and the cross-section of expected returns. *Review of Financial Studies*, 29(1), 5-68. [NBER](https://nber.org/papers/w20592)

Ministry of Finance, Japan (2026). Foreign exchange intervention operations, April to June 2026. [Ministry of Finance](https://www.mof.go.jp/english/policy/international_policy/reference/feio/quarter/2026_2Qe.html)

Moskowitz, T. J., Ooi, Y. H. and Pedersen, L. H. (2012). Time series momentum. *Journal of Financial Economics*, 104(2), 228-250. [RePEc](https://ideas.repec.org/a/eee/jfinec/v104y2012i2p228-250.html)

Zarattini, C., Aziz, A. and Barbon, A. (2024). Beat the market: an effective intraday momentum strategy for S&P500 ETF (SPY). *Swiss Finance Institute Research Paper* 24-97. [RePEc](https://ideas.repec.org/p/chf/rpseri/rp2497.html)

## Appendix: the 18 systems

| Market | Signal | Candle | Condition | Window | Stop | Trades 24-26 | PF 24-26 | SR 16-23 | SR 24-26 |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| Nasdaq 100 | Stretch | 15 min | trend | session | 0.4 | 340 | 1.27 | 0.89 | 0.97 |
| Nasdaq 100 | Big candle | 60 min | none | first 2h | 0.4 | 286 | 1.36 | 0.97 | 1.03 |
| S&P 500 | Four in a row | 30 min | low volatility | first 2h | 0.4 | 97 | 0.76 | 0.80 | -0.65 |
| S&P 500 | Stretch | 60 min | trend | session | 0.4 | 320 | 1.07 | 0.83 | 0.28 |
| Dow | Breakout | 15 min | low volatility | first 2h | 0.6 (trailing 0.5) | 178 | 1.22 | 0.98 | 0.54 |
| Russell 2000 | Squeeze breakout | 30 min | low volatility | session | 0.4 | 69 | 0.57 | 0.85 | -1.04 |
| DAX | Band ride | 30 min | trend | first 2h | 0.4 | 232 | 1.41 | 0.77 | 1.13 |
| DAX | Four in a row | 5 min | none | session | 0.4 | 758 | 1.18 | 0.59 | 1.02 |
| Gold | Stretch | 15 min | low volatility | session | 0.4 | 183 | 1.16 | 0.42 | 0.44 |
| Bitcoin | Stretch | 15 min | low volatility | session | 0.4 | 316 | 1.07 | 1.15 | 0.20 |
| EUR/USD | Four in a row | 30 min | quiet day | first 2h | 0.4 | 67 | 1.48 | 0.79 | 0.74 |
| USD/JPY | Big candle | 30 min | low volatility | session | 0.4 | 125 | 1.07 | 0.87 | 0.12 |
| USD/JPY | Stretch | 30 min | low volatility | session | 0.4 | 300 | 1.07 | 0.79 | 0.22 |
| GBP/USD | Opening range | 5 min | quiet day | session | 0.4 | 226 | 1.17 | 0.96 | 0.55 |
| GBP/USD | Big candle | 5 min | quiet day | first 2h | 0.4 | 68 | 0.63 | 1.02 | -0.86 |
| USD/CHF | Big candle | 60 min | low volatility | session | 1 (trailing 0.5) | 63 | 0.90 | 0.99 | -0.17 |
| EUR/JPY | Big candle | 60 min | quiet day | session | 0.4 | 57 | 1.14 | 0.90 | 0.15 |
| GBP/JPY | Big candle | 30 min | quiet day | first 2h | 0.4 | 24 | 1.32 | 0.81 | 0.24 |

Entries are allowed from 09:30 to 15:00 New York for US indices and Bitcoin, 09:00 to 16:30 Berlin for the DAX, and 03:00 to 12:00 New York for gold and currencies; systems marked "first 2h" only trade in the first two hours. Positions still open one hour after the last entry time are closed. Stops are in normal days. SR is the annualised Sharpe ratio after costs, PF the profit factor.

*This is a research project, not financial advice. Past results, simulated or real, do not guarantee future results.*
