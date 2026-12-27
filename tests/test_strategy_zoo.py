import importlib.util
import math
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("strategy_zoo", Path(__file__).resolve().parents[1] / "research" / "strategy_zoo.py")
zoo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zoo)

H = zoo.HOUR
DAY = zoo.DAY


def bar(ts, o, h, l, c):
    return [ts, o, h, l, c, 1.0]


def flat_day(day0, price=2000.0):
    """24 H1 bars with no movement."""
    return [bar(day0 + h * H, price, price, price, price) for h in range(24)]


class IndicatorTest(unittest.TestCase):
    def test_sma_and_rolling(self):
        self.assertEqual(zoo.sma([1, 2, 3, 4], 2)[1:], [1.5, 2.5, 3.5])
        self.assertEqual(zoo.rolling_max([1, 5, 2, 3], 2)[2:], [5, 5])
        self.assertEqual(zoo.rolling_min([1, 5, 2, 3], 2)[2:], [1, 2])

    def test_supertrend_flips_with_price(self):
        up = [bar(i * DAY, 100 + i, 101 + i, 99 + i, 100.5 + i) for i in range(40)]
        down = [bar((40 + i) * DAY, 140 - 3 * i, 141 - 3 * i, 139 - 3 * i, 139.5 - 3 * i) for i in range(20)]
        st = zoo.supertrend(up + down, 10, 3.0)
        self.assertEqual(st[39], 1)
        self.assertEqual(st[-1], -1)


class DailyRuleTest(unittest.TestCase):
    def test_donchian_enters_on_breakout_and_exits_on_pullback(self):
        days = [bar(i * DAY, 100, 101, 99, 100) for i in range(30)]
        days += [bar((30 + i) * DAY, 110 + i, 111 + i, 109 + i, 110 + i) for i in range(10)]  # breakout up
        days += [bar((40 + i) * DAY, 80, 81, 79, 80) for i in range(5)]  # collapse below 10-day low
        want = zoo.rule_donchian(days, {"shorts": True})
        states = [want(i) for i in range(len(days))]
        self.assertEqual(states[30], 1)
        self.assertEqual(states[39], 1)
        self.assertEqual(states[-1], -1)  # exits long and goes short on the collapse

    def test_run_daily_long_profit_with_fees(self):
        days = [bar(i * DAY, 100 + i, 100 + i, 100 + i, 100 + i) for i in range(5)]
        r = zoo.run_daily(days, lambda i: 1, fee_pct=1.0, start_idx=0)
        # buys at day-1 open (101) with $10,000, 1% fee each side, marked at 104 close
        units = 10_000 / 101
        expect = 10_000 - units * 101 * 0.01 + units * (104 - 101) - units * 104 * 0.01
        self.assertAlmostEqual(r["final_equity"], round(expect, 2), places=2)
        self.assertEqual(r["trades"], 1)
        self.assertTrue(r["trade_list"][0].get("open_at_end"))


class SessionBreakoutTest(unittest.TestCase):
    def make_day(self, day0):
        """Range 00:00-07:00 at 1990-2010, breakout at 08:00 to 2040, flat after."""
        bars = [bar(day0 + h * H, 2000, 2010, 1990, 2000) for h in range(7)]
        bars.append(bar(day0 + 7 * H, 2000, 2005, 1995, 2004))
        bars.append(bar(day0 + 8 * H, 2004, 2045, 2003, 2040))  # breaks 2010 and the 1.5R target (2040)
        bars += [bar(day0 + h * H, 2040, 2041, 2039, 2040) for h in range(9, 24)]
        return bars

    def test_long_breakout_hits_target(self):
        bars = self.make_day(0)
        r = zoo.session_breakout(bars, {}, fee_pct=0.0, start_idx=0)
        self.assertEqual(r["trades"], 1)
        t = r["trade_list"][0]
        self.assertEqual((t["dir"], t["entry"], t["exit"], t["reason"]), (1, 2010, 2040, "target"))
        # 1% risk on a 20-point stop asks for 5 units, but the 1x notional cap allows 10000/2010
        units = min(10_000 * 0.01 / 20, 10_000 / 2010)
        self.assertAlmostEqual(t["pnl"], units * 30, places=2)

    def test_one_trade_per_day_and_time_exit(self):
        day0 = 0
        bars = [bar(day0 + h * H, 2000, 2010, 1990, 2000) for h in range(7)]
        bars.append(bar(day0 + 7 * H, 2000, 2012, 1999, 2011))  # breaks up, no target
        bars += [bar(day0 + h * H, 2011, 2013, 2009, 2011) for h in range(8, 24)]
        r = zoo.session_breakout(bars, {}, fee_pct=0.0, start_idx=0)
        self.assertEqual(r["trades"], 1)
        self.assertEqual(r["trade_list"][0]["reason"], "time")
        self.assertEqual(r["trade_list"][0]["exit_time"], day0 + 20 * H)

    def test_range_filter_skips_narrow_day(self):
        bars = self.make_day(0)
        r = zoo.session_breakout(bars, {"range_min_pct": 5.0}, fee_pct=0.0, start_idx=0)
        self.assertEqual(r["trades"], 0)

    def test_ema_filter_blocks_long_below_ema(self):
        # 10 falling days then the breakout day: EMA100 of closes sits far above 2004
        bars = []
        for d in range(10):
            bars += flat_day(d * DAY, 5000.0)
        bars += self.make_day(10 * DAY)
        r = zoo.session_breakout(bars, {"ema": 100}, fee_pct=0.0, start_idx=0)
        self.assertEqual(r["trades"], 0)

    def test_stop_wins_when_both_sides_touch(self):
        bars = [bar(h * H, 2000, 2010, 1990, 2000) for h in range(7)]
        bars.append(bar(7 * H, 2000, 2050, 1985, 2000))  # breaks both: skipped
        bars.append(bar(8 * H, 2000, 2045, 1990, 2040))  # breaks up at 2010, touches the 1990 stop, reaches the target
        bars += [bar(h * H, 2040, 2040, 2040, 2040) for h in range(9, 24)]
        r = zoo.session_breakout(bars, {}, fee_pct=0.0, start_idx=0)
        self.assertEqual(r["trades"], 1)
        self.assertEqual(r["trade_list"][0]["reason"], "stop")
        units = min(10_000 * 0.01 / 20, 10_000 / 2010)
        self.assertAlmostEqual(r["trade_list"][0]["pnl"], -units * 20, places=2)


if __name__ == "__main__":
    unittest.main()
