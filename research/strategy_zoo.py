"""Strategy zoo: fixed-rule backtests of the strategy families seen in MQL5 Market
gold EAs and copy-trade signals (see research/STRATEGY_SURVEY.md), run on the
repo's own data snapshot with the pre-registered protocol of the main study.

  python research/strategy_zoo.py                      # writes research/backtests/<today>/strategy_zoo.{json,md}
  python research/strategy_zoo.py --out-dir /tmp/zoo   # elsewhere

Rules were fixed before running (parameters below are the ones named in the
sources; nothing is optimised). Each market is reported on the full window,
the in-sample window and the out-of-sample window of the main study (crypto
split 2025-01-31, gold split 2025-05-21). Indicators are warmed on history
before the split so the out-of-sample run starts "hot".

Sizing is deliberately simple and the same inside each family:
  * daily rules: 100% of equity long (or short) when in the market, else cash,
    filled at the next day's open (same as research/daily_trend_study.py);
  * intraday session rules (gold H1 only): 1% of equity risked per trade on the
    stop distance, notional capped at 100% of equity (no leverage), filled at
    the breakout level; if stop and target are both inside one bar the stop
    wins.
One fee per side (gold 0.02%, crypto 0.26%), no other slippage. These are
descriptions of the past, not forecasts.
"""

import argparse
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from trading.backtest import summarize  # noqa: E402

DATA = ROOT / "research" / "data"
MARKETS = [
    ("BTC", "BTCUSDT_4h.csv", 0.26, "2025-01-31", 1),
    ("ETH", "ETHUSDT_4h.csv", 0.26, "2025-01-31", 1),
    ("SOL", "SOLUSDT_4h.csv", 0.26, "2025-01-31", 1),
    ("XAUUSD", "XAUUSD_H1.csv", 0.02, "2025-05-21", 12),
]
START_EQUITY = 10_000.0
DAY = 86_400_000
HOUR = 3_600_000
WARM_DAYS = 220           # enough for SMA200 / Donchian 20 / ATR 10 / Bollinger 20
WARM_BARS = 24 * 10       # intraday: EMA100 + ATR14 on H1


# ----------------------------------------------------------------------------- data

def load_candles(path):
    rows = []
    with open(path) as f:
        next(f)
        for line in f:
            t, o, h, l, c, v = line.split(",")
            rows.append([int(t), float(o), float(h), float(l), float(c), float(v)])
    return rows


def day_start(ts):
    return ts - ts % DAY


def to_daily(candles, min_bars=1):
    days = []
    for c in candles:
        d = day_start(c[0])
        if days and days[-1][0] == d:
            x = days[-1]
            x[2], x[3], x[4], x[5], x[6] = max(x[2], c[2]), min(x[3], c[3]), c[4], x[5] + c[5], x[6] + 1
        else:
            days.append([d, c[1], c[2], c[3], c[4], c[5], 1])
    return [d for d in days if d[6] >= min_bars]


