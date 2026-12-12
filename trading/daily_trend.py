"""Daily trend-following rule shared by the crypto bot, the backtester and (as a
reference port) the MT5 gold EA mt5/XAUUSD_DailyTrend.mq5.

This is the rule research/daily_trend_study.py tested on 2021-2026 history
(research/backtests/2026-11-18/daily_trend.md). Long only, one decision per day:

  Long   the daily close is above its `sma_days` simple moving average and,
         when `use_momentum` is on, above the close `momentum_days` days earlier
  Flat   otherwise (sell everything, hold cash)
  Size   `allocation_pct` of equity when long. The crypto bot further caps this
         at strategy.max_position_pct per coin and risk.max_total_exposure_pct
         overall; the backtester uses it as given (100 = the study's sizing).

No profit target and no intraday stop: winners run until the trend ends, and
the drawdown of the position is the price of staying in the trend. Expect
drawdowns of 20-40 % on single assets (see the study) and size accordingly.
"""

DEFAULTS = {
    "type": "daily_trend",
    "sma_days": 200,
    "momentum_days": 90,
    "use_momentum": True,
    "allocation_pct": 100.0,
}

DAY_MS = 86_400_000


def sma(values, n):
    """Simple moving average; None until n values are available."""
    out, acc = [None] * len(values), 0.0
    for i, v in enumerate(values):
        acc += v
        if i >= n:
            acc -= values[i - n]
        if i >= n - 1:
            out[i] = acc / n
    return out


def warmup(p):
    """Closed daily candles needed before the first decision."""
    return max(p["sma_days"], p["momentum_days"] + 1 if p["use_momentum"] else 0)


def want_long(closes, i, p, sma_values=None):
    """Decision on closed daily candle i: True long, False flat, None not enough history."""
    if i < warmup(p) - 1:
        return None
    s = (sma_values or sma(closes, p["sma_days"]))[i]
    if s is None:
        return None
    if closes[i] <= s:
        return False
    if p["use_momentum"] and closes[i] <= closes[i - p["momentum_days"]]:
        return False
    return True


def day_start(ts_ms):
    return ts_ms - ts_ms % DAY_MS


def to_daily(candles, min_bars=1):
    """Aggregate intraday [ts, o, h, l, c, v] candles into UTC days.

    Days with fewer than `min_bars` candles are dropped (Sunday-evening stubs
    and holiday half-days in gold data). Candles already daily pass through.
    """
    days = []
    for c in candles:
        d = day_start(c[0])
        if days and days[-1][0] == d:
            x = days[-1]
            x[2], x[3], x[4], x[5], x[6] = max(x[2], c[2]), min(x[3], c[3]), c[4], x[5] + c[5], x[6] + 1
        else:
            days.append([d, c[1], c[2], c[3], c[4], c[5], 1])
    return [d[:6] for d in days if d[6] >= min_bars]


def position_units(equity, price, p):
    """Units to hold when long: allocation_pct of equity."""
    if equity <= 0 or price <= 0:
        return 0.0
    return equity * p["allocation_pct"] / 100 / price
