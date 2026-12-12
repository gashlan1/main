//+------------------------------------------------------------------+
//|                                           XAUUSD_DailyTrend.mq5  |
//|  Daily trend-following Expert Advisor for gold (XAUUSD) on MT5   |
//|                                                                  |
//|  Same rules as trading/daily_trend.py (the Python reference) and |
//|  research/daily_trend_study.py, which tested them on 2022-2026   |
//|  gold history (research/backtests/2026-11-18/daily_trend.md):    |
//|   Long : the last D1 close is above its SmaDays simple moving    |
//|          average and, if UseMomentum, above the close MomDays    |
//|          days earlier                                            |
//|   Flat : otherwise -> close the position, hold cash              |
//|   Size : AllocationPct of equity as notional (100 = 1x, no       |
//|          leverage, the study's sizing), capped by free margin    |
//|  One decision per daily bar. No profit target; the only stop is  |
//|  an optional disaster stop far below entry. Long only.           |
//|                                                                  |
//|  Risk  : daily loss lock, spread filter, kill switch. The old    |
//|          XAUUSD_TrendPullback.mq5 stays in the repo for          |
//|          comparison. Demo account / Strategy Tester first.       |
//+------------------------------------------------------------------+
#property copyright "gashlan1"
#property version   "1.00"
#property description "Gold daily SMA200 + momentum trend follower, long only, hard risk limits"

#include <Trade\Trade.mqh>

input group "Strategy (daily bars)"
input int    InpSmaDays          = 200;    // simple moving average length, days
input int    InpMomDays          = 90;     // momentum lookback, days
input bool   InpUseMomentum      = true;   // also require close > close MomDays ago
input double InpAllocationPct    = 100.0;  // notional as % of equity when long (100 = 1x)
input double InpDisasterStopPct  = 10.0;   // server-side stop this % below entry (0 = none)

input group "Risk"
input bool   InpTradingEnabled   = true;   // kill switch (no new entries; exits still run)
input double InpMaxDailyLossPct  = 3.0;    // close and stop for the day at this equity drawdown
input int    InpMaxSpreadPoints  = 60;     // skip entries when the spread is wider
input double InpMaxMarginPct     = 30.0;   // never use more than this % of free margin

input group "General"
input ulong  InpMagic            = 20261212;
input int    InpSlippage         = 30;

CTrade   trade;
int      hSma = INVALID_HANDLE;
datetime lastBar = 0;
string   gvDay, gvEquity;

//+------------------------------------------------------------------+
int OnInit()
  {
   if(InpSmaDays < 20 || InpMomDays < 1 || InpAllocationPct <= 0 || InpAllocationPct > 100 ||
      InpMaxDailyLossPct <= 0 || InpMaxDailyLossPct > 3.0 || InpDisasterStopPct < 0)
     {
      Print("Invalid inputs: need SmaDays >= 20, MomDays >= 1, 0 < AllocationPct <= 100, 0 < MaxDailyLossPct <= 3");
      return(INIT_PARAMETERS_INCORRECT);
     }
   hSma = iMA(_Symbol, PERIOD_D1, InpSmaDays, 0, MODE_SMA, PRICE_CLOSE);
   if(hSma == INVALID_HANDLE)
     {
      Print("Failed to create SMA handle: ", GetLastError());
      return(INIT_FAILED);
     }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpSlippage);
   trade.SetTypeFillingBySymbol(_Symbol);
   gvDay    = StringFormat("DT_%I64u_%s_day", InpMagic, _Symbol);
   gvEquity = StringFormat("DT_%I64u_%s_eq", InpMagic, _Symbol);
   return(INIT_SUCCEEDED);
  }

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
  {
   IndicatorRelease(hSma);
  }

//+------------------------------------------------------------------+
datetime DayStart(datetime t)
  {
   MqlDateTime s;
   TimeToStruct(t, s);
   s.hour = 0; s.min = 0; s.sec = 0;
   return(StructToTime(s));
  }

//+------------------------------------------------------------------+
//| Day-start equity, kept in a terminal global so restarts keep it  |
//+------------------------------------------------------------------+
double DayStartEquity()
  {
   double today = (double)DayStart(TimeCurrent());
   if(!GlobalVariableCheck(gvDay) || GlobalVariableGet(gvDay) != today)
     {
      GlobalVariableSet(gvDay, today);
      GlobalVariableSet(gvEquity, AccountInfoDouble(ACCOUNT_EQUITY));
     }
   return(GlobalVariableGet(gvEquity));
  }

