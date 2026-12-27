# Monte Carlo test of the 55-hour Turtle: rules fixed before running (27 Dec 2026)

Input: the 2,164 backtest trades opened 1 Jan 2023 to 19 Dec 2026 (gold, Bitcoin, Brent), result in R after costs.
R = what one unit loses at its first stop. One trade = the whole position (up to four units), so linked units stay together.

Already known before writing this: total +497R, t about 1.8, and the best 30 trades carry the profit.
This is a stress test of old results. It is not unseen data and cannot prove the system works.

1. **Main simulation.** 10,000 simulated histories, each built by drawing blocks of 4 calendar weeks at random, with
   replacement, from the real history. All three markets stay together in a block, so losing spells and links between
   markets are kept. Lengths: one year (52 weeks) and the full history. Trades are placed by closing time.
2. **Same trades, new order.** 10,000 shuffles of the weeks. The total stays the same; only the worst drop changes.
3. **Luck check.** The same simulation with the average weekly result set to zero. How often does a system with no edge
   make at least the real total?
4. **Weaker future.** The same simulation with half the average weekly result removed.
5. **Account.** Compounded one-year paths at (a) 1% risk per unit everywhere and (b) 2% on gold, 1% on the others, which is
   about what the small demo account really does. Shown for the backtest's edge and for half of it.
6. **Robustness.** Repeat 1 and 3 with blocks of 1 and 13 weeks. Nothing is picked from these.

**Verdict, fixed now**
- "Edge survives" only if fewer than 2.5% of no-edge histories reach the real total AND fewer than 2.5% of main
  full-length histories lose money.
- "Risk is acceptable at current sizes" only if fewer than 10% of one-year paths in (b) ever fall 50% from a peak.

Limits: drops are measured on closed trades, so dips in open trades are missed. Exact lot rounding is not modelled.
