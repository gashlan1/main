import json
import unittest
from pathlib import Path

from trading import backtest, crypto_bot, daily_trend

ROOT = Path(__file__).resolve().parent.parent
DAY = 86_400_000
P = dict(daily_trend.DEFAULTS)


def daily_series(n=400, start=100.0, drift=0.2):
    """Daily [ts, o, h, l, c, v] candles trending at `drift` per day."""
    out, prev = [], start
    for i in range(n):
        close = start + drift * i
        out.append([i * DAY, prev, max(prev, close) + 0.5, min(prev, close) - 0.5, close, 1.0])
        prev = close
    return out


def cfg(**over):
    c = {"trading_enabled": True, "mode": "paper", "symbols": ["BTC/USD"], "timeframe": "1d",
         "strategy": {"type": "daily_trend", "allocation_pct": 25.0, "max_position_pct": 25.0},
         "risk": {"max_open_positions": 3, "max_daily_loss_pct": 3.0, "max_total_exposure_pct": 60.0}}
    c.update(over)
    return c


class FakeMarket:
    def __init__(self, candles, price=None):
        self.candles, self._price = candles, price

    def ohlcv(self, symbol, timeframe):
        return self.candles

    def price(self, symbol):
        return self._price if self._price is not None else self.candles[-2][4]


class RuleTest(unittest.TestCase):
    def test_sma(self):
        self.assertEqual(daily_trend.sma([1, 2, 3, 4], 2), [None, 1.5, 2.5, 3.5])
        self.assertEqual(daily_trend.sma([1, 2], 3), [None, None])

    def test_want_long_needs_history(self):
        closes = [c[4] for c in daily_series(150)]
        self.assertIsNone(daily_trend.want_long(closes, len(closes) - 1, P))

    def test_uptrend_long_downtrend_flat(self):
        up = [c[4] for c in daily_series()]
        down = [c[4] for c in daily_series(start=300, drift=-0.2)]
        self.assertTrue(daily_trend.want_long(up, len(up) - 1, P))
        self.assertFalse(daily_trend.want_long(down, len(down) - 1, P))

    def test_momentum_filter(self):
        # above the SMA but below the close 90 days ago: long without momentum, flat with it
        closes = [100.0] * 250 + [130.0] * 10 + [110.0] * 100
        i = len(closes) - 1
        self.assertTrue(daily_trend.want_long(closes, i, {**P, "use_momentum": False}))
        self.assertFalse(daily_trend.want_long(closes, i, P))

    def test_to_daily_aggregates_and_drops_stubs(self):
        hours = [[h * 3_600_000, 1.0, 2.0 + h, 0.5, 1.5 + h, 1.0] for h in range(30)]
        days = daily_trend.to_daily(hours, min_bars=12)
        self.assertEqual(len(days), 1)  # the 6-bar second day is dropped
        self.assertEqual(days[0][2], 2.0 + 23)  # high of the day
        self.assertEqual(days[0][4], 1.5 + 23)  # close of the day
        self.assertEqual(daily_trend.to_daily(daily_series(5)), [c[:6] for c in daily_series(5)])


class BacktestTest(unittest.TestCase):
    def test_uptrend_one_trip_positive(self):
        r = backtest.run_daily_backtest(daily_series(), fee_pct=0.1)
        self.assertGreater(r["return_pct"], 0)
        self.assertTrue(r["open_at_end"])
        self.assertEqual(r["trades"], 0)  # still long at the end
        self.assertEqual(r["daily_candles"], 400)

    def test_downtrend_stays_flat(self):
        r = backtest.run_daily_backtest(daily_series(start=300, drift=-0.2))
        self.assertEqual(r["return_pct"], 0.0)
        self.assertFalse(r["open_at_end"])

    def test_reproduces_published_study(self):
        """The backtester must give the numbers in research/backtests/2026-11-18/daily_trend.md."""
        ref_path = ROOT / "research" / "backtests" / "2026-11-18" / "daily_trend.json"
        gold = ROOT / "research" / "data" / "XAUUSD_H1.csv"
        if not ref_path.exists() or not gold.exists():
            self.skipTest("research data snapshot not present")
        ref = json.loads(ref_path.read_text())["XAUUSD"]["windows"]["full"]["sma200+mom"]
        r = backtest.run_daily_backtest(backtest.load_csv(gold), fee_pct=0.02, min_bars_per_day=12)
        self.assertEqual(r["return_pct"], ref["return_pct"])
        self.assertEqual(r["max_drawdown_pct"], ref["max_drawdown_pct"])
        self.assertEqual(r["trades"] + r["open_at_end"], ref["round_trips"])


