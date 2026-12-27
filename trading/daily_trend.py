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

Optional volatility scaling (`vol_target_pct` > 0): when the rule is long, the
allocation is cut to target / realised volatility, where realised volatility is
the sample standard deviation of the last `vol_lookback` daily log returns,
annualised with sqrt(365). The result is floored to `vol_step_pct` steps (so the
position is not resized every day), never below `vol_floor_pct` and never above
`allocation_pct`. Scaling only ever reduces exposure. It is the rule
research/strategy_zoo.py tests as "sma200_mom_volscaled"; the 2022-2026 gold
walk-forward (research/backtests/2026-12-19) is the evidence for the 15 % default
used by the gold EA. For crypto the same study found no benefit, so
config/crypto.json leaves it off (0).
"""

DEFAULTS = {
    "type": "daily_trend",
    "sma_days": 200,
    "momentum_days": 90,
    "use_momentum": True,
    "allocation_pct": 100.0,
    "vol_target_pct": 0.0,     # 0 = off; 15 = gold EA default (annualised %)
    "vol_lookback": 20,
    "vol_step_pct": 25.0,
    "vol_floor_pct": 25.0,
}

import math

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


def realised_vol(closes, i, lookback=20, periods_per_year=365):
    """Annualised sample stdev of the last `lookback` daily log returns ending at
    closed candle i; None until lookback+1 closes exist."""
    if i < lookback or lookback < 2:
        return None
    rets = [math.log(closes[k] / closes[k - 1]) for k in range(i - lookback + 1, i + 1)]
    m = sum(rets) / lookback
    var = sum((r - m) ** 2 for r in rets) / (lookback - 1)
    return math.sqrt(var) * math.sqrt(periods_per_year)


def vol_allocation_pct(closes, i, p):
    """Allocation (% of equity) to hold when long on closed candle i.

    allocation_pct when vol scaling is off; otherwise allocation_pct scaled by
    min(1, target / realised vol), floored to vol_step_pct steps and never below
    vol_floor_pct of equity. None while the volatility window is not yet full.
    """
    base = p["allocation_pct"]
    target = p.get("vol_target_pct", 0) or 0
    if target <= 0:
        return base
    vol = realised_vol(closes, i, int(p.get("vol_lookback", 20)))
    if vol is None:
        return None
    if vol <= 0:
        return base
    frac = min(1.0, target / 100 / vol)
    step = p.get("vol_step_pct", 25.0) / 100
    if step > 0:
        frac = math.floor(frac / step + 1e-9) * step
    frac = max(frac, p.get("vol_floor_pct", 25.0) / 100)
    return min(base, frac * 100)


def position_units(equity, price, p, allocation_pct=None):
    """Units to hold when long: allocation_pct of equity (or the given allocation)."""
    if equity <= 0 or price <= 0:
        return 0.0
    alloc = p["allocation_pct"] if allocation_pct is None else allocation_pct
    return equity * alloc / 100 / price
