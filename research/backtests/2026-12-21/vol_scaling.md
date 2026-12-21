# Gold EA sizing study: fixed vs volatility-scaled allocation

Data: XAUUSD H1 (Dukascopy bid), 2022-01-02 to 2026-10-30, UTC days with >= 12 bars. Start $10,000, fee 0.02 % per side, decision at daily close, fill at next open. Rule: close > SMA200 and > close 90 days ago, long only. Same code the bot and the EA use (`trading/backtest.py run_daily_backtest`, resize at next open, fee on the traded part only).

These are backtests on one market and under five years. They are not forecasts. 8 round trips in every row means the entry/exit statistics are thin; the sizing rule changes 50-75 position sizes inside those trips, which is where the drawdown difference comes from.

## Production backtester (`python -m trading.backtest --strategy daily_trend ... --vol-target-pct N`)

| vol target | return % | max DD % | return/DD | round trips | resizes |
|---|---|---|---|---|---|
| off (fixed 100 %) | 132.4 | 20.1 | 6.59 | 8 | 0 |
| 10 % | 59.5 | 6.0 | 9.97 | 8 | 74 |
| 15 % | 108.6 | 6.5 | 16.58 | 8 | 69 |
| 20 % | 115.6 | 11.7 | 9.85 | 8 | 50 |
| 25 % | 130.2 | 14.4 | 9.06 | 8 | 28 |

## Strategy-zoo engine (closes and reopens on every resize, so it pays more fees), with in-sample / out-of-sample split at 2025-05-21 and calendar half-year walk-forward

| vol target | full ret/DD/trades | in-sample | out-of-sample | positive half-years | worst half-year % |
|---|---|---|---|---|---|
| off | 132.4 / 20.1 / 8 | 73.9 / 8.0 / 6 | 32.4 / 20.1 / 3 | 7/9 | -2.51 |
| 10 % | 57.5 / 6.0 / 82 | 32.8 / 4.7 / 66 | 18.3 / 6.0 / 17 | 7/9 | -1.21 |
| 15 % | 105.3 / 6.6 / 77 | 53.2 / 6.6 / 56 | 33.4 / 5.1 / 22 | 7/9 | -2.04 |
| 20 % | 113.1 / 11.9 / 58 | 61.8 / 7.5 / 34 | 31.1 / 11.9 / 25 | 7/9 | -2.5 |
| 25 % | 128.7 / 14.5 / 36 | 69.0 / 8.0 / 17 | 34.3 / 14.5 / 20 | 7/9 | -2.51 |

## Reading

- Every vol target cuts the maximum drawdown by more than it cuts the return, except 25 %, which is close to the fixed rule in both.
- 15 % is the pre-registered default from the 2026-12-19 walk-forward (research/notes/2026-12-19.md), not the best cell in this table; 20 % returns slightly more at nearly twice the drawdown. The choice is not fitted here.
- Out of sample (2025-05-21 onward) the 15 % rule earned about the same as the fixed rule (33 % vs 32 %) with a quarter of the drawdown.
- Cost of the rule: 69 resizes in under five years, about one a month, each a partial close or an add at the daily open. On a $10,000 account at gold ~$2,000-4,000/oz that is 0.01-lot steps; brokers with a 0.01 minimum lot can follow it, a 0.1 minimum cannot (the EA then holds its step until the change is a whole lot).
- The crypto study (research/backtests/2026-12-19/strategy_zoo.md) found vol scaling at 50 % target cut returns far more than drawdown on BTC/ETH/SOL, so config/crypto.json keeps `vol_target_pct` at 0.

