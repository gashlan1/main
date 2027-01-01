# Daily research note 2027-01-01

Automated. Fixed rules, no fitting, no bot setting changed. Past results are not forecasts.

## Data

| Market | bars | first | last | days behind |
|---|---|---|---|---|
| BTC | 13146 | 2021-01-01 | 2026-12-31 | 1 |
| ETH | 13146 | 2021-01-01 | 2026-12-31 | 1 |
| SOL | 13146 | 2021-01-01 | 2026-12-31 | 1 |
| XAUUSD | 29567 | 2022-01-02 | 2026-12-31 | 1 |

## Paper crypto bot

- Mode **paper**, strategy `daily_trend`, equity **10000**, cash 10000, open positions 0, trades logged 0.
- Runs: 182 total, 25 in the last 7 days, longest gap 10.3 h, gaps over 26 h: 0, hours since last run: 7.4.
- Rule vs bot on days the snapshot covers: 482 agree, 64 disagree.

## Candidate screen (daily rules vs the current SMA200 + momentum rule)

Columns: out-of-sample return / max DD %, full return / max DD %, trades, share of positive half-years, worst half-year %, full return-to-drawdown. **bold** = passes all four screens; (!) = fewer than 30 trades, no statistical weight.

### BTC

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule (!) | -6.7 / 18.2 | 114.7 / 38.6 | 28 | 55% | -32.8 | 2.97 |
| sma200_mom_volscaled | -8.8 / 20.1 | 49.1 / 29.3 | 91 | 55% | -27.3 | 1.68 |
| bollinger_mr_trend_filter (!) | 21.3 / 8.5 | 29.6 / 23.1 | 18 | 45% | -18.4 | 1.28 |
| donchian_20_10_long_only | -15.5 / 39.2 | 55.0 / 55.0 | 32 | 67% | -32.1 | 1.00 |
| ensemble_3_slow_rules | -20.4 / 28.6 | 43.8 / 48.7 | 117 | 55% | -23.0 | 0.90 |
| buy_and_hold (!) | -52.2 / 65.6 | 67.7 / 76.7 | 1 | 58% | -56.9 | 0.88 |
| supertrend_10_3_long_flat | -28.8 / 44.1 | 34.9 / 52.4 | 31 | 50% | -32.9 | 0.67 |
| donchian_20_10_long_short | 1.9 / 52.2 | 6.7 / 63.5 | 62 | 50% | -33.7 | 0.11 |
| ma_cross_50_200 (!) | -62.9 / 62.9 | -5.7 / 64.1 | 6 | 36% | -42.4 | -0.09 |
| donchian_55_20_long_short | 16.3 / 28.8 | -9.1 / 50.1 | 32 | 50% | -34.2 | -0.18 |
| supertrend_10_3_long_short | -22.7 / 60.0 | -49.7 / 78.9 | 63 | 58% | -49.1 | -0.63 |

### ETH

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule (!) | 10.2 / 30.2 | 106.8 / 35.4 | 25 | 45% | -15.9 | 3.02 |
| supertrend_10_3_long_flat (!) | 66.7 / 46.2 | 248.9 / 46.2 | 25 | 67% | -20.6 | 5.39 |
| supertrend_10_3_long_short | 230.0 / 40.1 | 142.7 / 58.3 | 51 | 58% | -34.2 | 2.45 |
| bollinger_mr_trend_filter (!) | -8.6 / 24.2 | 56.1 / 24.2 | 18 | 36% | -13.6 | 2.32 |
| donchian_55_20_long_short (!) | 123.5 / 31.6 | 146.2 / 71.3 | 27 | 75% | -46.9 | 2.05 |
| buy_and_hold (!) | -51.9 / 72.6 | 118.6 / 79.3 | 1 | 67% | -70.9 | 1.50 |
| ensemble_3_slow_rules | 0.2 / 44.1 | 44.3 / 44.1 | 107 | 45% | -14.1 | 1.01 |
| sma200_mom_volscaled | -10.2 / 33.0 | 15.7 / 34.3 | 108 | 36% | -10.4 | 0.46 |
| donchian_20_10_long_only | -41.6 / 58.1 | 22.6 / 64.6 | 33 | 33% | -26.1 | 0.35 |
| ma_cross_50_200 (!) | -44.7 / 59.6 | -16.2 / 69.0 | 7 | 36% | -33.8 | -0.24 |
| donchian_20_10_long_short | -4.3 / 46.3 | -23.4 / 82.3 | 62 | 42% | -50.4 | -0.28 |

