# Daily research note 2026-12-22

Automated. Fixed rules, no fitting, no bot setting changed. Past results are not forecasts.

## Data

| Market | bars | first | last | days behind |
|---|---|---|---|---|
| BTC | 12960 | 2021-01-01 | 2026-11-30 | 22 |
| ETH | 12960 | 2021-01-01 | 2026-11-30 | 22 |
| SOL | 12960 | 2021-01-01 | 2026-11-30 | 22 |
| XAUUSD | 29065 | 2022-01-02 | 2026-11-30 | 22 |

## Paper crypto bot

- Mode **paper**, strategy `daily_trend`, equity **10000**, cash 10000, open positions 0, trades logged 0.
- Runs: 145 total, 29 in the last 7 days, longest gap 11.8 h, gaps over 26 h: 0, hours since last run: 3.6.
- Rule vs bot on days the snapshot covers: 206 agree, 64 disagree.

## Candidate screen (daily rules vs the current SMA200 + momentum rule)

Columns: out-of-sample return / max DD %, full return / max DD %, trades, share of positive half-years, worst half-year %, full return-to-drawdown. **bold** = passes all four screens; (!) = fewer than 30 trades, no statistical weight.

### BTC

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule (!) | -6.7 / 18.2 | 114.7 / 38.6 | 28 | 55% | -32.8 | 2.97 |
| sma200_mom_volscaled | -8.8 / 20.1 | 49.1 / 29.3 | 91 | 55% | -27.3 | 1.68 |
| buy_and_hold (!) | -42.2 / 53.1 | 102.5 / 76.7 | 1 | 67% | -56.9 | 1.34 |
| bollinger_mr_trend_filter (!) | 21.3 / 8.5 | 29.6 / 23.1 | 18 | 45% | -18.4 | 1.28 |
| donchian_20_10_long_only | -15.5 / 39.2 | 55.0 / 55.0 | 32 | 67% | -32.1 | 1.00 |
| ensemble_3_slow_rules | -20.4 / 28.6 | 43.8 / 48.7 | 117 | 55% | -23.0 | 0.90 |
| supertrend_10_3_long_flat | -28.8 / 44.1 | 34.9 / 52.4 | 31 | 50% | -32.9 | 0.67 |
| ma_cross_50_200 (!) | -51.3 / 51.7 | 23.6 / 53.3 | 6 | 36% | -24.5 | 0.44 |
| donchian_20_10_long_short | -7.9 / 52.2 | -3.6 / 63.5 | 62 | 50% | -33.7 | -0.06 |
| donchian_55_20_long_short | 4.3 / 28.8 | -18.4 / 50.1 | 32 | 50% | -34.2 | -0.37 |
| supertrend_10_3_long_short | -29.9 / 60.0 | -54.4 / 78.9 | 63 | 58% | -49.1 | -0.69 |

### ETH

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule (!) | 10.2 / 30.2 | 106.8 / 35.4 | 25 | 45% | -15.9 | 3.02 |
| supertrend_10_3_long_flat (!) | 66.7 / 46.2 | 248.9 / 46.2 | 25 | 67% | -20.6 | 5.39 |
| supertrend_10_3_long_short | 223.4 / 40.1 | 137.9 / 58.3 | 51 | 58% | -34.2 | 2.37 |
| bollinger_mr_trend_filter (!) | -8.6 / 24.2 | 56.1 / 24.2 | 18 | 36% | -13.6 | 2.32 |
| donchian_55_20_long_short (!) | 118.4 / 31.6 | 140.6 / 71.3 | 27 | 75% | -46.9 | 1.97 |
| buy_and_hold (!) | -49.9 / 67.7 | 127.6 / 79.3 | 1 | 67% | -70.9 | 1.61 |
| ensemble_3_slow_rules | 0.2 / 44.1 | 44.3 / 44.1 | 107 | 45% | -14.1 | 1.01 |
| sma200_mom_volscaled | -10.2 / 33.0 | 15.7 / 34.3 | 108 | 36% | -10.4 | 0.46 |
| donchian_20_10_long_only | -41.6 / 58.1 | 22.6 / 64.6 | 33 | 33% | -26.1 | 0.35 |
| ma_cross_50_200 (!) | -44.6 / 59.6 | -16.1 / 69.0 | 7 | 36% | -33.8 | -0.23 |
| donchian_20_10_long_short | -8.0 / 46.3 | -26.3 / 82.3 | 62 | 42% | -50.4 | -0.32 |

