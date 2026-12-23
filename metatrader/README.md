# MetaTrader 5

`TurtleChannel.mq5` shows the levels the Turtle bot (`strategies/live_turtle.py`) trades on: the 55-candle breakout channel, the Turtle N (20-candle ATR), and a panel with the stop, add and trailing distances and the lot size at 1% risk. It only draws; it never trades. Copy it into MetaTrader 5's `MQL5/Indicators` folder, compile it in MetaEditor, and use it on a 1-hour chart.

`TurtleChannel24.mq5` is the same for the 24-hour bot (`strategies/live_turtle_24h.py`): a 24-candle channel in different colours, with its panel at the bottom left so both indicators fit on one chart.
