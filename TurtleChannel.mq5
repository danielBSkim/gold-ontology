//+------------------------------------------------------------------+
//| TurtleChannel.mq5                                                |
//| Shows the levels live_turtle.py trades on: the 55-candle high    |
//| and low of the candles BEFORE each candle (breakout levels), the |
//| Turtle N (20-candle ATR, Wilder smoothing), and a panel with the |
//| stop, add and trailing distances and the lot size at 1% risk.    |
//| Use it on a 1-hour chart. It only draws; it never trades.        |
//+------------------------------------------------------------------+
#property copyright   "Gold ontology project"
#property version     "1.00"
#property description "Turtle System 2 levels used by live_turtle.py: 55-candle breakout channel and the Turtle N."
#property indicator_chart_window
#property indicator_buffers 3
#property indicator_plots   2
#property indicator_label1  "55-candle high (buy breakout)"
#property indicator_type1   DRAW_LINE
#property indicator_color1  clrTeal
#property indicator_style1  STYLE_SOLID
#property indicator_width1  2
#property indicator_label2  "55-candle low (sell breakout)"
#property indicator_type2   DRAW_LINE
#property indicator_color2  clrDarkOrange
#property indicator_style2  STYLE_SOLID
#property indicator_width2  2

input int    InpEntry     = 55;    // Breakout length (candles)
input int    InpAtr       = 20;    // ATR length (Turtle N)
input double InpStopAtr   = 2.0;   // Stop distance (N)
input double InpAddAtr    = 0.5;   // Add a unit every (N)
input double InpTrailAtr  = 4.0;   // Trailing stop (N behind the best price)
input double InpRiskPct   = 1.0;   // Risk per unit (% of equity at the stop)
input double InpMaxRiskPct = 10.0; // Ceiling: most a minimum-volume unit may risk (%)
input bool   InpShowPanel = true;  // Show the information panel

double UpBuf[];
double DnBuf[];
double NBuf[];

//+------------------------------------------------------------------+
int OnInit()
  {
   SetIndexBuffer(0, UpBuf, INDICATOR_DATA);
   SetIndexBuffer(1, DnBuf, INDICATOR_DATA);
   SetIndexBuffer(2, NBuf, INDICATOR_CALCULATIONS);
   PlotIndexSetDouble(0, PLOT_EMPTY_VALUE, EMPTY_VALUE);
   PlotIndexSetDouble(1, PLOT_EMPTY_VALUE, EMPTY_VALUE);
   PlotIndexSetInteger(0, PLOT_DRAW_BEGIN, InpEntry);
   PlotIndexSetInteger(1, PLOT_DRAW_BEGIN, InpEntry);
   IndicatorSetString(INDICATOR_SHORTNAME, StringFormat("Turtle channel (%d, N %d)", InpEntry, InpAtr));
   IndicatorSetInteger(INDICATOR_DIGITS, _Digits);
   return(INIT_SUCCEEDED);
  }

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
  {
   Comment("");
  }

//+------------------------------------------------------------------+
int OnCalculate(const int rates_total,
                const int prev_calculated,
                const datetime &time[],
                const double &open[],
                const double &high[],
                const double &low[],
                const double &close[],
                const long &tick_volume[],
                const long &volume[],
                const int &spread[])
  {
   if(rates_total < InpEntry + 2)
      return(0);

   // arrays run oldest -> newest; the last candle is the one still forming
   int start = (prev_calculated > 1) ? prev_calculated - 1 : 0;
   for(int i = start; i < rates_total; i++)
     {
      // true range and the Turtle N (Wilder smoothing, started from the first true range)
      double tr = high[i] - low[i];
      if(i > 0)
         tr = MathMax(tr, MathMax(MathAbs(high[i] - close[i - 1]), MathAbs(low[i] - close[i - 1])));
      if(i == 0)
         NBuf[i] = tr;
      else
         NBuf[i] = NBuf[i - 1] + (tr - NBuf[i - 1]) / InpAtr;

      // breakout channel: highest high / lowest low of the InpEntry candles before candle i
      if(i < InpEntry)
        {
         UpBuf[i] = EMPTY_VALUE;
         DnBuf[i] = EMPTY_VALUE;
         continue;
        }
      double hi = high[i - 1];
      double lo = low[i - 1];
      for(int k = 2; k <= InpEntry; k++)
        {
         if(high[i - k] > hi)
            hi = high[i - k];
         if(low[i - k] < lo)
            lo = low[i - k];
        }
      UpBuf[i] = hi;
      DnBuf[i] = lo;
     }

   if(InpShowPanel)
      ShowPanel(rates_total);
   return(rates_total);
  }

//+------------------------------------------------------------------+
void ShowPanel(const int rates_total)
  {
   int    last  = rates_total - 1;
   double n     = NBuf[last - 1];                 // N of the last completed candle (what the bot uses)
   double bid   = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double tv    = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double ts    = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double vstep = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double eq    = AccountInfoDouble(ACCOUNT_EQUITY);
   string ccy   = AccountInfoString(ACCOUNT_CURRENCY);
   if(n <= 0 || ts <= 0 || vstep <= 0 || eq <= 0)
      return;

   double perLot = InpStopAtr * n * tv / ts;      // loss of 1.00 lot at the stop
   double lots   = MathFloor(InpRiskPct / 100.0 * eq / perLot / vstep) * vstep;
   string sizeTxt;
   if(lots >= vmin)
      sizeTxt = StringFormat("%.2f lots per unit (risks %.2f %s)", lots, lots * perLot, ccy);
   else
     {
      double minRiskPct = vmin * perLot / eq * 100.0;
      if(minRiskPct <= InpMaxRiskPct)
         sizeTxt = StringFormat("%.2f lots (the minimum) per unit, risking %.1f%%", vmin, minRiskPct);
      else
         sizeTxt = StringFormat("minimum %.2f lots would risk %.1f%%, over the %.0f%% ceiling - the bot refuses",
                                vmin, minRiskPct, InpMaxRiskPct);
     }

   string txt = StringFormat("Turtle System 2 levels  (%s, %s)\n", _Symbol, EnumToString((ENUM_TIMEFRAMES)_Period));
   txt += StringFormat("Buy above:   %s   (%.1f N away)\n", DoubleToString(UpBuf[last], _Digits), (UpBuf[last] - bid) / n);
   txt += StringFormat("Sell below:  %s   (%.1f N away)\n", DoubleToString(DnBuf[last], _Digits), (bid - DnBuf[last]) / n);
   txt += StringFormat("N (ATR %d):  %s\n", InpAtr, DoubleToString(n, _Digits));
   txt += StringFormat("Stop %.1f N = %s   |   Add every %.1f N = %s   |   Trail %.1f N = %s\n",
                       InpStopAtr, DoubleToString(InpStopAtr * n, _Digits),
                       InpAddAtr, DoubleToString(InpAddAtr * n, _Digits),
                       InpTrailAtr, DoubleToString(InpTrailAtr * n, _Digits));
   txt += StringFormat("Size at %.1f%% risk: %s", InpRiskPct, sizeTxt);
   Comment(txt);
  }
//+------------------------------------------------------------------+