### SOL

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule | -33.0 / 36.4 | 378.6 / 74.2 | 32 | 36% | -26.1 | 5.10 |
| supertrend_10_3_long_short | 85.3 / 50.7 | 14732.1 / 64.1 | 47 | 58% | -33.4 | 229.87 |
| supertrend_10_3_long_flat (!) | -3.2 / 40.2 | 14069.6 / 64.6 | 23 | 67% | -37.8 | 217.73 |
| donchian_20_10_long_only | 4.7 / 34.9 | 3769.5 / 73.4 | 31 | 58% | -45.4 | 51.34 |
| buy_and_hold (!) | -69.0 / 75.0 | 3829.0 / 96.3 | 1 | 50% | -80.1 | 39.77 |
| donchian_55_20_long_short (!) | -3.8 / 49.6 | 1399.5 / 73.7 | 27 | 67% | -45.4 | 18.98 |
| donchian_20_10_long_short | 18.9 / 42.5 | 1137.8 / 79.2 | 62 | 50% | -62.8 | 14.37 |
| ensemble_3_slow_rules | -13.8 / 37.1 | 754.2 / 65.6 | 110 | 45% | -29.8 | 11.49 |
| ma_cross_50_200 (!) | -70.7 / 72.1 | 299.2 / 78.6 | 7 | 27% | -36.9 | 3.81 |
| sma200_mom_volscaled | -27.0 / 35.7 | 47.3 / 54.9 | 103 | 36% | -20.3 | 0.86 |
| bollinger_mr_trend_filter (!) | 8.4 / 22.5 | 24.9 / 41.4 | 15 | 27% | -12.9 | 0.60 |

### XAUUSD

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule (!) | 32.4 / 20.1 | 132.4 / 20.1 | 8 | 78% | -2.5 | 6.59 |
| **sma200_mom_volscaled** | 33.4 / 5.1 | 105.3 / 6.6 | 77 | 78% | -2.0 | 15.98 |
| ensemble_3_slow_rules | 27.7 / 15.7 | 84.0 / 15.7 | 59 | 78% | -0.8 | 5.35 |
| supertrend_10_3_long_flat (!) | 34.8 / 14.5 | 70.4 / 15.2 | 16 | 70% | -2.9 | 4.65 |
| donchian_20_10_long_only (!) | 16.9 / 15.4 | 53.9 / 15.4 | 19 | 80% | -3.8 | 3.50 |
| ma_cross_50_200 (!) | 22.3 / 27.2 | 89.6 / 27.2 | 2 | 56% | -6.0 | 3.29 |
| buy_and_hold (!) | 9.0 / 35.8 | 100.6 / 35.8 | 1 | 80% | -9.7 | 2.81 |
| donchian_20_10_long_short | 36.2 / 14.7 | 45.1 / 19.6 | 34 | 70% | -9.1 | 2.31 |
| donchian_55_20_long_short (!) | 28.6 / 28.4 | 65.4 / 28.4 | 14 | 70% | -8.4 | 2.30 |
| bollinger_mr_trend_filter (!) | 2.0 / 8.9 | 14.0 / 8.9 | 12 | 44% | -1.1 | 1.56 |
| supertrend_10_3_long_short | 60.0 / 25.0 | 36.2 / 27.7 | 33 | 70% | -13.9 | 1.31 |

### XAUUSD session rules (H1)

| Rule | OOS ret / DD | full ret / DD | trades | PF full |
|---|---|---|---|---|
| asian_range_breakout_1.5R | 0.3 / 16.1 | -3.7 / 25.6 | 1034 | 1.06 |
| asian_range_breakout_1.5R_ema100 | 6.0 / 9.8 | 10.1 / 17.9 | 751 | 1.14 |
| asian_range_breakout_1.0R | -0.4 / 14.8 | -7.0 / 24.4 | 1034 | 1.05 |
| asian_range_breakout_2.0R | 3.2 / 14.8 | -2.1 / 26.9 | 1034 | 1.07 |
| asian_range_breakout_long_only | -6.8 / 10.2 | -15.5 / 23.6 | 603 | 0.96 |
| london_range_07_10_break_to_16 | -11.2 / 19.5 | -27.3 / 32.6 | 1251 | 0.98 |
| pub_london_breakout_777540 | -12.2 / 19.9 | -6.1 / 19.9 | 980 | 1.05 |
| pub_asian_box_ema100_atr_784155 | 7.8 / 3.6 | -4.6 / 15.3 | 452 | 1.06 |

## Proposals (not applied)

- **XAUUSD: sma200_mom_volscaled** passed all screens (OOS 33.4 %, positive half-years 78 %, worst -2.0 %, return/DD 15.98 vs 6.59). Next step: keep it on the daily note for a month of fresh data, then paper trade it beside the current rule.

Any change to a bot or EA parameter still needs the owner's explicit approval of the exact value (see the trading skills). Paper and demo only.
