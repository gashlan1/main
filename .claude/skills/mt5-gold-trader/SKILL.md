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
- **Connected demo without a VPS:** `trading/mt5_bridge.py` runs the same rule on an MT5 demo
  account through MetaApi (metaapi.cloud, REST, **a paid service**) from GitHub Actions
  (`.github/workflows/mt5_demo.yml`, weekdays 01:25 UTC). Config `config/mt5_demo.json`; log
  `logs/mt5_demo.jsonl`; state `state/mt5_demo.json`. Demo accounts only: the bridge halts on
  any account whose type is not ACCOUNT_TRADE_MODE_DEMO, and sends orders only with
  `--execute` plus env `MT5_DEMO_EXECUTE=yes`. It manages only positions with its magic number.
  Its loss lock compares equity with the previous run, so it cannot stop a loss during the day;
  between runs only the 10 % disaster stop at the broker protects the position.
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

## Connected demo through MetaApi (walk the user through this)

1. MT5 terminal → File → Open an Account → pick a demo server (MetaQuotes-Demo or the broker's
   demo) → note login, password and server name.
2. Cost first: tell the user to read metaapi.cloud pricing before adding a card. On 2027-01-01
   it listed a $30/month subscription (one-time trial, one MT account included) plus
   pay-as-you-go account hosting. Running the EA in their own Windows MT5 costs nothing extra.
   Then sign up at app.metaapi.cloud. Accounts → Add account → MT5, the
   login/password/server from step 1, region (keep it; it is in the API hostnames) → Deploy.
   Copy the **account id** and, from the API access page, the **token**.
3. GitHub repo → Settings → Secrets: `METAAPI_TOKEN`, `METAAPI_ACCOUNT_ID`. Variables:
   `METAAPI_ENABLED=yes` (turns the workflow on), `MT5_DEMO_EXECUTE=yes` (lets it send orders;
   leave unset for a week of dry runs first). If the region is not new-york, set `"region"` in
   `config/mt5_demo.json`.
4. Run the `mt5-demo` workflow by hand once (workflow_dispatch, execute unticked). The summary
   line in `logs/mt5_demo.jsonl` shows broker, server, equity, `want_long`, `alloc_pct` and the
   actions it *would* take.
5. Compare with the Python backtest on the same dates as `mt5/VALIDATION.md` step 3 says.

Never put the token or account id in the repo or in chat. The bridge reads only the
environment. The EA in the user's own terminal and the bridge must not run on the same demo
account at once (they share a magic number, so both would manage the same positions). Use a
hedging demo account: on a netting account MT5 merges hand-opened gold trades into the bridge's
position and it can no longer tell them apart.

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