//+------------------------------------------------------------------+
bool DailyLossHit()
  {
   double start = DayStartEquity();
   if(start <= 0) return(false);
   return((start - AccountInfoDouble(ACCOUNT_EQUITY)) / start * 100.0 >= InpMaxDailyLossPct);
  }

//+------------------------------------------------------------------+
//| Ticket of this EA's open position on this symbol, or 0           |
//+------------------------------------------------------------------+
ulong MyPosition()
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol &&
         (ulong)PositionGetInteger(POSITION_MAGIC) == InpMagic)
         return(t);
     }
   return(0);
  }

//+------------------------------------------------------------------+
void CloseMine(string why)
  {
   ulong t = MyPosition();
   if(t == 0) return;
   if(trade.PositionClose(t))
      PrintFormat("Closed #%I64u: %s", t, why);
   else
      PrintFormat("Close #%I64u failed (%s): %u %s", t, why, trade.ResultRetcode(), trade.ResultRetcodeDescription());
  }

//+------------------------------------------------------------------+
//| Lots so that the position's notional is AllocationPct of equity  |
//+------------------------------------------------------------------+
double LotsForAllocation(double price)
  {
   double contract = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);   // ounces per lot
   if(contract <= 0 || price <= 0) return(0);
   double notional = AccountInfoDouble(ACCOUNT_EQUITY) * InpAllocationPct / 100.0;
   double lots = notional / (price * contract);

   double marginOneLot = 0;
   if(OrderCalcMargin(ORDER_TYPE_BUY, _Symbol, 1.0, price, marginOneLot) && marginOneLot > 0)
      lots = MathMin(lots, AccountInfoDouble(ACCOUNT_MARGIN_FREE) * InpMaxMarginPct / 100.0 / marginOneLot);

   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   lots = MathFloor(lots / step) * step;
   if(lots < vmin) return(0);   // never round the allocation up to the minimum lot
   return(NormalizeDouble(MathMin(lots, vmax), 2));
  }

//+------------------------------------------------------------------+
//| Rule on the last closed daily bar: 1 long, 0 flat, -1 not ready  |
//+------------------------------------------------------------------+
int WantLong()
  {
   int need = InpUseMomentum ? InpMomDays + 2 : 2;
   double close[], sma[];
   ArraySetAsSeries(close, true);
   ArraySetAsSeries(sma, true);
   if(CopyClose(_Symbol, PERIOD_D1, 0, need, close) != need) return(-1);
   if(CopyBuffer(hSma, 0, 0, 2, sma) != 2) return(-1);
   if(sma[1] <= 0 || Bars(_Symbol, PERIOD_D1) < InpSmaDays + 1) return(-1);
   if(close[1] <= sma[1]) return(0);
   if(InpUseMomentum && close[1] <= close[1 + InpMomDays]) return(0);
   return(1);
  }

//+------------------------------------------------------------------+
void TryEnter()
  {
   if(!InpTradingEnabled) { Print("Skip: trading disabled"); return; }
   long spread = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > InpMaxSpreadPoints) { PrintFormat("Skip: spread %I64d > %d", spread, InpMaxSpreadPoints); return; }

   double price = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double lots = LotsForAllocation(price);
   if(lots <= 0) { Print("Skip: allocation below minimum lot (raise equity or AllocationPct)"); return; }

   double sl = 0;
   if(InpDisasterStopPct > 0)
     {
      double minDist = (SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) + 1) * _Point;
      sl = NormalizeDouble(MathMin(price * (1 - InpDisasterStopPct / 100.0), price - minDist), _Digits);
     }
   bool ok = trade.Buy(lots, _Symbol, price, sl, 0, "DT long");
   PrintFormat("BUY %.2f lots @ %.2f SL %.2f -> %s", lots, price, sl, ok ? "ok" : trade.ResultRetcodeDescription());
  }

//+------------------------------------------------------------------+
void OnTick()
  {
   if(DailyLossHit())
     {
      if(MyPosition() != 0) CloseMine("daily loss limit");
      return;   // nothing more today; the next daily bar re-evaluates the rule
     }

   datetime bar = iTime(_Symbol, PERIOD_D1, 0);
   if(bar == lastBar) return;   // everything below runs once per new daily bar

   int want = WantLong();
   if(want < 0) return;         // history not ready; retry next tick
   lastBar = bar;

   ulong t = MyPosition();
   if(want == 1 && t == 0) TryEnter();
   else if(want == 0 && t != 0) CloseMine("trend off (close below SMA / momentum)");
   else PrintFormat("Daily check: %s, position %s", want == 1 ? "long" : "flat", t == 0 ? "none" : "open");
  }
//+------------------------------------------------------------------+
