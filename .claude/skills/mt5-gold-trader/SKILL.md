---
name: mt5-gold-trader
description: Install, configure, backtest and tune the XAUUSD (gold) Expert Advisor for MetaTrader 5. Use when asked about gold/XAUUSD trading, MT5, the Expert Advisor, the Strategy Tester, or VPS setup for MT5.
---

# MT5 gold trader skill

- EA source: `mt5/XAUUSD_DailyTrend.mq5` (current: daily SMA200 + 90-day momentum, long only,
  volatility-scaled size since 1.10). Preset: `mt5/XAUUSD_DailyTrend.set` (defaults, no optimisation).
- Reference logic (same rules): `trading/daily_trend.py`; backtest with
  `python -m trading.backtest --strategy daily_trend --csv research/data/XAUUSD_H1.csv --fee-pct 0.02 --min-bars-per-day 12`
  (add `--vol-target-pct 0` to see the fixed-size version the EA used before 1.10)
- Validation protocol before any money, demo included: `mt5/VALIDATION.md`
- Old EA kept for comparison: `mt5/XAUUSD_TrendPullback.mq5` (rules in `trading/strategy.py`);
  it lost money on 2022-2026 gold history in every tested setting.
- The EA runs **inside the user's MT5 terminal** (their PC or a Windows VPS). It can't run on
  GitHub Actions, and this cloud session can't reach their broker.

## Hard rules

1. **Demo account first.** Never tell the user to attach the EA to a live account until they've
   run it on demo for at least a few weeks and reviewed the results with you.
2. **Never raise `InpAllocationPct` above 100 (1x notional, no leverage) or
   `InpMaxDailyLossPct` above 3.0** without the user approving the exact number. Vol scaling
   (`InpVolTargetPct`) only ever shrinks the position below `InpAllocationPct`; raising the
   target above 15 or the floor above 25 is also a parameter change that needs the before/after
   backtest and the user's explicit yes. For the old
   EA the same applies to `InpRiskPct` above 1.0. Never set `InpDisasterStopPct` to 0 unless the
   user asks.
3. Any change to entry/exit rules: change `daily_trend.py` and the EA together so they stay in
   sync, and backtest before/after (strategy-lab skill or MT5 Strategy Tester).
4. You can't compile MQL5 here. After editing the EA, tell the user to press **Compile (F7)** in
   MetaEditor and paste back any errors.

## Install (walk the user through this)

1. MT5 → **File → Open Data Folder** → `MQL5/Experts/`, copy `XAUUSD_DailyTrend.mq5` in.
2. Open it in MetaEditor (F4), press **Compile**. There should be 0 errors.
3. In MT5, enable the **Algo Trading** button on the toolbar.
4. Open an XAUUSD chart (any timeframe; the EA always reads D1 bars), drag the EA onto it, tick
   **Allow Algo Trading**, set inputs, click OK. The chart needs 200+ daily bars of history.
5. Check the **Experts** tab for "BUY ... -> ok", "Daily check: ..." or "Skip: ..." messages.
   The EA acts once per new daily bar, so a quiet log for a day is normal.
6. To run 24/5 without their PC on, use a Windows VPS near the broker's server (many brokers
   offer one, or the built-in MQL5 VPS).

Symbol names vary by broker (`XAUUSD`, `XAUUSD.m`, `GOLD`). The EA trades the chart's symbol.

## Backtest

- **MT5 Strategy Tester** (Ctrl+R): Expert = XAUUSD_DailyTrend, symbol XAUUSD, D1, "Open prices
  only" is enough for a daily rule, at least 3 years. Expect about 2 round trips a year plus
  roughly one resize a month. With the default 15 % vol target the 2022-2026 Python study gave
  +109 % with a 6.5 % max drawdown; with `InpVolTargetPct = 0` (fixed 1x) +132 % with a 20 %
  drawdown (`research/backtests/2026-12-21/vol_scaling.md`). Do not optimise the SMA, momentum
  length or vol target on a few years of one market; the `.set` file has optimisation off.
- **Python cross-check:** `python -m trading.backtest --strategy daily_trend --csv research/data/XAUUSD_H1.csv --fee-pct 0.02 --min-bars-per-day 12`
  reproduces the published study exactly (a unit test asserts it). For the user's own broker
  data, export bars (MT5 → View → Symbols → Bars → XAUUSD, H1 → Export) and point `--csv` at
  the file. Expect small differences: broker server time shifts the daily close vs UTC.

## Inputs that matter most

| Input | Default | Notes |
|---|---|---|
| `InpAllocationPct` | 100 | Maximum notional as % of equity when long. 100 = 1x. Lower it to cut drawdown proportionally. Also capped at `InpMaxMarginPct` of free margin. |
| `InpVolTargetPct` | 15 | Annualised volatility target. When long, size = `AllocationPct` × min(1, target / realised 20-day vol), in `InpVolStepPct` (25) steps, never below `InpVolFloorPct` (25). 0 = fixed size (pre-1.10 behaviour). Resizes happen at the daily open only when the step changes; a restart adopts the current step without trading. |
| `InpMaxDailyLossPct` | 3.0 | Closes the position and stops for the day; the next daily bar re-evaluates and may re-enter. Gold moves 3% in a day a few times a year, so this bites rarely. |
| `InpDisasterStopPct` | 10 | Server-side stop below entry, there only for a flash crash or a dead terminal. Not trailed. |
| `InpUseMomentum` | true | Off = plain SMA200 rule (more time in the market, deeper drawdowns in the study). |
| `InpMaxSpreadPoints` | 60 | Blocks entries when the spread is wide (rollover, news). About 2× the broker's normal spread. |
| `InpMagic` | 20261212 | Change if running several copies; the old EA uses 20261104. |

Weekend and news gaps are part of this strategy: it holds through them. The daily loss lock
and disaster stop are the only protection, and a gap can fill beyond either.