class BotTest(unittest.TestCase):
    def setUp(self):
        crypto_bot.log = lambda e: None
        self.state = {"cash": 10_000.0, "positions": {}}
        self.broker = crypto_bot.PaperBroker(self.state, fee_pct=0.1, slippage_pct=0.0)

    def test_enters_at_cap_when_rule_says_long(self):
        m = FakeMarket(daily_series())
        crypto_bot.run(cfg(), m, self.broker, self.state)
        pos = self.state["positions"]["BTC/USD"]
        self.assertAlmostEqual(pos["units"] * pos["entry"], 2_500.0, delta=5)
        self.assertNotIn("stop", pos)
        self.assertEqual(pos["rule"], "daily_trend")

    def test_rerun_is_idempotent(self):
        m = FakeMarket(daily_series())
        crypto_bot.run(cfg(), m, self.broker, self.state)
        snapshot = json.dumps(self.state["positions"]), self.state["cash"]
        crypto_bot.run(cfg(), m, self.broker, self.state)
        self.assertEqual((json.dumps(self.state["positions"]), self.state["cash"]), snapshot)

    def test_exits_when_rule_turns_off(self):
        m = FakeMarket(daily_series())
        crypto_bot.run(cfg(), m, self.broker, self.state)
        m.candles = daily_series(start=300, drift=-0.2)
        crypto_bot.run(cfg(), m, self.broker, self.state)
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.state["closed"][0]["reason"], "trend_off")

    def test_total_exposure_cap_across_coins(self):
        c = cfg(symbols=["BTC/USD", "ETH/USD", "SOL/USD"])
        crypto_bot.run(c, FakeMarket(daily_series()), self.broker, self.state)
        held = sum(p["units"] * p["entry"] for p in self.state["positions"].values())
        self.assertEqual(len(self.state["positions"]), 3)
        self.assertLessEqual(held, 6_000.0 + 5)  # 25 + 25 + 10 under the 60 % cap

    def test_daily_loss_halts_entries_only(self):
        self.state.update({"day": crypto_bot.now().date().isoformat(), "day_start_equity": 11_000.0})
        crypto_bot.run(cfg(), FakeMarket(daily_series()), self.broker, self.state)
        self.assertEqual(self.state["positions"], {})

    def test_kill_switch_and_dry_run(self):
        m = FakeMarket(daily_series())
        crypto_bot.run(cfg(trading_enabled=False), m, self.broker, self.state)
        crypto_bot.run(cfg(), m, self.broker, self.state, dry_run=True)
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.state["cash"], 10_000.0)

    def test_not_enough_history_skips(self):
        crypto_bot.run(cfg(), FakeMarket(daily_series(100)), self.broker, self.state)
        self.assertEqual(self.state["positions"], {})

    def test_repo_config_is_daily_trend_paper(self):
        c = json.loads((ROOT / "config" / "crypto.json").read_text())
        self.assertEqual(c["mode"], "paper")
        self.assertEqual(c["strategy"]["type"], "daily_trend")
        self.assertEqual(c["timeframe"], "1d")
        self.assertLessEqual(c["strategy"]["allocation_pct"], 25.0)
        self.assertLessEqual(c["risk"]["max_total_exposure_pct"], 60.0)


if __name__ == "__main__":
    unittest.main()


def noisy_series(n=400, start=100.0, drift=0.2, wiggle=0.0):
    """Trending daily candles with an alternating-sign wiggle of `wiggle` x price."""
    out, prev = [], start
    for i in range(n):
        close = (start + drift * i) * (1 + wiggle * (1 if i % 2 else -1))
        out.append([i * DAY, prev, max(prev, close) + 0.5, min(prev, close) - 0.5, close, 1.0])
        prev = close
    return out


