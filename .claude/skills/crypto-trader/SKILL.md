---
name: crypto-trader
description: Operate, review and tune the autonomous crypto spot bot (BTC/ETH/SOL via ccxt, paper by default). Use when asked about crypto trades, crypto performance, the crypto watchlist or exchange, pausing crypto trading, or moving crypto from paper to live.
---

# Crypto trader skill

- Code: `trading/crypto_bot.py` (bot), `trading/daily_trend.py` (the rule it trades),
  `trading/strategy.py` (the old pullback rule, selectable with `"type": "pullback"`)
- Settings: `config/crypto.json`
- Schedule: `.github/workflows/crypto.yml`, hourly (the rule decides once a day, so late or
  dropped runs are harmless)
- Paper portfolio: `state/crypto_paper.json` (cash, open positions with stop/target, closed trades)
- Log: `logs/crypto.jsonl` (`buy`, `sell`, `closed`, `skip`, `halt`, `summary` events)

## Hard rules

1. **Paper unless the user explicitly says, in this conversation, to trade real money.** Live
   also needs repo variable `ALLOW_LIVE_CRYPTO=yes` and secrets `EXCHANGE_API_KEY` /
   `EXCHANGE_API_SECRET`. Tell the user to create keys with **trade permission only, withdrawals
   disabled**, and IP-restricted if the exchange allows it.
2. **Never raise `strategy.allocation_pct`, `max_position_pct`, `risk_pct`, or anything under
   `risk`** without the user approving the exact new number. Lowering or pausing is always fine.
3. **Never commit keys.** They live only in GitHub secrets.
4. Before changing strategy parameters, backtest old vs new with the `strategy-lab` skill and
   show both results. Run `python -m unittest discover -s tests -t .` before every commit.
5. Never report profits that aren't in the state file or log.

## Common tasks

- **Pause:** `"trading_enabled": false` in `config/crypto.json`, commit, push. Open positions
  are left as they are; to flatten, tell the user and, with their OK, close them in a run.
- **Performance review:** read `state/crypto_paper.json` `closed` list and the latest `summary`
  in the log. Report: equity vs `paper_start_cash`, trade count, win rate, sum of `pnl`,
  largest loss, current open positions with their stops.
- **Change coins:** edit `symbols`. Keep liquid pairs quoted in `quote` on the chosen exchange.
- **Change exchange:** `exchange` is a ccxt id. Default `kraken` (works from US GitHub runners).
  Binance and Bybit block US IPs, so GitHub-hosted runners can't reach them.

## How it trades

Daily trend rule (`type: daily_trend`, since 2026-12-12), long only (spot). Once a day, after
the 00:00 UTC daily close: hold a coin while its close is above the 200-day SMA **and** above
its close 90 days ago; otherwise sell it and hold cash. Each run re-reads the last closed daily
candle and buys or sells so the book matches the rule, so running twice changes nothing.
Position size is 25% of equity per coin (`allocation_pct`, also capped by `max_position_pct`),
60% total exposure, 3 positions, so with all three coins long the third gets 10%. New entries
stop for the day after a 3% drawdown. There is no stop-loss and no profit target: the exit is
the rule turning off, which can be 20-40% below a peak on a single coin. The backtest behind
this: `research/backtests/2026-11-18/daily_trend.md` (100% allocation, single asset); with the
bot's 25%/60% caps expect roughly a quarter to 60% of those percentages.

Old rule (`type: pullback`): 4h trend-pullback with ATR stop/target and trailing stop. It lost
money on all markets in the 2021-2026 backtests and is kept only for comparison.