def split_ts(text):
    return int(datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def fmt(ts):
    return datetime.fromtimestamp(ts / 1000, timezone.utc).strftime("%Y-%m-%d")


# ----------------------------------------------------------------------- indicators

def sma(values, n):
    out, s = [None] * len(values), 0.0
    for i, v in enumerate(values):
        s += v
        if i >= n:
            s -= values[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(values, n):
    out, k, prev = [None] * len(values), 2 / (n + 1), None
    for i, v in enumerate(values):
        prev = v if prev is None else v * k + prev * (1 - k)
        if i >= n - 1:
            out[i] = prev
    return out


def true_range(c, prev_close):
    return max(c[2] - c[3], abs(c[2] - prev_close), abs(c[3] - prev_close))


def atr(candles, n):
    out, trs = [None] * len(candles), []
    for i, c in enumerate(candles):
        trs.append(true_range(c, candles[i - 1][4] if i else c[4]))
        if i >= n - 1:
            out[i] = sum(trs[-n:]) / n
    return out


def stdev(values, n):
    out = [None] * len(values)
    for i in range(n - 1, len(values)):
        w = values[i - n + 1:i + 1]
        m = sum(w) / n
        out[i] = math.sqrt(sum((x - m) ** 2 for x in w) / n)
    return out


def rolling_max(values, n):
    """Highest of the PREVIOUS n values (excludes the current one)."""
    out = [None] * len(values)
    for i in range(n, len(values)):
        out[i] = max(values[i - n:i])
    return out


def rolling_min(values, n):
    out = [None] * len(values)
    for i in range(n, len(values)):
        out[i] = min(values[i - n:i])
    return out


def supertrend(candles, n=10, mult=3.0):
    """Returns a list of +1 (price above the line, bullish) / -1 / None per bar."""
    a = atr(candles, n)
    out, upper, lower, trend = [None] * len(candles), None, None, None
    for i, c in enumerate(candles):
        if a[i] is None:
            continue
        mid = (c[2] + c[3]) / 2
        bu, bl = mid + mult * a[i], mid - mult * a[i]
        prev_close = candles[i - 1][4]
        upper = bu if upper is None or bu < upper or prev_close > upper else upper
        lower = bl if lower is None or bl > lower or prev_close < lower else lower
        if trend is None:
            trend = 1 if c[4] > upper else -1
        elif trend == 1 and c[4] < lower:
            trend = -1
        elif trend == -1 and c[4] > upper:
            trend = 1
        out[i] = trend
    return out


# ------------------------------------------------------------------ daily rules
# Each rule maps (daily candles, index) -> desired position for the NEXT day:
# +1 long, -1 short, 0 flat, None = not enough history.

def rule_sma200_mom(daily, p):
    closes = [d[4] for d in daily]
    s = sma(closes, 200)

    def want(i):
        if s[i] is None or i < 90:
            return None
        return 1 if closes[i] > s[i] and closes[i] > closes[i - 90] else 0
    return want


def rule_ma_cross(daily, p):
    closes = [d[4] for d in daily]
    fast, slow = sma(closes, p.get("fast", 50)), sma(closes, p.get("slow", 200))

    def want(i):
        if slow[i] is None:
            return None
        return 1 if fast[i] > slow[i] else 0
    return want


def rule_donchian(daily, p):
    """Turtle-style: enter on a close beyond the prior N-day extreme, exit on a
    close beyond the prior M-day opposite extreme. Long/short or long-only."""
    n, m, shorts = p.get("entry", 20), p.get("exit", 10), p.get("shorts", True)
    highs, lows, closes = [d[2] for d in daily], [d[3] for d in daily], [d[4] for d in daily]
    hi_n, lo_n = rolling_max(highs, n), rolling_min(lows, n)
    hi_m, lo_m = rolling_max(highs, m), rolling_min(lows, m)
    state = {"pos": 0}

    def want(i):
        if hi_n[i] is None:
            return None
        pos = state["pos"]
        if pos == 1 and closes[i] < lo_m[i]:
            pos = 0
        elif pos == -1 and closes[i] > hi_m[i]:
            pos = 0
        if pos == 0:
            if closes[i] > hi_n[i]:
                pos = 1
            elif shorts and closes[i] < lo_n[i]:
                pos = -1
        state["pos"] = pos
        return pos
    return want


def rule_bollinger_mr(daily, p):
    """Buy a close below the lower Bollinger band (20, 2 sd) while above SMA200;
    exit on a close back at or above the 20-day mean or below SMA200. Long only."""
    closes = [d[4] for d in daily]
    mid, sd, trend = sma(closes, 20), stdev(closes, 20), sma(closes, 200)
    state = {"pos": 0}

    def want(i):
        if trend[i] is None:
            return None
        lower = mid[i] - 2 * sd[i]
        pos = state["pos"]
        if pos == 1 and (closes[i] >= mid[i] or closes[i] < trend[i]):
            pos = 0
        elif pos == 0 and closes[i] < lower and closes[i] > trend[i]:
            pos = 1
        state["pos"] = pos
        return pos
    return want


def rule_supertrend(daily, p):
    st = supertrend(daily, p.get("atr", 10), p.get("mult", 3.0))
    shorts = p.get("shorts", False)

    def want(i):
        if st[i] is None:
            return None
        return 1 if st[i] == 1 else (-1 if shorts else 0)
    return want


def rule_ensemble(daily, p):
    """Equal-weight vote of three slow rules (SMA200+momentum, Donchian 20/10 long-only,
    SuperTrend 10/3 long/flat): allocation = share of rules that are long (0, 1/3, 2/3, 1).
    The members enter and exit at different times, so the blend holds smaller positions
    around turning points instead of flipping 100% at once."""
    members = [rule_sma200_mom(daily, {}), rule_donchian(daily, {"shorts": False}), rule_supertrend(daily, {})]

    def want(i):
        votes = [m(i) for m in members]
        if any(v is None for v in votes):
            return None
        return round(sum(1 for v in votes if v == 1) / len(votes), 4)
    return want


def rule_sma200_mom_volscaled(daily, p):
    """SMA200+momentum with volatility-scaled size: when the rule is long, allocate
    target_vol / realised 20-day volatility (annualised), capped at 100%, in steps of 25%
    so the position is not resized every day. target_vol is a fixed input (gold 15%,
    crypto 50%), not fitted."""
    base = rule_sma200_mom(daily, {})
    closes = [d[4] for d in daily]
    target = p.get("target_vol", 0.15)
    rets = [0.0] + [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]

    def want(i):
        w = base(i)
        if not w:
            return w
        window = rets[i - 19:i + 1]
        m = sum(window) / 20
        vol = math.sqrt(sum((r - m) ** 2 for r in window) / 19) * math.sqrt(365)
        if vol <= 0:
            return 1
        alloc = min(1.0, target / vol)
        return max(0.25, math.floor(alloc * 4) / 4)
    return want


DAILY_RULES = {
    "sma200_mom (current bot)": (rule_sma200_mom, {}),
    "sma200_mom_volscaled": (rule_sma200_mom_volscaled, {"target_vol": "per-market"}),
    "ensemble_3_slow_rules": (rule_ensemble, {}),
    "ma_cross_50_200": (rule_ma_cross, {}),
    "donchian_20_10_long_short": (rule_donchian, {"shorts": True}),
    "donchian_20_10_long_only": (rule_donchian, {"shorts": False}),
    "donchian_55_20_long_short": (rule_donchian, {"entry": 55, "exit": 20, "shorts": True}),
    "bollinger_mr_trend_filter": (rule_bollinger_mr, {}),
    "supertrend_10_3_long_flat": (rule_supertrend, {}),
    "supertrend_10_3_long_short": (rule_supertrend, {"shorts": True}),
}


def run_daily(daily, want, fee_pct, start_idx):
    """Decision at day i close -> position held from day i+1 open. Equity marked on
    daily closes from start_idx. Returns summarize() + exposure.

    want(i) returns the target allocation for the next day: +1 (100% long), -1 (100%
    short), 0 (cash), a fraction such as 0.5 (50% long), or None (not enough history).
    A change of allocation closes the position and reopens it at the new size (one
    round trip in the trade list), so fractional rules pay fees on every resize."""
    fee = fee_pct / 100
    equity, pos, trades, curve, in_market = START_EQUITY, None, [], [], 0
    pending = None
    for i in range(start_idx, len(daily)):
        d = daily[i]
        price = d[1]
        if pending is not None and (pos is None or pos["alloc"] != pending):
            if pos is not None:
                pnl = pos["dir"] * pos["units"] * (price - pos["entry"]) - pos["units"] * price * fee
                equity += pnl
                trades.append({"entry_time": pos["time"], "exit_time": d[0], "dir": pos["dir"],
                               "entry": pos["entry"], "exit": price, "pnl": round(pnl, 2)})
                pos = None
            if pending != 0 and equity > 0:
                units = equity * abs(pending) / price
                equity -= units * price * fee
                pos = {"dir": 1 if pending > 0 else -1, "alloc": pending, "units": units,
                       "entry": price, "time": d[0]}
        pending = None
        w = want(i)
        if w is not None:
            pending = w
        mark = equity + (pos["dir"] * pos["units"] * (d[4] - pos["entry"]) if pos else 0)
        curve.append(mark)
        in_market += 1 if pos else 0
    if pos is not None:  # mark the open position closed at the last close for the summary
        last = daily[-1][4]
        pnl = pos["dir"] * pos["units"] * (last - pos["entry"]) - pos["units"] * last * fee
        trades.append({"entry_time": pos["time"], "exit_time": daily[-1][0], "dir": pos["dir"],
                       "entry": pos["entry"], "exit": last, "pnl": round(pnl, 2), "open_at_end": True})
        curve[-1] = equity + pnl
    r = summarize(trades, curve, START_EQUITY)
    r["exposure_pct"] = round(in_market / max(1, len(curve)) * 100, 1)
    r["days"] = len(curve)
    r["curve"] = curve
    r["curve_ts"] = [d[0] for d in daily[start_idx:]]
    return r


def warm_daily_windows(daily, split):
    k = next((i for i, d in enumerate(daily) if d[0] >= day_start(split)), None)
    out = [("full", daily, 0)]
    if k is not None and k > WARM_DAYS:
        out.append(("in-sample", daily[:k], 0))
        out.append(("out-of-sample", daily[k - WARM_DAYS:], WARM_DAYS))
    return out


TARGET_VOL = {"XAUUSD": 0.15}  # annualised; crypto markets use 0.50


def run_daily_family(daily, fee_pct, split, market=None):
    results = {}
    for name, (factory, p) in DAILY_RULES.items():
        if p.get("target_vol") == "per-market":
            p = {**p, "target_vol": TARGET_VOL.get(market, 0.50)}
        results[name] = {}
        for wname, window, start in warm_daily_windows(daily, split):
            want = factory(window, p)
            r = run_daily(window, want, fee_pct, start)
            r["dates"] = f"{fmt(window[start][0])} to {fmt(window[-1][0])}"
            results[name][wname] = r
    # buy and hold reference
    results["buy_and_hold"] = {}
    for wname, window, start in warm_daily_windows(daily, split):
        want = lambda i: 1  # noqa: E731
        r = run_daily(window, want, fee_pct, start)
        r["dates"] = f"{fmt(window[start][0])} to {fmt(window[-1][0])}"
        results["buy_and_hold"][wname] = r
    return results


# ------------------------------------------------------- intraday session rules (gold H1)

def session_breakout(bars, p, fee_pct, start_idx):
    """Asian-range breakout, the most common disclosed gold-EA family.

    Range = high/low of the H1 bars opening in [range_start, range_end) UTC.
    Entry window = bars opening in [range_end, entry_end): first bar whose high
    exceeds the range high (long at the range high) or whose low breaks the range
    low (short at the range low); one trade per day; a bar that breaks both sides
    is skipped. Stop = other side of the range; target = target_r * range; flat at
    the open of the first bar at/after flat_hour UTC. Optional H1 EMA filter: long
    only above the EMA at the entry bar, short only below.

    Extras used by the published-rule replications (all off by default):
      range_min_pct / range_max_pct  skip the day unless min <= range/price*100 <= max
      sl_cap_pct                     stop distance capped at this % of the entry price
      be_r                           move the stop to the entry once the bar high/low
                                     has reached be_r * stop distance in profit
      atr_stop / atr_target          stop and target as multiples of H1 ATR(14)
                                     instead of the range (box used only for the trigger)
      atr_box_min / atr_box_max      skip the day unless the box is within these ATR multiples
      trail_start / trail_dist       (ATR multiples) once trail_start in profit, trail the
                                     stop trail_dist behind the bar close
      enter_on_close                 trigger on a bar CLOSE beyond the box (+0.05 ATR), fill at
                                     the next bar's open, instead of a stop order at the level
    """
    rs, re_, ee = p.get("range_start", 0), p.get("range_end", 7), p.get("entry_end", 12)
    flat_h, tr = p.get("flat_hour", 20), p.get("target_r", 1.5)
    ema_n, shorts, longs = p.get("ema", 0), p.get("shorts", True), p.get("longs", True)
    risk, fee = p.get("risk_pct", 1.0) / 100, fee_pct / 100
    rmin, rmax = p.get("range_min_pct", 0.0), p.get("range_max_pct", 1e9)
    sl_cap, be_r = p.get("sl_cap_pct", 0.0), p.get("be_r", 0.0)
    atr_stop, atr_target = p.get("atr_stop", 0.0), p.get("atr_target", 0.0)
    box_min, box_max = p.get("atr_box_min", 0.0), p.get("atr_box_max", 1e9)
    trail_start, trail_dist = p.get("trail_start", 0.0), p.get("trail_dist", 0.0)
    on_close = p.get("enter_on_close", False)
    closes = [b[4] for b in bars]
    e = ema(closes, ema_n) if ema_n else None
    a14 = atr(bars, 14)
    armed = None  # pending market entry for enter_on_close: (direction, day)
    equity, pos, trades, curve = START_EQUITY, None, [], []
    by_day, day_of = {}, []
    for b in bars:
        d = day_start(b[0])
        by_day.setdefault(d, []).append(b)
        day_of.append(d)
    rng_cache, traded_day = {}, None
    in_market = 0

    for i in range(start_idx, len(bars)):
        b = bars[i]
        d = day_of[i]
        hour = (b[0] % DAY) // HOUR
        # fill a market entry armed on the previous bar's close (enter_on_close mode)
        if armed is not None and pos is None:
            direction, aday, stop_d, tgt_d = armed
            armed = None
            if aday == d and hour < flat_h:
                entry = b[1]
                units = min(equity * risk / stop_d, equity / entry) if stop_d > 0 else 0
                if units > 0:
                    equity -= units * entry * fee
                    pos = {"dir": direction, "units": units, "entry": entry,
                           "stop": entry - direction * stop_d, "target": entry + direction * tgt_d,
                           "time": b[0], "day": d, "risk": stop_d}
                    traded_day = d
        # manage open position first
        if pos is not None:
            exit_px, reason = None, None
            if hour >= flat_h or d != pos["day"]:
                exit_px, reason = b[1], "time"
            elif pos["dir"] == 1:
                if b[3] <= pos["stop"]:
                    exit_px, reason = pos["stop"], "stop"
                elif b[2] >= pos["target"]:
                    exit_px, reason = pos["target"], "target"
            else:
                if b[2] >= pos["stop"]:
                    exit_px, reason = pos["stop"], "stop"
                elif b[3] <= pos["target"]:
                    exit_px, reason = pos["target"], "target"
            if exit_px is not None:
                pnl = pos["dir"] * pos["units"] * (exit_px - pos["entry"]) - pos["units"] * exit_px * fee
                equity += pnl
                trades.append({"entry_time": pos["time"], "exit_time": b[0], "dir": pos["dir"],
                               "entry": pos["entry"], "exit": exit_px, "pnl": round(pnl, 2), "reason": reason})
                pos = None
            else:
                # break-even and trailing stops take effect from the next bar
                fav = pos["dir"] * ((b[2] if pos["dir"] == 1 else b[3]) - pos["entry"])
                if be_r and fav >= be_r * pos["risk"] and pos["dir"] * (pos["stop"] - pos["entry"]) < 0:
                    pos["stop"] = pos["entry"]
                if trail_start and a14[i] and fav >= trail_start * a14[i]:
                    new_stop = b[4] - pos["dir"] * trail_dist * a14[i]
                    if pos["dir"] * (new_stop - pos["stop"]) > 0:
                        pos["stop"] = new_stop
        # look for an entry
        if pos is None and traded_day != d and re_ <= hour < ee:
            if d not in rng_cache:
                rb = [x for x in by_day[d] if rs <= (x[0] % DAY) // HOUR < re_]
                rng_cache[d] = (max(x[2] for x in rb), min(x[3] for x in rb)) if len(rb) >= (re_ - rs) - 1 else None
            rng = rng_cache[d]
            if rng is not None:
                hi, lo = rng
                width = hi - lo
                ref = a14[i] if a14[i] else None
                day_ok = width > 0 and rmin <= width / b[1] * 100 <= rmax
                if day_ok and (box_min or box_max < 1e9):
                    day_ok = ref is not None and box_min * ref <= width <= box_max * ref
                if on_close:
                    buf = 0.05 * ref if ref else 0.0
                    brk_up, brk_dn = b[4] > hi + buf, b[4] < lo - buf
                else:
                    brk_up, brk_dn = b[2] > hi, b[3] < lo
                if day_ok and brk_up != brk_dn:
                    direction = 1 if brk_up else -1
                    ok = (longs if direction == 1 else shorts)
                    if ok and e is not None:
                        px = b[4] if on_close else b[1]
                        ok = e[i] is not None and ((direction == 1 and px > e[i]) or (direction == -1 and px < e[i]))
                    if ok and (atr_stop or atr_target) and ref is None:
                        ok = False
                    if ok and on_close:
                        stop_d = atr_stop * ref if atr_stop else width
                        tgt_d = atr_target * ref if atr_target else tr * width
                        if sl_cap:
                            stop_d = min(stop_d, b[4] * sl_cap / 100)
                        armed = (direction, d, stop_d, tgt_d)
                        traded_day = d
                        ok = False
                    if ok:
                        level = hi if direction == 1 else lo
                        entry = max(level, b[1]) if direction == 1 else min(level, b[1])  # gap through the level fills at the open
                        stop_d = atr_stop * ref if atr_stop else abs(entry - (lo if direction == 1 else hi))
                        if sl_cap:
                            stop_d = min(stop_d, entry * sl_cap / 100)
                        stop = entry - direction * stop_d
                        target = entry + direction * (atr_target * ref if atr_target else tr * width)
                        dist = stop_d
                        units = min(equity * risk / dist, equity / entry) if dist > 0 else 0
                        if units > 0:
                            equity -= units * entry * fee
                            pos = {"dir": direction, "units": units, "entry": entry, "stop": stop,
                                   "target": target, "time": b[0], "day": d, "risk": dist}
                            traded_day = d
                            # same-bar adverse move: stop wins if both sides are reachable
                            if (direction == 1 and b[3] <= stop) or (direction == -1 and b[2] >= stop):
                                exit_px, reason = stop, "stop"
                            elif (direction == 1 and b[2] >= target) or (direction == -1 and b[3] <= target):
                                exit_px, reason = target, "target"
                            else:
                                exit_px = None
                            if exit_px is not None:
                                pnl = direction * units * (exit_px - entry) - units * exit_px * fee
                                equity += pnl
                                trades.append({"entry_time": b[0], "exit_time": b[0], "dir": direction,
                                               "entry": entry, "exit": exit_px, "pnl": round(pnl, 2), "reason": reason})
                                pos = None
        mark = equity + (pos["dir"] * pos["units"] * (b[4] - pos["entry"]) if pos else 0)
        curve.append(mark)
        in_market += 1 if pos else 0
    r = summarize(trades, curve, START_EQUITY)
    r["exposure_pct"] = round(in_market / max(1, len(curve)) * 100, 1)
    r["bars"] = len(curve)
    reasons = {}
    for t in trades:
        reasons[t["reason"]] = reasons.get(t["reason"], 0) + 1
    r["exit_reasons"] = reasons
    return r


SESSION_RULES = {
    # pre-registered generic family (range 00:00-07:00 UTC, break 07:00-12:00, flat 20:00)
    "asian_range_breakout_1.5R": {},
    "asian_range_breakout_1.5R_ema100": {"ema": 100},
    "asian_range_breakout_1.0R": {"target_r": 1.0},
    "asian_range_breakout_2.0R": {"target_r": 2.0},
    "asian_range_breakout_long_only": {"shorts": False},
    "london_range_07_10_break_to_16": {"range_start": 7, "range_end": 10, "entry_end": 16, "flat_hour": 21},
    # replication of mql5.com/en/blogs/post/777540 ("London Breakout on Gold"): range 03:00-08:00
    # server time (EET, taken as 01:00-06:00 UTC), stop orders live until the 21:00 server close
    # (19:00 UTC), stop = other side capped at 0.6% of price, target 2.5R, break-even at 1.5R,
    # skip days whose range is < 0.30% or > 1.60% of price, 1% risk. Author: PF 1.38, DD 17.3%,
    # 715 trades, Jan 2023-Sep 2026 on MT5 real ticks (backtest).
    "pub_london_breakout_777540": {"range_start": 1, "range_end": 6, "entry_end": 19, "flat_hour": 19,
                                   "target_r": 2.5, "be_r": 1.5, "sl_cap_pct": 0.6,
                                   "range_min_pct": 0.30, "range_max_pct": 1.60},
    # replication of mql5.com/en/blogs/post/784155 ("Asian Range Breakout ... H1 EMA100 filter & ATR
    # box sizing"), adapted from M30 to our H1 bars: box 00:00-07:00 UTC must be 0.6-3.0 x H1 ATR(14),
    # enter at the next open after a bar CLOSES 0.05 ATR beyond the box before midday, EMA100 filter,
    # stop 2 ATR, target 3 ATR, break-even at 1 ATR, trail 1 ATR behind from 1.5 ATR, flat 21:00 UTC.
    # Author: 277 trades, 71% wins, PF 1.47 over 2 years (backtest, fixed 0.01 lot).
    "pub_asian_box_ema100_atr_784155": {"ema": 100, "enter_on_close": True, "atr_box_min": 0.6, "atr_box_max": 3.0,
                                        "atr_stop": 2.0, "atr_target": 3.0, "be_r": 0.5, "trail_start": 1.5,
                                        "trail_dist": 1.0, "flat_hour": 21},
}


def warm_bar_windows(bars, split):
    k = next((i for i, b in enumerate(bars) if b[0] >= split), None)
    out = [("full", bars, 0)]
    if k is not None and k > WARM_BARS:
        out.append(("in-sample", bars[:k], 0))
        out.append(("out-of-sample", bars[k - WARM_BARS:], WARM_BARS))
    return out


def run_session_family(bars, fee_pct, split):
    results = {}
    for name, p in SESSION_RULES.items():
        results[name] = {}
        for wname, window, start in warm_bar_windows(bars, split):
            r = session_breakout(window, p, fee_pct, start)
            r["dates"] = f"{fmt(window[start][0])} to {fmt(window[-1][0])}"
            results[name][wname] = r
    return results


# ------------------------------------------------------------------------ report

def strip(res):
    return {k: v for k, v in res.items() if k not in ("trade_list", "curve", "curve_ts")}


def cell(r):
    pf = r["profit_factor"]
    pf = "inf" if pf == math.inf else f"{pf:.2f}"
    return f"{r['return_pct']:.2f} / {r['max_drawdown_pct']:.2f} / {r['trades']} / {r['win_rate_pct']:.0f}% / {pf} / {r['exposure_pct']:.0f}%"


def md_report(all_results, today):
    lines = [f"# Strategy zoo ({today})", "",
             "Fixed-rule backtests of the strategy families found in the MQL5 gold-EA / copy-trade survey "
             "(`research/STRATEGY_SURVEY.md`), run on the repo data snapshot (`research/data/`) with the main "
             "study's protocol: rules fixed before running, in-sample / out-of-sample split at the same dates as "
             f"`research/backtests/2026-11-18`, ${START_EQUITY:,.0f} start equity, one fee per side (crypto 0.26%, gold 0.02%).",
             "", "Cell format: **return % / max drawdown % / trades / win rate / profit factor / time in market**. "
             "Fewer than 30 trades in a window is marked (!) and should not be read as evidence either way. "
             "These describe the past; they are not forecasts.", ""]
    for market, data in all_results.items():
        lines += [f"## {market}", ""]
        for family, rules in data.items():
            windows = list(next(iter(rules.values())).keys())
            lines += [f"### {family}", "",
                      "| Rule | " + " | ".join(f"{w} ({rules[next(iter(rules))][w]['dates']})" for w in windows) + " |",
                      "|---|" + "---|" * len(windows)]
            for rule, by_w in rules.items():
                cells = []
                for w in windows:
                    r = by_w[w]
                    flag = " (!)" if r["trades"] < 30 else ""
                    cells.append(cell(r) + flag)
                lines.append(f"| {rule} | " + " | ".join(cells) + " |")
            lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir")
    ap.add_argument("--markets", nargs="*")
    args = ap.parse_args()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "research" / "backtests" / today
    out_dir.mkdir(parents=True, exist_ok=True)

    all_results = {}
    for name, fname, fee, split, min_bars in MARKETS:
        if args.markets and name not in args.markets:
            continue
        bars = load_candles(DATA / fname)
        sp = split_ts(split)
        daily = to_daily(bars, min_bars)
        res = {"daily rules": run_daily_family(daily, fee, sp, market=name)}
        if name == "XAUUSD":
            res["session rules (H1)"] = run_session_family(bars, fee, sp)
        all_results[name] = res
        print(f"{name}: {len(bars)} bars, {len(daily)} days, split {split}", flush=True)

    slim = {m: {f: {r: {w: strip(x) for w, x in bw.items()} for r, bw in rules.items()}
                for f, rules in fam.items()} for m, fam in all_results.items()}
    (out_dir / "strategy_zoo.json").write_text(json.dumps(
        {"generated": today, "start_equity": START_EQUITY, "markets": [m[0] for m in MARKETS],
         "results": slim}, indent=1, default=str))
    (out_dir / "strategy_zoo.md").write_text(md_report(all_results, today))
    print(md_report(all_results, today))


if __name__ == "__main__":
    main()
