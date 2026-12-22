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
//|          leverage, the study's sizing), capped by free margin.   |
//|          With VolTargetPct > 0 the allocation is scaled down to  |
//|          VolTargetPct / realised 20-day volatility in steps of   |
//|          VolStepPct (research/strategy_zoo.py                    |
//|          "sma200_mom_volscaled"; 2022-2026 walk-forward in       |
//|          research/backtests/2026-12-19). Scaling only ever       |
//|          reduces the position, never above AllocationPct.        |
//|  One decision per daily bar. No profit target; the only stop is  |
//|  an optional disaster stop far below entry. Long only.           |
//|                                                                  |
//|  Risk  : daily loss lock, spread filter, kill switch. The old    |
//|          XAUUSD_TrendPullback.mq5 stays in the repo for          |
//|          comparison. Demo account / Strategy Tester first.       |
//+------------------------------------------------------------------+
#property copyright "gashlan1"
#property version   "1.11"
#property description "Gold daily SMA200 + momentum trend follower, long only, vol-scaled size, hard risk limits"

#include <Trade\Trade.mqh>

input group "Strategy (daily bars)"
input int    InpSmaDays          = 200;    // simple moving average length, days
input int    InpMomDays          = 90;     // momentum lookback, days
input bool   InpUseMomentum      = true;   // also require close > close MomDays ago
input double InpAllocationPct    = 100.0;  // max notional as % of equity when long (100 = 1x)
input double InpDisasterStopPct  = 10.0;   // server-side stop this % below entry (0 = none)

input group "Volatility scaling (0 = fixed size)"
input double InpVolTargetPct     = 15.0;   // annualised vol target, %; 0 = always AllocationPct
input int    InpVolLookback      = 20;     // daily closes used for realised volatility
input double InpVolStepPct       = 25.0;   // allocation moves in steps of this % of equity
input double InpVolFloorPct      = 25.0;   // never below this % of equity while long

input group "Risk"
input bool   InpTradingEnabled   = true;   // kill switch (no new entries or adds; exits still run)
input double InpMaxDailyLossPct  = 3.0;    // close and stop for the day at this equity drawdown
input int    InpMaxSpreadPoints  = 60;     // skip entries when the spread is wider
input double InpMaxMarginPct     = 30.0;   // never use more than this % of free margin

input group "General"
input ulong  InpMagic            = 20261212;
input int    InpSlippage         = 30;

CTrade   trade;
int      hSma = INVALID_HANDLE;
datetime lastBar = 0;
string   gvDay, gvEquity, gvAlloc;

//+------------------------------------------------------------------+
int OnInit()
  {
   if(InpSmaDays < 20 || InpMomDays < 1 || InpAllocationPct <= 0 || InpAllocationPct > 100 ||
      InpMaxDailyLossPct <= 0 || InpMaxDailyLossPct > 3.0 || InpDisasterStopPct < 0)
     {
      Print("Invalid inputs: need SmaDays >= 20, MomDays >= 1, 0 < AllocationPct <= 100, 0 < MaxDailyLossPct <= 3");
      return(INIT_PARAMETERS_INCORRECT);
     }
   if(InpVolTargetPct < 0 || InpVolLookback < 2 || InpVolStepPct <= 0 || InpVolStepPct > 100 ||
      InpVolFloorPct <= 0 || InpVolFloorPct > 100)
     {
      Print("Invalid inputs: need VolTargetPct >= 0, VolLookback >= 2, 0 < VolStepPct <= 100, 0 < VolFloorPct <= 100");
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
   gvAlloc  = StringFormat("DT_%I64u_%s_alloc", InpMagic, _Symbol);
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
//| Total lots this EA holds on this symbol (0 = flat). Hedging      |
//| accounts can hold several tickets after an add; netting one.     |
//+------------------------------------------------------------------+
double MyLots()
  {
   double lots = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol &&
         (ulong)PositionGetInteger(POSITION_MAGIC) == InpMagic)
         lots += PositionGetDouble(POSITION_VOLUME);
     }
   return(lots);
  }

//+------------------------------------------------------------------+
void CloseMine(string why)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol ||
         (ulong)PositionGetInteger(POSITION_MAGIC) != InpMagic)
         continue;
      if(trade.PositionClose(t))
         PrintFormat("Closed #%I64u: %s", t, why);
      else
         PrintFormat("Close #%I64u failed (%s): %u %s", t, why, trade.ResultRetcode(), trade.ResultRetcodeDescription());
     }
   GlobalVariableDel(gvAlloc);
  }

