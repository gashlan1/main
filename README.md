# Trading bots

This repo also holds **Hemline**, a static designer hub website in `site/` (see `site/README.md`).

Three autonomous bots, all **paper/demo by default**, each with hard risk limits and a kill switch.

| Bot | Market | Runs on | Code | Settings |
|---|---|---|---|---|
| Stocks | US ETFs via Alpaca | GitHub Actions, hourly in market hours | `bot/trader.py` | `config.json` |
| Crypto | BTC, ETH, SOL spot via ccxt (Kraken) | GitHub Actions, hourly | `trading/crypto_bot.py` | `config/crypto.json` |
| Gold | XAUUSD on MetaTrader 5 | Your MT5 terminal / Windows VPS | `mt5/XAUUSD_DailyTrend.mq5` | EA inputs |

Crypto and gold share one strategy (`trading/daily_trend.py`), a **daily trend rule**: be long
while the daily close is above its 200-day average and above the close 90 days ago, otherwise
hold cash. One decision per day, no profit target, no intraday stop; the position is a fixed
share of equity (25 % per coin for the crypto bot, 1x notional for the gold EA by default).

The original 4h/1h **trend-pullback** strategy (`trading/strategy.py`, `mt5/XAUUSD_TrendPullback.mq5`)
is kept for comparison and can be re-enabled with `"strategy": {"type": "pullback"}`.

Claude skills in `.claude/skills/`: `trader` (stocks), `crypto-trader`, `mt5-gold-trader`,
`strategy-lab` (backtesting and safe tuning).

**Status (2026-12-12):** backtests on real 2021–2026 data showed the trend-pullback strategy
losing money on all four markets, in and out of sample, while the daily 200-day trend rule
beat it everywhere and beat buy-and-hold on gold (`research/backtests/2026-11-18/`). The crypto
paper bot and the gold EA now run the daily rule; the paper bot's first live-price results
start accumulating from here. See `research/IMPROVEMENT_PLAN.md` before changing anything or
trading real money. The bots stay in paper mode.

## Crypto bot setup

Paper mode needs **no keys**. Merge to the default branch and it starts on the next hour,
simulating fills on live Kraken prices with $10,000 of paper cash. Portfolio:
`state/crypto_paper.json`. Log: `logs/crypto.jsonl`. Try it first via **Actions → crypto → Run
workflow** with `dry_run`.

Live (only after paper results you're happy with): create exchange API keys with **trading
only, withdrawals disabled**, add secrets `EXCHANGE_API_KEY` / `EXCHANGE_API_SECRET`, set
`"mode": "live"`, and add repo variable `ALLOW_LIVE_CRYPTO=yes`. Note that Binance and Bybit
block US IPs, so GitHub-hosted runners can't reach them.

## Gold EA setup (MT5)

1. Open a **demo** account with an MT5 broker.
2. MT5 → File → Open Data Folder → `MQL5/Experts/`, copy in `mt5/XAUUSD_DailyTrend.mq5`.
3. Open it in MetaEditor (F4) and press Compile (F7).
4. Turn on **Algo Trading**, then drag the EA onto an XAUUSD chart (any timeframe; it reads D1).
5. Backtest first in the Strategy Tester (Ctrl+R) on 3+ years of D1 data.
6. To run 24/5, host MT5 on a Windows VPS, **or** skip the VPS: `trading/mt5_bridge.py` runs the
   same rule on a demo account through MetaApi from the `mt5-demo` GitHub Action (demo accounts
   only, orders only when `MT5_DEMO_EXECUTE=yes`; MetaApi is a paid service). Setup steps are in the mt5-gold-trader skill.

Defaults (`mt5/XAUUSD_DailyTrend.set`): up to 100 % of equity as notional when long (1x, no
leverage), scaled down to a 15 % volatility target in 25 % steps, 3 % daily loss lock, 10 %
disaster stop on the server, spread filter. On 2022–2026 history the vol-scaled version returned
+109 % with a 6.5 % max drawdown against +132 % / 20 % for the fixed size
(`research/backtests/2026-12-21/vol_scaling.md`); set `InpVolTargetPct = 0` for the fixed size.
Backtests are not forecasts. Before any money, including demo, follow `mt5/VALIDATION.md`.

## Stocks bot setup

Add Alpaca **paper** keys as secrets `ALPACA_API_KEY` / `ALPACA_SECRET_KEY`. Live requires
`"mode": "live"` in `config.json` and repo variable `ALLOW_LIVE=yes`.

## Backtesting

```
python -m trading.backtest --strategy daily_trend --csv research/data/XAUUSD_H1.csv --fee-pct 0.02 --min-bars-per-day 12
python -m trading.backtest --strategy daily_trend --csv research/data/BTCUSDT_4h.csv --fee-pct 0.31
python -m trading.backtest --exchange kraken --symbol BTC/USD --timeframe 4h      # old pullback rule
python research/strategy_zoo.py    # other strategy families (Donchian, SuperTrend, session breakouts) on the same data
```

What the best-selling MT5 gold EAs and copy-trade signals do, and how those families did on
our data: `research/STRATEGY_SURVEY.md` (2026-12-19).

Daily improvement loop: the **research** Action refreshes the data snapshot, reruns the fixed-rule
studies (`research/strategy_zoo.py`, `research/walk_forward.py`), checks the paper log against
the rule (`research/paper_vs_backtest.py`) and writes `research/notes/LATEST.md` with any rule
that passed the pre-registered screens. It proposes; it never changes a setting.

## Tests

```
pip install -r requirements.txt
python -m unittest discover -s tests -t .
```

**Risk warning:** no strategy is guaranteed to make money. Backtests and paper results
overstate live performance. Only trade real money you can afford to lose.
