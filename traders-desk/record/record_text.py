"""The words and hand-copied numbers for the Track record. Sources are named beside each system."""

G = "promising", "little", "failed"
Y7 = "2020 to 2026"


def pf(hit, rr):
    return hit * rr / (1 - hit)


def T7(sharpe, t, n, hit, rr, before):
    return dict(sharpe=sharpe, t=t, n=n, hit=hit, rr=rr, pf=pf(hit, rr), before=before)


def build(o):
    S = o["S"]
    systems = [
        dict(id="squeeze", name="Squeeze breakout, 3R target", test="Test 7", group="promising", style="Breakout", markets="Six markets, daily", years=Y7, seen="Rules fixed before testing",
             tries="Best of 6 systems", m=dict(T7(.92, 2.5, 134, .43, 2.24, .21), avg=.41, unit="R", **S["squeeze"]), sketch="breakout",
             idea="Wait for an unusually quiet spell, then join the first daily close outside the last 20 days' range, on the side of the 200-day average. Stop 1.5 ATR, target 4.5 ATR.",
             checks=[["Sharpe 1.0 or more", False, "0.92"], ["t of 2.4 or more", True, "2.5"], ["Hit rate 45% or more", False, "43%"], ["Wins 1.5 times losses", True, "2.24"], ["Positive before 2020", True, "Sharpe 0.21, weak"],
                     ["Luck check, Monte Carlo", None, "Luck alone gets this far 0.7% of the time. It was the best of six systems, which makes a lucky result about six times more likely."]],
             more=[["Same dates as the Turtle, from March 2021 (gold, Bitcoin, Brent)", ["", "Squeeze", "Turtle, 55-hour"], [["Trades", "54", "3,150"], ["Hit rate", "40.7%", "19.3%"], ["Reward to risk", "2.79", "4.55"], ["Profit factor", "1.92", "1.09"], ["Sharpe", "0.85", "0.62"], ["t", "2.1", "1.4"]],
                    "Those three markets were picked after seeing the results, so this comparison flatters the squeeze."]],
             lesson="The closest of six daily systems to passing. Five of six markets and six of seven years made money, but gold made almost half of it and it was weak before 2020.",
             next="It trades about 19 times a year, so it needs a forward test that runs for years, or more markets.", pics=[["squeeze.png", "How a squeeze breakout trade works"]]),
        dict(id="t24", name="Turtle, 24-hour", test="Test 6", group="promising", style="Trend following", markets="Gold, Bitcoin, Brent, hourly", years="2023 to 2026", seen="Not unseen data", tries="One of 4 entry lengths tried",
             m=dict(S["t24"], unit="R"), sketch="trend",
             idea="Buy a break of the last 24 hours' high, or sell a break of the low. Add up to four units as it moves your way, then trail a stop 4 ATR behind the best price.",
             checks=[["Luck check, Monte Carlo", True, "Luck alone reaches +591R 2.3% of the time (limit 2.5%). A narrow pass, and it fails with one-week blocks."], ["Four-year histories that lose", True, "1.8% (limit 2.5%)"],
                     ["Account risk at the bot's sizes", False, "Nearly 100% of simulated years halve the account from a peak (limit 10%)"], ["Better than 55 hours", False, "Won on 4 of 5 fixed measures. All 5 were needed."]],
             more=[["Chance the account halves within a year, by risk per unit", ["Risk per unit", "If the edge continues", "If half the edge is gone"], [["0.1%", "0.0%", "0.0%"], ["0.25%", "1.1%", "4.8%"], ["0.5%", "39%", "59%"], ["0.75%", "83%", "93%"], ["1%", "98%", "99.5%"]], "Worked out after seeing the main result, so treat it as a guide."],
                   ["24 against 55 hours, March 2021 to December 2026", ["", "24 hours", "55 hours"], [["Positions", "4,250", "3,150"], ["Average result", "+0.18R", "+0.14R"], ["Average, 2021 to 2023", "+0.14R", "+0.02R"], ["Average, 2024 on", "+0.22R", "+0.25R"], ["Sharpe", "1.04", "0.62"], ["Largest fall", "139R", "164R"]], "Entries of 36 and 80 hours also beat 55, so nothing points to 24 in particular."]],
             lesson=f"Four in five trades lose and a few huge winners pay for everything: without the best 30 trades it made -406R. Buys made +{S['t24']['buys']:.0f}R and sells lost {-S['t24']['sells']:.0f}R.",
             next="Built as a demo bot, planned for late January 2027 after a month of the 55-hour bot.", pics=[["turtle.png", "How a Turtle trade works"], ["mc24.png", "Monte Carlo, 24-hour Turtle"]]),
        dict(id="t55", name="Turtle, 55-hour", test="Test 6", group="promising", style="Trend following", markets="Gold, Bitcoin, Brent, hourly", years="2023 to 2026", seen="Not unseen data", tries="Best of 8 versions",
             m=dict(S["t55"], unit="R"), sketch="trend", live=True,
             idea="The same as the 24-hour Turtle, but it waits for a break of the last 55 hours' high or low. This is the bot on your demo account.",
             checks=[["Luck check, Monte Carlo", False, "Luck alone reaches +497R 3.3% of the time (limit 2.5%). A narrow fail."], ["Four-year histories that lose", False, "2.8% (limit 2.5%)"],
                     ["Account risk at the bot's sizes", False, "99% of simulated years halve the account from a peak (limit 10%)"], ["Forward test", None, "Running since 21 December 2026. It is judged after 1,000 closed positions."]],
             more=[["Chance the account halves within a year, by risk per unit", ["Risk per unit", "If the edge continues", "If half the edge is gone"], [["0.1%", "0.0%", "0.0%"], ["0.25%", "0.5%", "2.3%"], ["0.5%", "26%", "45%"], ["0.75%", "68%", "83%"], ["1%", "92%", "97%"]], "Worked out after seeing the main result, so treat it as a guide."],
                   ["By timeframe, gold, 2018 to 2026 (original Turtle exits)", ["Candles", "20-candle entry", "55-candle entry"], [["1 minute", "−0.76R", "−0.89R"], ["5 minutes", "−0.20R", "−0.24R"], ["15 minutes", "−0.08R", "−0.01R"], ["30 minutes", "+0.02R", "+0.22R"], ["1 hour", "+0.27R", "+0.46R"], ["4 hours", "+0.30R", "+0.57R"]], "Average a position after costs. The rules need slow candles: costs and noise eat the fast ones."],
                   ["By market, 4 ATR trailing stop, held overnight", ["Market", "Average"], [["Gold", "+0.33R"], ["Bitcoin", "+0.15R"], ["Brent", "+0.13R"], ["Silver", "+0.03R"], ["Nasdaq, from March 2021", "+0.15R (t 0.8, lost in 2025 and 2026)"]], ""]],
             lesson=f"A small edge that repeats across markets, carried by a few big winners: without the best 30 trades it made -458R. Buys made +{S['t55']['buys']:.0f}R and sells lost {-S['t55']['sells']:.0f}R.",
             next="Leave the forward test alone. The size is the weak point: 0.25% a unit looked survivable, 1% to 2% didn't.", pics=[["turtle.png", "How a Turtle trade works"], ["mc55.png", "Monte Carlo, 55-hour Turtle"]]),
        dict(id="drive", name="Open Drive, New York open momentum", test="Intraday lab", group="little", style="Breakout, same day", markets="Nasdaq and Bitcoin, 1 minute", years="2025 to 2026", seen="Unseen data", tries="3 survivors of 231 tests",
             m=dict(S["drive"], mc=dict(S["drive"]["mc"], lose_year=.26), trades="about 2.3 a day", byday=True), sketch="breakout",
             idea="From 09:30 New York, follow the Nasdaq or Bitcoin once it leaves its normal range for that time of day, or breaks its opening range. Everything is closed by 16:00.",
             checks=[["Unseen Sharpe 1.0 or more", False, "0.73"], ["Unseen t of 2 or more", False, "1.04"], ["All years t of 3 or more", True, "4.2, but this includes the years used to choose it"], ["Luck after counting 231 tests", False, "94.8% (needs 95%)"],
                     ["Works on 11 new markets", False, "All 22 tests together lost after costs (t -0.83)"], ["Profit with costs 50% higher", True, "Sharpe 0.55"], ["Account risk, Monte Carlo", True, "Under 0.1% of simulated years halve at 1% a day, 6.6% at 2%"]],
             more=[["The three parts", ["Part", "Design years, Sharpe", "Unseen 2025 to 2026, Sharpe"], [["Nasdaq, noise area", "1.03", "0.85"], ["Bitcoin, opening range breakout", "1.85", "0.51"], ["Bitcoin, noise area", "1.47", "0.29"]], "All three stayed positive on unseen data, and all three got weaker."]],
             lesson="It still made money on data it had never seen, but too little to rule out luck. The same rules then lost on 11 new markets together, so the idea works on fewer markets than hoped.",
             next="More tests on these prices would only find luck. Demo trading with locked rules is the clean way to learn more, though at this Sharpe it would take about 7 years to be sure.", pics=[["round2.png", "Round 2: the same rules on 11 new markets"], ["drive.png", "How the Nasdaq part trades"], ["mcdrive.png", "Monte Carlo, Open Drive"]]),

        dict(id="drive500", name="Open Drive with the S&P 500 added", test="Intraday lab, round 2", group="little", style="Breakout, same day", markets="Nasdaq, S&P 500 and Bitcoin, 1 minute", years="2025 to 2026", seen="Unseen data for the S&P 500 part", tries="1 of 22 new tests met the marks to join",
             m=dict(sharpe=.57, t=.81), sketch="breakout",
             idea="Open Drive plus the one new market that met the marks in the earlier years. The aim was a steadier system from one more part.",
             checks=[["Unseen Sharpe 1.0 or more", False, "0.57, down from 0.73"], ["Unseen t of 2 or more", False, "0.81, down from 1.04"], ["The new part makes money on its own", False, "Close to zero on unseen data (Sharpe 0.07)"], ["All years t of 3 or more", True, "3.92, but this includes the years used to choose it"],
                     ["Luck after counting 253 tests", False, "90.7% (needs 95%)"], ["Profit with costs 50% higher", True, "Made 1.10 for each 1 lost"], ["Account risk, Monte Carlo", True, "0.1% of simulated years halve at 1% a day, 13% at 2%"]],
             lesson="Adding a part that looked good in the earlier years made the system worse. Looking good on past data isn't enough to earn a place.", next="Dropped. Open Drive is better without it.", pics=[["round2.png", "Round 2: the same rules on 11 new markets"]]),
        dict(id="round2", name="Open Drive's rules on 11 new markets", test="Intraday lab, round 2", group="failed", style="Breakout, same day", markets="9 share indexes, Ether and US crude, 1 minute", years="2018 to 2026", seen="t covers all years, Sharpe only 2025 to 2026", tries="All 22 tests together, nothing picked",
             m=dict(sharpe=-.48, t=-.83), sketch="breakout",
             idea="The two Open Drive rules, unchanged, on markets this project had never tested: does the idea work elsewhere?",
             checks=[["All-years t of 2 or more", False, "-0.83"], ["Makes money in 2025 to 2026", False, "Sharpe -0.48"], ["Makes money before costs", True, "All 22 did in 2018 to 2023, by about as much as the costs"]],
             lesson="Fast breakouts do find a small move almost everywhere, but spread and slippage take all of it.", next="Nothing to retune. The DAX did best in 2025 to 2026 but was weak before, so choosing it now would be hindsight.", pics=[["round2.png", "Round 2: the same rules on 11 new markets"]]),
        dict(id="dip", name="US index dip buying", test="Test 7", group="little", style="Buy the dip", markets="US500 and Nasdaq, daily", years=Y7, seen="Rules fixed before testing", tries="One of 6 systems", m=dict(T7(.54, 1.4, 132, .73, .58, .68), **S["dip"]), sketch="fade",
             idea="Buy after a sharp drop while the index is above its 200-day average. Sell on a close above the 5-day average.", checks=[["Sharpe 1.0 or more", False, "0.54"], ["t of 2.4 or more", False, "1.4"], ["Hit rate 45% or more", True, "73%"], ["Wins 1.5 times losses", False, "0.58"], ["Positive before 2020", True, "Sharpe 0.68"]],
             lesson="The highest hit rate of all, and still not an edge you can trust: the average loss was bigger than the average win.", next=""),
        dict(id="trend", name="Daily multi-market trend", test="Test 7", group="little", style="Trend following", markets="Six markets, daily", years=Y7, seen="Rules fixed before testing", tries="One of 6 systems", m=dict(T7(.47, 1.3, 253, .28, 3.66, .22), **S["trend"]), sketch="trend",
             idea="Go with the direction of the last 1, 3 and 12 months, updated each week, with every market sized to move about the same.", checks=[["Sharpe 1.0 or more", False, "0.47"], ["t of 2.4 or more", False, "1.3"], ["Hit rate 45% or more", False, "28%"], ["Wins 1.5 times losses", True, "3.66"], ["Positive before 2020", True, "Sharpe 0.22"]],
             lesson="It made money, but no more for its ups and downs than simply holding gold.", next=""),
        dict(id="combo", name="Trend, dip and pullback combined", test="Test 7", group="little", style="Mix", markets="Six markets, daily", years=Y7, seen="Rules fixed before testing", tries="One of 6 systems", m=dict(T7(.21, .6, 797, .42, 1.76, .23), **S["combo"]), sketch="trend",
             idea="Hold the three systems together, a third of the risk each.", checks=[["Sharpe 1.0 or more", False, "0.21"], ["t of 2.4 or more", False, "0.6"], ["Hit rate 45% or more", False, "42%"], ["Wins 1.5 times losses", True, "1.76"], ["Positive before 2020", True, "Sharpe 0.23"]],
             lesson="A sizing flaw gave the dip part about 22 times its usual size in February 2023, so this says little about whether combining helps.", next="No corrected version has been tested."),
        dict(id="pullback", name="Trend pullback, 2R target", test="Test 7", group="little", style="Buy the dip", markets="Six markets, daily", years=Y7, seen="Rules fixed before testing", tries="One of 6 systems", m=dict(T7(.19, .5, 412, .39, 1.64, .05), **S["pullback"]), sketch="fade",
             idea="Buy a sharp dip in an uptrend, or sell a sharp rise in a downtrend. Stop 1.5 ATR, target 3 ATR.", checks=[["Sharpe 1.0 or more", False, "0.19"], ["t of 2.4 or more", False, "0.5"], ["Hit rate 45% or more", False, "39%"], ["Wins 1.5 times losses", True, "1.64"], ["Positive before 2020", True, "Sharpe 0.05"]],
             lesson="The target was hit too rarely to leave much after costs.", next=""),

        dict(id="ict", name="ICT price action", test="Test 3", group="failed", style="Price pattern", markets="Gold, 1 hour with 15-minute entries", years="2017 to 2026", seen="Failed on the unseen years", tries="Best of 3 versions", m=dict(t=1.6, hit=.34, avg=.34, n=79, total=26.9, unit="R"), sketch="fade",
             idea="Your own method: daily bias, then enter on a market structure shift inside the 62% to 79% retracement, in the London and New York sessions.",
             checks=[["Unseen years 2017 to 2019", False, "−0.25R a trade over 26 trades"], ["Years 2020 to 2026", True, "+0.63R a trade over 53 trades"]],
             more=[["By period", ["Years", "Trades", "Hit rate", "Average"], [["2017 to 2019, unseen", "26", "23%", "−0.25R"], ["2020 to 2026", "53", "40%", "+0.63R"]], ""], ["By version", ["Version", "Trades", "Average"], [["4-hour leg, limit order at 70.5%", "111", "−0.15R"], ["4-hour leg, shift on the 1-hour chart", "16", "−0.27R"], ["1-hour leg, shift on the 15-minute chart", "79", "+0.34R"]], ""]],
             lesson="About 8 trades a year is too few to tell skill from luck, and it lost on the years nobody had looked at.", next="Your repo files it as not proven. It sits under Did not work here because it failed its unseen years."),
        dict(id="driver", name="Driver-pressure signal", test="Test 1", group="failed", style="Forecast", markets="Gold, hourly", years="Second half of 2024 to 2026", seen="Unseen data", tries="Best of 216 settings", m=dict(t=-.1, hit=.55, avg=-.23, n=207, unit="$/oz"), sketch="fade",
             idea="Add up how hard the dollar, yields, shares, oil, VIX and Bitcoin push gold, then bet against extremes.", checks=[["Unseen half", False, "−$0.23 an ounce a trade, after +$6.32 on the half used to choose it"]], lesson="The first-half profit was the 2024 to 2025 uptrend in disguise.", next=""),
        dict(id="news", name="Trading US data releases", test="Test 2", group="failed", style="News", markets="Gold, 5 minutes", years="Second half of 2025 to 2026", seen="Unseen data", tries="Best of 144 rules", m=dict(t=-.5, avg=-1.69, unit="$/oz"), sketch="breakout",
             idea="After a big first move on a US release, follow or fade it for 15 minutes to 2 hours.", checks=[["Unseen half", False, "−$1.69 an ounce a trade"], ["Textbook rule", False, "−$1.32 an ounce a trade"]], lesson="Gold prices the news in about five minutes. After that it's close to a coin flip.", next=""),
        dict(id="session", name="Session-open breakout, gold", test="Test 9", group="failed", style="Breakout, same day", markets="Gold, 1 minute", years="2018 to 2023", seen="Rules fixed before testing", tries="One of 3 versions", m=dict(sharpe=-.17, t=-.4, hit=.332, rr=1.98, pf=pf(.332, 1.977), avg=-.011, n=3222, dd=90.4, unit="R"), sketch="breakout",
             idea="Trade the break of the first 15 minutes after the London and New York opens, with the stop on the other side and a 3R target.", checks=[["2018 to 2023", False, "−0.01R a trade"], ["2024", False, "−0.07R a trade"], ["2025 to 2026", False, "−0.01R a trade"]], lesson="Close to zero every year. The same idea did better on Bitcoin at the New York open.", next=""),
        dict(id="regch", name="Regression-channel reversal", test="Test 5", group="failed", style="Fade", markets="Gold, hourly", years="2016 to 2026", seen="Rules fixed before testing", tries="Second of 2 versions", m=dict(t=-.6, hit=.20, avg=-.04, n=738, unit="R"), sketch="fade",
             idea="When price stretches 2 standard deviations from a straight line through the last 200 hours, bet on a return to the line.", checks=[["Gold, hourly", False, "−0.04R a trade"], ["Gold, 15 minutes", False, "−0.19R a trade (t −4.9)"], ["US500, Nasdaq, EURUSD", False, "−0.06R, +0.02R and −0.11R a trade"]],
             lesson="Prices that stretch away from a line tend to keep going.", next="Its rules are locked in a forward test until 300 trades."),
        dict(id="echo", name="Echo, one-minute reversal", test="Test 8", group="failed", style="Fade", markets="Gold, 1 minute", years="2024", seen="Check year", tries="Best of many versions", m=dict(sharpe=-.51, hit=.42, rr=1.33, pf=pf(.42, 1.33), avg=-.017, unit="R"), sketch="fade",
             idea="When one market jumps and silver, the Nasdaq, Bitcoin and Brent don't back it up, bet that the jump reverses.", checks=[["Before costs, 2018 to 2023", True, "+0.104R a trade (t 6.3)"], ["After costs, 2018 to 2023", True, "+0.029R a trade"], ["2024", False, "−0.017R a trade"], ["Bitcoin and Brent", False, "Sharpe −3.7 and −3.3"], ["Version 2, waiting orders", False, "Lost in all 12 settings"]],
             lesson="A real effect about the same size as the cost of trading it.", next=""),
        dict(id="asia", name="Asia-session drift", test="Exploration", group="failed", style="Time of day", markets="Gold, 1 minute", years="1,750 nights", seen="Rules fixed after a first look", tries="", m=dict(t=-.9, n=1750, avg=-.31, unit=" hundredths of a percent"), sketch="trend",
             idea="Buy just after the daily reopen and sell an hour later.", checks=[["Before costs", True, "+0.74 hundredths of a percent a night (t 2.1)"], ["After costs", False, "−0.31 a night (t −0.9)"]], lesson="A small real tendency, smaller than the cost of trading it.", next=""),
        dict(id="reg12", name="12-hour regression forecast", test="Exploration", group="failed", style="Forecast", markets="Gold, hourly", years="2016 to 2026", seen="Always predicting ahead", tries="", m=dict(t=-1.4), sketch="fade",
             idea="Forecast the next 12 hours from recent returns, the dollar, shares, the session and volatility.", checks=[["Forecasts direction", False, "No skill (correlation −0.02)"], ["Forecasts volatility", True, "Explains 53% of the changes on unseen data"]], lesson="How much gold will move can be forecast. Which way it will move can't.", next=""),
        dict(id="hourc", name="Candle continuation, average-candle stop", test="Test 9", group="failed", style="Breakout, same day", markets="Gold, 1-hour candles", years="2018 to 2026", seen="Rules fixed before testing", tries="Best of 6 candle and stop pairs", m=dict(sharpe=-.62, t=-1.8, hit=.481, rr=1.04, pf=pf(.481, 1.036), avg=-.019, n=12205, unit="R"), sketch="breakout",
             idea="Your idea on slower candles: join a move away from the hour's open, with a stop of one average candle, then trail it.", checks=[["2018 to 2023", False, "−0.04R a trade"], ["2024", None, "0.00R a trade"], ["2025 to 2026", None, "+0.02R a trade (t 0.4)"]], lesson="Trades often and earns about what it pays in costs.", next=""),
        dict(id="pairs", name="Pairs: gold/silver, Nasdaq/US500", test="Test 7", group="failed", style="Fade", markets="Two pairs, daily", years=Y7, seen="Rules fixed before testing", tries="One of 6 systems", m=dict(T7(-.80, -2.1, 59, .51, .50, -.16), **S["pairs"]), sketch="fade",
             idea="When two linked markets drift unusually far apart, bet that the gap closes.", checks=[["Sharpe 1.0 or more", False, "−0.80"], ["Positive before 2020", False, "−0.16"]], lesson="Half the trades won, but the average loss was twice the average win.", next=""),
        dict(id="scalper", name="ICT scalper", test="Test 4", group="failed", style="Price pattern", markets="Gold, 1 minute", years="2025 to 2026", seen="Rules fixed before testing", tries="Several stops and targets", m=dict(t=-12, hit=.22, avg=-.26, n=28581, unit="R"), sketch="fade",
             idea="After a swing is swept, enter at the 62% retracement with the stop at 79% and a 3R target.", checks=[["Gold, 1 minute", False, "−0.26R a trade"], ["Gold, 3 minutes", False, "−0.16R a trade"], ["Nasdaq, 1 minute", False, "−0.31R a trade"], ["Gold, daily", False, "−0.13R a trade"]],
             lesson="Whatever the stop and target, the hit rate moved to cancel it out. A 3R target needs 25% wins and it got 22%.", next=""),
        dict(id="candle", name="Candle continuation, 5-tick stop", test="Test 9", group="failed", style="Breakout, same day", markets="Gold, 1 minute, real ticks", years="4 weeks of 2026", seen="Real tick data", tries="9 versions, all lost", m=dict(t=-13.6, avg=-.279, unit="R"), sketch="breakout",
             idea="Your one-minute idea: join a 2-tick move from the candle's open with a 5-tick stop, then trail it.", checks=[["Real ticks, realistic speed", False, "−0.28R to −0.39R a trade in all nine versions"], ["Candle data, 2025 to 2026", None, "+0.60R, but random prices also showed +0.31R, so it was false"]],
             lesson="Candles hide the order of prices inside them, so a very tight stop can show a profit that isn't there.", next="", pics=[["candle.png", "The rules, illustrated"]]),
        dict(id="echo2", name="Echo Maker, waiting orders", test="Test 8", group="failed", style="Fade", markets="Gold, Bitcoin, Brent, 1 minute", years="2018 to 2023", seen="Design years only", tries="12 settings", m=dict(sharpe=-3.2), sketch="fade",
             idea="The Echo idea with orders waiting at a better price.", checks=[["Any setting, any market", False, "All 12 lost. The best was gold, Sharpe −3.2"]], lesson="Waiting orders get filled mostly when the price is about to keep going against you.", next=""),
    ]
    order = {k: i for i, k in enumerate(G)}
    systems.sort(key=lambda s: (order[s["group"]], -(s["m"].get("t") if s["m"].get("t") is not None else -99)))
    for s in systems:
        for k in ("buys", "sells"):
            s["m"].pop(k, None)
        s["m"] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s["m"].items() if v is not None}
        s["same"], s["line"] = o["same"].get(s["id"]), o["lines"].get(s["id"])
    st = o["styles"]
    return dict(
        asof="27 December 2026",
        summary="No complete system has passed every mark set for it yet. Three came close, and all three join a move that has already started. Most ideas that bet against a move, forecast direction or trade very fast lost after costs.",
        systems=systems,
        exits=dict(title="Changes to the Turtle's exit", note="24-hour Turtle, opened 2023 to 2026, every overnight fee counted. The aim was to keep more profit when a trade turns back.", rows=[
            ["Current stop, 4 ATR", 581, 1.08, 142, "The one to beat"], ["Stall: tighten after 24 hours without a new best", 474, .83, None, "Failed"], ["Keep half the best profit from 8R", 455, .94, None, "Failed"],
            ["Break-even at 3 ATR", 380, .68, None, "Failed"], ["Sell half at 8R", 376, .83, None, "Failed"], ["Closer stop, 3 ATR", 371, .68, None, "Failed"]],
            third="Keep a third of the best profit from 8R passed its own check on trades before 2023: +630R against +580R, Sharpe 1.33 against 1.21. The gain is small enough to be luck (t 0.7) and nearly all of it came from Brent."),
        blocks=dict(good=[
            ["Join a move, don't fight it", f"In the first 231 intraday tests, {st['follow']['made']} of {st['follow']['tests']} ideas that follow a move made money after costs. Of those that bet against a move, {st['fade']['made']} of {st['fade']['tests']} did.", "Strong"],
            ["Let winners run", "The systems near the top win 2 to 5 times what they lose. The Turtle wins only one trade in five and still made money.", "Strong"],
            ["Slow candles", "The Turtle loses on candles of 15 minutes or less and makes money at an hour or more, because costs take a smaller bite.", "Strong"],
            ["The New York open", "Following the Nasdaq and Bitcoin after 09:30 New York still made money on unseen 2025 to 2026 data, but the same rules lost on 11 new markets together.", "Weak"],
            ["More than one market", "The Turtle and the squeeze each made money on several markets with the same rules. Open Drive's rules didn't carry over to new ones.", "Some"],
            ["How far price will move can be forecast", "A simple model explained 53% of gold's changes in volatility on unseen data. That could help with trade size. It says nothing about direction.", "Some"],
            ["Keep a third of a big profit", "The one exit change that passed its check, though the gain is small.", "Weak"]],
            bad=[["A high hit rate on its own", "Index dip buying won 73% of its trades and still missed its marks, because the losses were bigger than the wins."],
                 ["Betting on a return to normal", "Regression channels, Bollinger bands, RSI(2) on fast charts and pairs lost after costs in nearly every version."],
                 ["Fast trades with thin gains", "All 22 round 2 tests made money before costs in 2018 to 2023. Together they lost after them."],
                 ["Very tight stops on fast charts", "Costs and noise beat every one-minute version tested, including the ones that looked best on candle data."],
                 ["The Turtle's short side", f"Over 2023 to 2026, buys made +664R and sells lost 168R on the 55-hour version. Dropping sells now would be choosing with hindsight, so it would need its own test."],
                 ["Too much size", "At the bot's sizes, 99% of simulated years halved the account. The edge is too small to carry 1% to 2% a unit."]],
            next=["Leave the 55-hour forward test running untouched. It is the cleanest evidence you will get.", "Stop searching this price history for intraday systems. After 253 tests, something would soon pass by luck alone.",
                  "Settle the size before adding systems: 0.25% a unit instead of 1% to 2%. The smallest lot stops the small demo account going that low on gold."]),
        intraday=dict(note="Every idea was run on up to nine market sessions, 2018 to 2023, one-minute candles after costs. Results are in percent of a normal day's move, averaged over the sessions.", rows=o["fam"], styles=st, total=253, round2=dict(
            note="The two best breakout rules, unchanged, on 11 markets this project had never tested. It failed: together the 22 tests lost after costs, so the rules don't carry over.",
            tiles=[["22 of 22", "made money before costs, 2018 to 2023"], ["12 of 22", "made money after costs, 2018 to 2023"], ["8 of 22", "made money after costs, 2025 to 2026"], ["−0.83", "t value of all 22 together"]],
            pic="round2.png", alt="Growth of the round 2 systems, and the average trade in each new market")),
    )
