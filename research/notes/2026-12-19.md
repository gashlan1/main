# Daily research note 2026-12-19

Automated. Fixed rules, no fitting, no bot setting changed. Past results are not forecasts.

## Data

| Market | bars | first | last | days behind |
|---|---|---|---|---|
| BTC | 12780 | 2021-01-01 | 2026-10-31 | 49 |
| ETH | 12780 | 2021-01-01 | 2026-10-31 | 49 |
| SOL | 12780 | 2021-01-01 | 2026-10-31 | 49 |
| XAUUSD | 28585 | 2022-01-02 | 2026-10-30 | 50 |

## Paper crypto bot

- Mode **paper**, strategy `daily_trend`, equity **10000**, cash 10000, open positions 0, trades logged 0.
- Runs: 78 total, 0 in the last 7 days, longest gap None h, gaps over 26 h: 0, hours since last run: 531.0.
- Rule vs bot: no overlap yet between the log and the data snapshot (snapshot ends {'BTC/USD': '2026-10-31', 'ETH/USD': '2026-10-31', 'SOL/USD': '2026-10-31'}); the check starts once the snapshot is refreshed past the log's first day.

## Candidate screen (daily rules vs the current SMA200 + momentum rule)

Columns: out-of-sample return / max DD %, full return / max DD %, trades, share of positive half-years, worst half-year %, full return-to-drawdown. **bold** = passes all four screens; (!) = fewer than 30 trades, no statistical weight.

### BTC

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule (!) | 1.4 / 13.1 | 133.1 / 38.6 | 28 | 55% | -32.8 | 3.45 |
| buy_and_hold (!) | -24.7 / 53.1 | 163.6 / 76.7 | 1 | 67% | -56.9 | 2.13 |
| sma200_mom_volscaled | -1.0 / 15.2 | 61.9 / 29.3 | 91 | 55% | -27.3 | 2.11 |
| ma_cross_50_200 (!) | -36.6 / 38.0 | 61.0 / 45.1 | 6 | 36% | -19.3 | 1.35 |
| bollinger_mr_trend_filter (!) | 16.9 / 8.5 | 24.9 / 23.1 | 18 | 36% | -18.4 | 1.08 |
| donchian_20_10_long_only | -15.5 / 39.2 | 55.0 / 55.0 | 32 | 67% | -32.1 | 1.00 |
| ensemble_3_slow_rules | -18.3 / 28.6 | 47.6 / 48.7 | 117 | 55% | -23.0 | 0.98 |
| supertrend_10_3_long_flat | -28.8 / 44.1 | 34.9 / 52.4 | 31 | 50% | -32.9 | 0.67 |
| donchian_20_10_long_short | -25.2 / 52.2 | -21.7 / 63.5 | 62 | 50% | -33.7 | -0.34 |
| donchian_55_20_long_short | -13.0 / 28.8 | -32.0 / 50.1 | 31 | 42% | -34.2 | -0.64 |
| supertrend_10_3_long_short | -42.4 / 60.0 | -62.6 / 78.9 | 63 | 58% | -49.1 | -0.79 |

### ETH

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule (!) | 16.9 / 26.1 | 119.2 / 35.4 | 25 | 45% | -15.9 | 3.37 |
| supertrend_10_3_long_flat (!) | 66.7 / 46.2 | 248.9 / 46.2 | 25 | 67% | -20.6 | 5.39 |
| buy_and_hold (!) | -32.1 / 67.7 | 208.4 / 79.3 | 1 | 67% | -70.9 | 2.63 |
| bollinger_mr_trend_filter (!) | -15.0 / 24.2 | 45.2 / 24.2 | 18 | 36% | -13.6 | 1.87 |
| supertrend_10_3_long_short | 165.0 / 40.1 | 94.9 / 58.3 | 51 | 58% | -34.2 | 1.63 |
| donchian_55_20_long_short (!) | 72.8 / 26.2 | 90.3 / 71.3 | 27 | 67% | -46.9 | 1.27 |
| ensemble_3_slow_rules | 2.0 / 44.1 | 46.9 / 44.1 | 107 | 45% | -14.1 | 1.06 |
| sma200_mom_volscaled | -5.7 / 29.8 | 21.5 / 34.3 | 107 | 36% | -10.4 | 0.63 |
| donchian_20_10_long_only | -41.6 / 58.1 | 22.6 / 64.6 | 33 | 33% | -26.1 | 0.35 |
| ma_cross_50_200 (!) | -24.9 / 44.0 | 13.7 / 61.7 | 7 | 36% | -33.8 | 0.22 |
| donchian_20_10_long_short | -17.9 / 46.3 | -34.2 / 82.3 | 61 | 33% | -50.4 | -0.42 |

