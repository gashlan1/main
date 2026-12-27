---
name: strategy-lab
description: Backtest, compare and safely tune trading strategy parameters for the crypto bot and the gold EA. Use when asked to improve, optimise, test or compare a trading strategy, or whether a change would have made money.
---

# Strategy lab skill

Tool: `python -m trading.backtest` (see `--help`). Uses the exact `trading/daily_trend.py` /
`trading/strategy.py` code the crypto bot runs, so a backtest result is the bot's logic, not an
approximation.

```
python -m trading.backtest --strategy daily_trend --csv research/data/XAUUSD_H1.csv --fee-pct 0.02 --min-bars-per-day 12
python -m trading.backtest --strategy daily_trend --csv research/data/BTCUSDT_4h.csv --fee-pct 0.31 --params '{"use_momentum": false}'
python -m trading.backtest --exchange kraken --symbol BTC/USD --timeframe 4h --limit 720     # old pullback rule
python -m trading.backtest --csv XAUUSD_H1.csv --fee-pct 0.02 --params '{"stop_atr":1.5}'   # old pullback rule
```

`--strategy daily_trend` aggregates intraday CSVs into UTC days (use `--min-bars-per-day 12`
for gold H1 to drop Sunday stubs) and reproduces `research/backtests/2026-11-18/daily_trend.md`
to the cent (asserted by `tests/test_daily_trend.py`). Daily-trend params: `sma_days`,
`momentum_days`, `use_momentum`, `allocation_pct` (100 = the study's single-asset sizing; the
bot uses 25).

Reports: trades, return %, max drawdown %, win rate, profit factor, avg trade, final equity.
`--trades` prints every trade.

## How to tune without fooling yourself

1. **Baseline first.** Run current settings and record the result.
2. **Change one parameter at a time**, in small steps, and run each.
3. **Split the data.** Tune on the older ~70%, then run the chosen settings once on the newest
   ~30% (out-of-sample). If it falls apart there, reject the change.
4. **Prefer robustness over the peak.** Choose settings whose neighbours also do well, not a
   single spike.
5. **Judge drawdown, not just return.** Reject anything with max drawdown worse than about 2× the
   baseline, or fewer than ~30 trades (too few to mean anything).
6. Fees: use the real taker fee (`--fee-pct`; Kraken ~0.26, Binance ~0.1, gold CFD spread ≈ 0.02).
7. Show the user a before/after table and **ask before committing** a parameter change.

Backtests ignore slippage beyond fees, partial fills and outages. Expect live results to be
worse. Never present a backtest as a promise of future returns.

## Full study on real history (preferred)

`research/backtest_runner.py` downloads real data (Binance 4h for BTC/ETH/SOL, Dukascopy H1
for XAUUSD), runs baseline / in-sample / out-of-sample / buy-and-hold / a 27-cell robustness
grid, and writes markdown tables. Run it with the **backtest** GitHub Action (Actions → backtest
→ Run workflow); it commits the report to `research/backtests/<date>/report.md`. Cloud sessions
can't reach the data hosts directly, so always use the Action for real data. Read the latest
report before proposing any parameter change.

The same Action runs `research/daily_trend_study.py` (daily SMA200 trend rule vs buy-and-hold
vs the pullback bot) into `daily_trend.md`. Findings and the improvement roadmap live in
`research/IMPROVEMENT_PLAN.md`; update it when a study changes the picture. Rules for any new
study: fix the rules before running, report every window including the losing ones, flag
windows with few trades, and never fill a gap with an estimate.

## Strategy zoo (other families, fixed rules)

`python research/strategy_zoo.py` runs the strategy families found in the MQL5 gold-EA /
copy-trade survey (`research/STRATEGY_SURVEY.md`) as fixed rules on the data snapshot: daily
Donchian 20/10 and 55/20, SMA 50/200 cross, SuperTrend (10, 3), Bollinger mean reversion with a
trend filter, plus gold-H1 session breakouts (Asian range, EMA100-filtered, and two published
rule sets replicated as written). It writes `research/backtests/<date>/strategy_zoo.{md,json}`
with full / in-sample / out-of-sample columns. Add a new family by adding a function to
`DAILY_RULES` or a parameter set to `SESSION_RULES` with its parameters fixed in advance, run it
on every window, and record the source of the rule. Do not tune a zoo rule and then present
the tuned number; that is the grid search's job, with its own out-of-sample check.

## Daily research note

`research/daily_research.py` (run by the **research** Action every day at 03:17 UTC) writes
`research/notes/<date>.md` and `research/notes/LATEST.md`: data coverage, paper-bot status and
run gaps (`research/paper_vs_backtest.py`), the walk-forward stability table
(`research/walk_forward.py`, calendar half-years), and a candidate screen of every daily rule
against the current one. Start a review by reading `research/notes/LATEST.md`. A **bold** rule
passed all four screens (positive out of sample; positive-period share and worst period no
worse than the current rule; higher return-to-drawdown). That is a proposal to study and paper
trade beside the current rule, never a reason to edit `config/` or the EA inputs on its own.
The data refresh is incremental: `backtest_runner.py fetch-crypto fetch-gold` downloads only
months after the snapshot's last bar.