//+------------------------------------------------------------------+
//| Reduce the holding by `lots`, partially closing tickets in turn  |
//+------------------------------------------------------------------+
bool ReduceMine(double lots, string why)
  {
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(step <= 0) return(false);
   for(int i = PositionsTotal() - 1; i >= 0 && lots >= step - 1e-9; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol ||
         (ulong)PositionGetInteger(POSITION_MAGIC) != InpMagic)
         continue;
      double have = PositionGetDouble(POSITION_VOLUME);
      double part = MathMin(have, lots);
      part = MathFloor(part / step + 1e-9) * step;
      if(have - part < vmin - 1e-9) part = have;   // never leave a sub-minimum remainder
      bool ok = (part >= have - 1e-9) ? trade.PositionClose(t) : trade.PositionClosePartial(t, NormalizeDouble(part, 2));
      PrintFormat("REDUCE #%I64u by %.2f of %.2f lots (%s) -> %s", t, part, have, why,
                  ok ? "ok" : trade.ResultRetcodeDescription());
      if(ok) lots -= part;
     }
   return(lots < step - 1e-9);   // false = some partial close failed; caller retries next bar
  }

//+------------------------------------------------------------------+
//| Lots so that the TOTAL notional is allocPct of equity. The free  |
//| margin cap only limits what is added on top of `currentLots`.    |
//+------------------------------------------------------------------+
double LotsForAllocation(double price, double allocPct, double currentLots)
  {
   double contract = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);   // ounces per lot
   if(contract <= 0 || price <= 0) return(0);
   double notional = AccountInfoDouble(ACCOUNT_EQUITY) * allocPct / 100.0;
   double lots = notional / (price * contract);

   double marginOneLot = 0;
   if(OrderCalcMargin(ORDER_TYPE_BUY, _Symbol, 1.0, price, marginOneLot) && marginOneLot > 0)
      lots = MathMin(lots, currentLots + AccountInfoDouble(ACCOUNT_MARGIN_FREE) * InpMaxMarginPct / 100.0 / marginOneLot);

   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0 || vmin <= 0) return(0);
   lots = MathFloor(lots / step + 1e-9) * step;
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
   if(sma[1] <= 0 || sma[1] == EMPTY_VALUE || Bars(_Symbol, PERIOD_D1) < InpSmaDays + 1) return(-1);
   if(close[1] <= sma[1]) return(0);
   if(InpUseMomentum && close[1] <= close[1 + InpMomDays]) return(0);
   return(1);
  }

//+------------------------------------------------------------------+
//| Allocation (% of equity) for the next day from closed D1 bars:   |
//| AllocationPct when scaling is off, else AllocationPct scaled by  |
//| min(1, VolTarget / realised vol), floored to VolStep steps and   |
//| not below VolFloor. Same arithmetic as daily_trend.py            |
//| vol_allocation_pct (sample stdev of log returns, sqrt(365)).     |
//| -1 = not enough history yet.                                     |
//+------------------------------------------------------------------+
double TargetAllocationPct()
  {
   if(InpVolTargetPct <= 0) return(InpAllocationPct);
   int need = InpVolLookback + 2;           // close[1 .. Lookback+1] are closed bars
   double close[];
   ArraySetAsSeries(close, true);
   if(CopyClose(_Symbol, PERIOD_D1, 0, need, close) != need) return(-1);
   double r[];
   if(ArrayResize(r, InpVolLookback) != InpVolLookback) return(-1);
   double mean = 0;
   for(int k = 0; k < InpVolLookback; k++)
     {
      if(close[k + 1] <= 0 || close[k + 2] <= 0) return(-1);
      r[k] = MathLog(close[k + 1] / close[k + 2]);
      mean += r[k];
     }
   mean /= InpVolLookback;
   double var = 0;
   for(int k = 0; k < InpVolLookback; k++) var += (r[k] - mean) * (r[k] - mean);
   var /= (InpVolLookback - 1);
   double vol = MathSqrt(var) * MathSqrt(365.0);
   if(vol <= 0) return(InpAllocationPct);
   double frac = MathMin(1.0, InpVolTargetPct / 100.0 / vol);
   double step = InpVolStepPct / 100.0;
   frac = MathFloor(frac / step + 1e-9) * step;
   frac = MathMax(frac, InpVolFloorPct / 100.0);
   return(MathMin(InpAllocationPct, frac * 100.0));
  }

