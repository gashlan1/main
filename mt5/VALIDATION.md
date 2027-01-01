# Gold EA validation protocol

The order of steps is the point: each one can only show that the EA is *not* broken, never
that it will make money. Skip none. Record the numbers in `research/notes/` so the next review
can compare.

## 0. What "good" looks like (from the Python study, 2022-01 to 2026-10, $10,000, 0.02 % fee)

| version | return % | max DD % | round trips | resizes |
|---|---|---|---|---|
| 1.00 fixed 1x (`InpVolTargetPct = 0`) | 132.4 | 20.1 | 8 | 0 |
| 1.10 vol target 15 % (default) | 108.6 | 6.5 | 8 | 69 |

Source: `research/backtests/2026-12-21/vol_scaling.md`. Backtests on one market and under
five years; not a forecast. Expect the live edge, if any, to be smaller.

## 1. Compile

MetaEditor → open `XAUUSD_DailyTrend.mq5` → Compile (F7). Zero errors, zero warnings that
mention the EA. Paste any error back to the mt5-gold-trader skill.

## 2. Strategy Tester, same rules as the study

Settings (Ctrl+R):

- Expert `XAUUSD_DailyTrend`, inputs → Load `XAUUSD_DailyTrend.set`
- Symbol XAUUSD (or the broker's gold symbol), period **D1**
- Dates 2022-01-01 to the last complete month; deposit **10000 USD**, leverage as the broker
- Model **Every tick based on real ticks** for the final run ("Open prices only" is fine for a
  first pass; the EA only acts on the first tick of a day)
- Optimisation **Disabled**

Run twice: once with the `.set` defaults, once with `InpVolTargetPct = 0`. Compare with the
table above. Accept when:

- round trips are 7 to 10 and the entry/exit dates match the Python trade list within a day
  (`python -m trading.backtest --strategy daily_trend --csv <broker H1 export> --fee-pct 0.02 --min-bars-per-day 12 --trades`
  with the broker's own bars exported from View → Symbols → Bars);
- return is within about 15 points and max drawdown within about 3 points of the Python
  number for the same inputs. Larger gaps mean a different daily close (broker server time vs
  UTC), a different spread model, or a bug. Find out which before going on;
- the `.set` run shows resizes in the journal ("REDUCE" / "DT add") about monthly and the
  drawdown is clearly below the fixed-size run.

Do **not** optimise any input. If a broker's minimum lot is 0.1, the 25 % steps cannot be
followed on $10,000 and the journal will say "too small to add"; that is expected, not a bug.

## 3. Demo forward test, at least 3 months

Two ways to run it; pick one per demo account, never both on the same account:

- **Terminal:** demo account, same broker and symbol you would use later, `.set` defaults,
  Algo Trading on, VPS or a PC that stays on.
- **Cloud (no VPS):** the same rule through MetaApi from GitHub Actions
  (`trading/mt5_bridge.py`, workflow `mt5-demo`, setup in the mt5-gold-trader skill). It logs
  a summary per weekday to `logs/mt5_demo.jsonl` and refuses any account that is not a demo.
  MetaApi is a paid service. Unlike the EA, which checks the 3 % daily loss on every tick, the
  bridge checks it once per run against the previous run, so results can differ on such days.

Then, whichever way:
- Every week, note in `research/notes/`: equity, open lots, the EA's allocation step from the
  journal, the daily-check lines, and anything the EA skipped (spread, trading disabled, margin).
- Every month, run `python -m trading.backtest --strategy daily_trend ...` on the broker's
  exported bars for the same dates and compare: the EA's position (long or flat, which step)
  must equal the Python position on every day. One mismatch is a bug to explain, not noise.
- The `research` Action's daily note (`research/notes/LATEST.md`) keeps judging the rule on
  fresh data; a screen failure there during the demo period is a reason to pause, not tune.

## 4. Before live money (user decision, never the agent's)

- Steps 1 to 3 passed and written down.
- The account is one you can lose in full; the EA holds through weekends and news gaps.
- Keep the defaults: `InpAllocationPct` 100, `InpMaxDailyLossPct` 3.0, `InpVolTargetPct` 15,
  `InpDisasterStopPct` 10. A change to any of them is a new backtest and a new demo period.
- Start with the smallest deposit that gives at least four 0.01-lot steps at the current gold
  price (so the vol scaling can actually step), not with the full intended amount.
