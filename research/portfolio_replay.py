#!/usr/bin/env python3
"""Portfolio replay: run the real trading/crypto_bot.py code day by day over the data
snapshot in research/data, all configured symbols together, with config/crypto.json's
caps (25 % per coin, 60 % total, 3 positions). This is the "portfolio-level backtest with
the real caps" step of IMPROVEMENT_PLAN.md §4.

Fills at each day's open (as in daily_trend_study.py), paper fee + slippage from the
config. One run per day, so the intraday daily-loss halt never fires here.

  python research/portfolio_replay.py            # prints full-period and out-of-sample stats
"""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from trading import backtest, crypto_bot, daily_trend  # noqa: E402

SPLIT = dt.datetime(2025, 1, 31, tzinfo=dt.timezone.utc)  # the main study's crypto split
FILES = {"BTC/USD": "BTCUSDT_4h.csv", "ETH/USD": "ETHUSDT_4h.csv", "SOL/USD": "SOLUSDT_4h.csv"}


class ReplayMarket:
    def __init__(self, data):
        self.data, self.i = data, 0

    def ohlcv(self, symbol, timeframe):
        return self.data[symbol][: self.i + 1]  # the bot drops the last (forming) day

    def price(self, symbol):
        return self.data[symbol][self.i][1]  # fill at the day's open


def drawdown(curve):
    peak, dd = curve[0], 0.0
    for v in curve:
        peak = max(peak, v)
        dd = max(dd, (peak - v) / peak * 100)
    return dd


def main():
    cfg = json.loads((ROOT / "config" / "crypto.json").read_text())
    cfg["trading_enabled"] = True
    data = {s: daily_trend.to_daily(backtest.load_csv(ROOT / "research" / "data" / FILES[s])) for s in cfg["symbols"]}
    n = min(len(v) for v in data.values())
    crypto_bot.log = lambda e: None
    state = {"cash": 10_000.0, "positions": {}}
    broker = crypto_bot.PaperBroker(state, cfg["fee_pct"], cfg["slippage_pct"])
    market, curve, days = ReplayMarket(data), [], []
    for i in range(n):
        market.i = i
        day = dt.datetime.fromtimestamp(data[cfg["symbols"][0]][i][0] / 1000, dt.timezone.utc)
        crypto_bot.now = lambda d=day: d
        crypto_bot.run(cfg, market, broker, state)
        curve.append(crypto_bot.equity(state, broker, {s: data[s][i][4] for s in cfg["symbols"]}))
        days.append(day)
    full = backtest.summarize(state.get("closed", []), curve, 10_000.0)
    full.pop("trade_list")
    k = next(i for i, d in enumerate(days) if d >= SPLIT)
    out = {
        "config": {"symbols": cfg["symbols"], "strategy": cfg["strategy"], "risk": cfg["risk"],
                   "fee_pct": cfg["fee_pct"], "slippage_pct": cfg["slippage_pct"]},
        "full": {"dates": f"{days[0]:%Y-%m-%d} to {days[-1]:%Y-%m-%d}", "days": n, **full,
                 "open_at_end": sorted(state["positions"])},
        "out_of_sample": {"dates": f"{days[k]:%Y-%m-%d} to {days[-1]:%Y-%m-%d}",
                          "return_pct": round((curve[-1] / curve[k] - 1) * 100, 2),
                          "max_drawdown_pct": round(drawdown(curve[k:]), 2)},
    }
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
