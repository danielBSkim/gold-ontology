//+------------------------------------------------------------------+
//| TurtleChannel24.mq5                                              |
//| Shows the levels live_turtle_24h.py trades on: the 24-candle high|
//| and low of the candles BEFORE each candle (breakout levels), the |
//| Turtle N (20-candle ATR, Wilder smoothing), and a panel with the |
//| stop, add and trailing distances and the lot size at 1% risk.    |
//| Use it on a 1-hour chart. It only draws; it never trades. Its    |
//| panel is at the bottom left, so it can share a chart with the    |
//| 55-hour TurtleChannel.                                           |
//+------------------------------------------------------------------+
#property copyright   "Gold ontology project"
#property version     "1.00"
#property description "Turtle System 2 levels used by live_turtle_24h.py: 24-candle breakout channel and the Turtle N."
#property indicator_chart_window
#property indicator_buffers 3
#property indicator_plots   2
#property indicator_label1  "24-candle high (buy breakout)"
#property indicator_type1   DRAW_LINE
#property indicator_color1  clrDodgerBlue
#property indicator_style1  STYLE_SOLID
#property indicator_width1  2
#property indicator_label2  "24-candle low (sell breakout)"
#property indicator_type2   DRAW_LINE
#property indicator_color2  clrCrimson
#property indicator_style2  STYLE_SOLID
#property indicator_width2  2

input int    InpEntry     = 24;    // Breakout length (candles)
input int    InpAtr       = 20;    // ATR length (Turtle N)
input double InpStopAtr   = 2.0;   // Stop distance (N)
input double InpAddAtr    = 0.5;   // Add a unit every (N)
input double InpTrailAtr  = 4.0;   // Trailing stop (N behind the best price)
input double InpRiskPct   = 1.0;   // Risk per unit (% of equity at the stop)
input double InpMaxRiskPct = 10.0; // Ceiling: most a minimum-volume unit may risk (%)
input bool   InpShowPanel = true;  // Show the information panel

#define PANEL "Turtle24_"             // name prefix of the panel's text labels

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
   ObjectsDeleteAll(0, PANEL);
   ChartRedraw();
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
// One line of the panel; row 0 is the bottom line. MetaTrader cuts labels at 63 characters.
void PanelLine(const int row, const string text)
  {
   string name = PANEL + IntegerToString(row);
   if(ObjectFind(0, name) < 0)
     {
      ObjectCreate(0, name, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_LOWER);
      ObjectSetInteger(0, name, OBJPROP_ANCHOR, ANCHOR_LEFT_LOWER);
      ObjectSetInteger(0, name, OBJPROP_XDISTANCE, 8);
      ObjectSetInteger(0, name, OBJPROP_YDISTANCE, 8 + 16 * row);
      ObjectSetInteger(0, name, OBJPROP_FONTSIZE, 9);
      ObjectSetString(0, name, OBJPROP_FONT, "Arial");
      ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
      ObjectSetInteger(0, name, OBJPROP_HIDDEN, true);
     }
   ObjectSetInteger(0, name, OBJPROP_COLOR, ChartGetInteger(0, CHART_COLOR_FOREGROUND));
   ObjectSetString(0, name, OBJPROP_TEXT, text);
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
      sizeTxt = StringFormat("%.2f lots (risks %.2f %s)", lots, lots * perLot, ccy);
   else
     {
      double minRiskPct = vmin * perLot / eq * 100.0;
      if(minRiskPct <= InpMaxRiskPct)
         sizeTxt = StringFormat("%.2f lots (the minimum), risks %.1f%%", vmin, minRiskPct);
      else
         sizeTxt = StringFormat("%.2f lots risks %.1f%%, over %.0f%%: refused",
                                vmin, minRiskPct, InpMaxRiskPct);
     }

   string warn = (_Period == PERIOD_H1) ? "" : "  USE A 1-HOUR CHART";
   PanelLine(7, StringFormat("Turtle %d-hour levels (%s)%s", InpEntry, _Symbol, warn));
   PanelLine(6, StringFormat("Buy above: %s (%.1f N away)", DoubleToString(UpBuf[last], _Digits), (UpBuf[last] - bid) / n));
   PanelLine(5, StringFormat("Sell below: %s (%.1f N away)", DoubleToString(DnBuf[last], _Digits), (bid - DnBuf[last]) / n));
   PanelLine(4, StringFormat("N (ATR %d): %s", InpAtr, DoubleToString(n, _Digits)));
   PanelLine(3, StringFormat("Stop %.1f N = %s", InpStopAtr, DoubleToString(InpStopAtr * n, _Digits)));
   PanelLine(2, StringFormat("Add a unit every %.1f N = %s", InpAddAtr, DoubleToString(InpAddAtr * n, _Digits)));
   PanelLine(1, StringFormat("Trail %.1f N = %s", InpTrailAtr, DoubleToString(InpTrailAtr * n, _Digits)));
   PanelLine(0, StringFormat("Unit at %.1f%%: %s", InpRiskPct, sizeTxt));
   ChartRedraw();
  }
//+------------------------------------------------------------------+