class VolScalingTest(unittest.TestCase):
    """vol_target_pct sizing must match research/strategy_zoo.py rule_sma200_mom_volscaled."""

    def test_off_by_default_and_full_size_when_calm(self):
        closes = [c[4] for c in daily_series()]
        self.assertEqual(daily_trend.vol_allocation_pct(closes, 399, P), 100.0)
        p = {**P, "vol_target_pct": 15.0}
        self.assertEqual(daily_trend.vol_allocation_pct(closes, 399, p), 100.0)   # calm: full size
        self.assertIsNone(daily_trend.vol_allocation_pct(closes, 10, p))           # window not full

    def test_wild_market_hits_floor_and_steps(self):
        p = {**P, "vol_target_pct": 15.0}
        wild = [c[4] for c in noisy_series(wiggle=0.03)]
        self.assertEqual(daily_trend.vol_allocation_pct(wild, 399, p), 25.0)
        mid = [c[4] for c in noisy_series(wiggle=0.004)]
        a = daily_trend.vol_allocation_pct(mid, 399, p)
        self.assertIn(a, (25.0, 50.0, 75.0))
        self.assertLessEqual(a, P["allocation_pct"])
        # scaling never raises the allocation above allocation_pct
        self.assertEqual(daily_trend.vol_allocation_pct(mid, 399, {**p, "allocation_pct": 20.0}), 20.0)

    def test_matches_strategy_zoo_arithmetic(self):
        try:
            import sys
            sys.path.insert(0, str(ROOT / "research"))
            import strategy_zoo as zoo
        except ImportError:
            self.skipTest("research package not importable")
        candles = noisy_series(wiggle=0.006)
        closes = [c[4] for c in candles]
        want = zoo.rule_sma200_mom_volscaled(candles, {"target_vol": 0.15})
        p = {**P, "vol_target_pct": 15.0}
        for i in range(260, 400):
            w = want(i)
            if w:
                self.assertAlmostEqual(w * 100, daily_trend.vol_allocation_pct(closes, i, p))

    def test_backtest_resizes_and_never_exceeds_fixed_size(self):
        # calm first, then a wild patch, then calm: the allocation must step down and back up
        candles = noisy_series(wiggle=0.0)[:300] + noisy_series(wiggle=0.03)[300:350] + noisy_series(wiggle=0.0)[350:]
        fixed = backtest.run_daily_backtest(candles, fee_pct=0.0)
        scaled = backtest.run_daily_backtest(candles, {"vol_target_pct": 15.0}, fee_pct=0.0)
        self.assertEqual(fixed["resizes"], 0)
        self.assertGreater(scaled["resizes"], 0)
        self.assertLess(scaled["max_drawdown_pct"], fixed["max_drawdown_pct"] + 1e-9)
        self.assertLessEqual(scaled["return_pct"], fixed["return_pct"])

    def test_published_vol_scaled_gold_numbers(self):
        """Gold 2022-2026, vol target 15 %: the numbers quoted in IMPROVEMENT_PLAN.md decision 8."""
        gold = ROOT / "research" / "data" / "XAUUSD_H1.csv"
        if not gold.exists():
            self.skipTest("research data snapshot not present")
        r = backtest.run_daily_backtest(backtest.load_csv(gold), {"vol_target_pct": 15.0},
                                        fee_pct=0.02, min_bars_per_day=12)
        self.assertEqual((r["return_pct"], r["max_drawdown_pct"], r["trades"]), (108.59, 6.55, 8))

    def test_bot_entry_uses_vol_allocation(self):
        crypto_bot.log = lambda e: None
        state = {"cash": 10_000.0, "positions": {}}
        broker = crypto_bot.PaperBroker(state, fee_pct=0.1, slippage_pct=0.0)
        c = cfg(strategy={"type": "daily_trend", "allocation_pct": 100.0, "max_position_pct": 100.0,
                          "vol_target_pct": 15.0})
        c["risk"]["max_total_exposure_pct"] = 100.0
        crypto_bot.run(c, FakeMarket(noisy_series(wiggle=0.03)), broker, state)
        pos = state["positions"]["BTC/USD"]
        self.assertAlmostEqual(pos["units"] * pos["entry"], 2_500.0, delta=5)   # floor 25 %