### SOL

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule | -26.0 / 35.3 | 428.5 / 74.2 | 32 | 45% | -26.1 | 5.77 |
| supertrend_10_3_long_flat (!) | -3.2 / 40.2 | 14069.6 / 64.6 | 23 | 67% | -37.8 | 217.73 |
| supertrend_10_3_long_short | 54.5 / 50.7 | 12265.2 / 64.1 | 47 | 58% | -33.4 | 191.38 |
| buy_and_hold (!) | -59.1 / 75.0 | 5072.7 / 96.3 | 1 | 58% | -80.1 | 52.69 |
| donchian_20_10_long_only | 4.7 / 34.9 | 3769.5 / 73.4 | 31 | 58% | -45.4 | 51.34 |
| donchian_55_20_long_short (!) | -22.5 / 49.6 | 1107.6 / 73.7 | 27 | 67% | -45.4 | 15.02 |
| ensemble_3_slow_rules | -11.2 / 37.1 | 780.0 / 65.6 | 110 | 45% | -29.8 | 11.88 |
| donchian_20_10_long_short | -4.3 / 42.5 | 896.8 / 79.2 | 62 | 50% | -62.8 | 11.33 |
| ma_cross_50_200 (!) | -61.4 / 61.4 | 426.0 / 78.6 | 7 | 27% | -36.9 | 5.42 |
| sma200_mom_volscaled | -19.4 / 29.4 | 62.7 / 54.9 | 103 | 45% | -20.3 | 1.14 |
| bollinger_mr_trend_filter (!) | 19.7 / 14.5 | 37.9 / 41.4 | 15 | 36% | -12.9 | 0.92 |

### XAUUSD

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule (!) | 32.4 / 20.1 | 132.4 / 20.1 | 8 | 78% | -2.5 | 6.59 |
| **sma200_mom_volscaled** | 33.4 / 5.1 | 105.3 / 6.6 | 77 | 78% | -2.0 | 15.98 |
| ensemble_3_slow_rules | 27.7 / 15.7 | 84.0 / 15.7 | 59 | 78% | -0.8 | 5.35 |
| supertrend_10_3_long_flat (!) | 34.8 / 14.5 | 70.4 / 15.2 | 16 | 70% | -2.9 | 4.65 |
| buy_and_hold (!) | 16.7 / 29.7 | 114.7 / 29.7 | 1 | 80% | -7.2 | 3.86 |
| donchian_20_10_long_only (!) | 16.9 / 15.4 | 53.9 / 15.4 | 19 | 80% | -3.8 | 3.50 |
| ma_cross_50_200 (!) | 22.3 / 27.2 | 89.6 / 27.2 | 2 | 56% | -6.0 | 3.29 |
| donchian_55_20_long_short (!) | 21.1 / 27.0 | 55.8 / 27.0 | 14 | 70% | -13.7 | 2.07 |
| donchian_20_10_long_short | 28.7 / 14.7 | 37.1 / 19.6 | 34 | 60% | -9.1 | 1.90 |
| bollinger_mr_trend_filter (!) | 2.0 / 8.9 | 14.0 / 8.9 | 12 | 44% | -1.1 | 1.56 |
| supertrend_10_3_long_short | 51.9 / 25.0 | 29.3 / 27.7 | 33 | 70% | -13.9 | 1.06 |

### XAUUSD session rules (H1)

| Rule | OOS ret / DD | full ret / DD | trades | PF full |
|---|---|---|---|---|
| asian_range_breakout_1.5R | -0.8 / 16.1 | -4.8 / 25.6 | 1023 | 1.06 |
| asian_range_breakout_1.5R_ema100 | 4.5 / 9.8 | 8.4 / 17.9 | 742 | 1.13 |
| asian_range_breakout_1.0R | -2.1 / 14.8 | -8.7 / 24.4 | 1023 | 1.04 |
| asian_range_breakout_2.0R | 1.2 / 14.8 | -4.0 / 26.9 | 1023 | 1.06 |
| asian_range_breakout_long_only | -6.2 / 9.7 | -14.9 / 23.6 | 599 | 0.96 |
| london_range_07_10_break_to_16 | -13.8 / 19.5 | -29.4 / 32.6 | 1230 | 0.97 |
| pub_london_breakout_777540 | -11.0 / 19.9 | -4.8 / 19.9 | 966 | 1.06 |
| pub_asian_box_ema100_atr_784155 | 5.5 / 3.6 | -6.6 / 15.3 | 450 | 1.02 |

## Proposals (not applied)

- **XAUUSD: sma200_mom_volscaled** passed all screens (OOS 33.4 %, positive half-years 78 %, worst -2.0 %, return/DD 15.98 vs 6.59). Next step: keep it on the daily note for a month of fresh data, then paper trade it beside the current rule.

Any change to a bot or EA parameter still needs the owner's explicit approval of the exact value (see the trading skills). Paper and demo only.