### SOL

| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |
|---|---|---|---|---|---|---|
| current rule | -33.0 / 36.4 | 378.6 / 74.2 | 32 | 36% | -26.1 | 5.10 |
| supertrend_10_3_long_short | 102.4 / 50.7 | 16102.5 / 64.1 | 47 | 58% | -33.4 | 251.25 |
| supertrend_10_3_long_flat (!) | -3.2 / 40.2 | 14069.6 / 64.6 | 23 | 67% | -37.8 | 217.73 |
| donchian_20_10_long_only | 4.7 / 34.9 | 3769.5 / 73.4 | 31 | 58% | -45.4 | 51.34 |
| buy_and_hold (!) | -74.5 / 78.3 | 3138.1 / 96.3 | 1 | 50% | -80.1 | 32.60 |
| donchian_55_20_long_short (!) | 6.6 / 49.6 | 1561.7 / 73.7 | 27 | 67% | -45.4 | 21.18 |
| donchian_20_10_long_short | 31.7 / 42.5 | 1271.6 / 79.2 | 62 | 50% | -62.8 | 16.07 |
| ensemble_3_slow_rules | -13.8 / 37.1 | 754.2 / 65.6 | 110 | 45% | -29.8 | 11.49 |
| ma_cross_50_200 (!) | -71.5 / 72.1 | 288.1 / 78.6 | 7 | 27% | -36.9 | 3.66 |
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
| buy_and_hold (!) | 7.7 / 36.1 | 98.2 / 36.1 | 1 | 80% | -10.7 | 2.72 |
| donchian_55_20_long_short (!) | 29.8 / 28.4 | 67.0 / 28.4 | 14 | 70% | -7.5 | 2.36 |
| donchian_20_10_long_short | 29.2 / 14.7 | 37.7 / 19.6 | 35 | 60% | -9.1 | 1.93 |
| bollinger_mr_trend_filter (!) | 2.0 / 8.9 | 14.0 / 8.9 | 12 | 44% | -1.1 | 1.56 |
| supertrend_10_3_long_short | 61.4 / 25.0 | 37.4 / 27.7 | 33 | 70% | -13.9 | 1.35 |

### XAUUSD session rules (H1)

| Rule | OOS ret / DD | full ret / DD | trades | PF full |
|---|---|---|---|---|
| asian_range_breakout_1.5R | 2.6 / 16.1 | -1.5 / 25.6 | 1050 | 1.07 |
| asian_range_breakout_1.5R_ema100 | 9.2 / 9.8 | 13.3 / 17.9 | 763 | 1.15 |
| asian_range_breakout_1.0R | 1.8 / 14.8 | -4.9 / 24.4 | 1050 | 1.06 |
| asian_range_breakout_2.0R | 4.5 / 14.8 | -0.8 / 26.9 | 1050 | 1.07 |
| asian_range_breakout_long_only | -6.4 / 10.6 | -15.1 / 23.6 | 613 | 0.96 |
| london_range_07_10_break_to_16 | -11.9 / 19.5 | -27.9 / 32.6 | 1273 | 0.98 |
| pub_london_breakout_777540 | -13.6 / 19.9 | -7.6 / 19.9 | 998 | 1.05 |
| pub_asian_box_ema100_atr_784155 | 11.2 / 3.6 | -1.6 / 15.3 | 457 | 1.1 |

## Proposals (not applied)

- **XAUUSD: sma200_mom_volscaled** passed all screens (OOS 33.4 %, positive half-years 78 %, worst -2.0 %, return/DD 15.98 vs 6.59). Next step: keep it on the daily note for a month of fresh data, then paper trade it beside the current rule.

Any change to a bot or EA parameter still needs the owner's explicit approval of the exact value (see the trading skills). Paper and demo only.