//+------------------------------------------------------------------+
//| Buy `lots` with the disaster stop (entry or add)                 |
//+------------------------------------------------------------------+
bool BuyLots(double lots, string comment)
  {
   double price = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl = 0;
   if(InpDisasterStopPct > 0)
     {
      double minDist = (SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) + 1) * _Point;
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);   // the server checks a buy's SL against bid
      sl = NormalizeDouble(MathMin(price * (1 - InpDisasterStopPct / 100.0), bid - minDist), _Digits);
     }
   bool ok = trade.Buy(lots, _Symbol, price, sl, 0, comment);
   PrintFormat("%s %.2f lots @ %.2f SL %.2f -> %s", comment, lots, price, sl, ok ? "ok" : trade.ResultRetcodeDescription());
   return(ok);
  }

//+------------------------------------------------------------------+
bool EntriesAllowed()
  {
   if(!InpTradingEnabled) { Print("Skip: trading disabled"); return(false); }
   long spread = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > InpMaxSpreadPoints) { PrintFormat("Skip: spread %I64d > %d", spread, InpMaxSpreadPoints); return(false); }
   return(true);
  }

//+------------------------------------------------------------------+
void TryEnter(double allocPct)
  {
   if(!EntriesAllowed()) return;
   double price = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double lots = LotsForAllocation(price, allocPct, 0);
   if(lots <= 0) { Print("Skip: allocation below minimum lot (raise equity or AllocationPct)"); return; }
   if(BuyLots(lots, "DT long")) GlobalVariableSet(gvAlloc, allocPct);
  }

//+------------------------------------------------------------------+
//| Already long: move the holding to the new allocation step. Only  |
//| runs when the step changed, so equity drift alone never trades.  |
//+------------------------------------------------------------------+
void Rebalance(double allocPct, double currentLots)
  {
   double stored = GlobalVariableCheck(gvAlloc) ? GlobalVariableGet(gvAlloc) : -1.0;
   if(stored < 0)
     {   // restarted terminal or position opened by an older build: adopt the current step
      GlobalVariableSet(gvAlloc, allocPct);
      PrintFormat("Daily check: long, position open, allocation %.0f%% adopted", allocPct);
      return;
     }
   if(MathAbs(stored - allocPct) < 1e-6)
     {
      PrintFormat("Daily check: long, position open, allocation %.0f%% unchanged", allocPct);
      return;
     }
   double price  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double target = LotsForAllocation(price, allocPct, currentLots);
   double step   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double diff   = target - currentLots;
   PrintFormat("Allocation %.0f%% -> %.0f%%: %.2f -> %.2f lots", stored, allocPct, currentLots, target);
   if(diff <= -step + 1e-9)
     {
      if(target <= 0) { CloseMine("vol scaling below minimum lot"); return; }
      if(ReduceMine(-diff, "vol scaling down")) GlobalVariableSet(gvAlloc, allocPct);
     }
   else if(diff >= step - 1e-9)
     {
      if(!EntriesAllowed()) return;            // keep the old step; retry on the next bar
      double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
      if(diff < vmin) { GlobalVariableSet(gvAlloc, allocPct); return; }   // too small to add
      if(BuyLots(NormalizeDouble(diff, 2), "DT add")) GlobalVariableSet(gvAlloc, allocPct);
     }
   else
      GlobalVariableSet(gvAlloc, allocPct);   // step changed but lots round to the same size
  }

//+------------------------------------------------------------------+
void OnTick()
  {
   if(DailyLossHit())
     {
      if(MyLots() > 0) CloseMine("daily loss limit");
      return;   // nothing more today; the next daily bar re-evaluates the rule
     }

   datetime bar = iTime(_Symbol, PERIOD_D1, 0);
   if(bar == 0 || bar == lastBar) return;   // everything below runs once per new daily bar

   int want = WantLong();
   if(want < 0) return;         // history not ready; retry next tick
   double alloc = TargetAllocationPct();
   if(alloc < 0) return;
   lastBar = bar;

   double lots = MyLots();
   if(want == 1 && lots <= 0) TryEnter(alloc);
   else if(want == 1) Rebalance(alloc, lots);
   else if(want == 0 && lots > 0) CloseMine("trend off (close below SMA / momentum)");
   else PrintFormat("Daily check: flat, no position (next long would be %.0f%% of equity)", alloc);
  }
//+------------------------------------------------------------------+
