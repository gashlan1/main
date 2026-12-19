import importlib.util
import json
import lzma
import struct
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "research" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


runner = load("backtest_runner")


def info_checks_keys(info):
    """parse_gold returns the summary without 'checks'; read the merged checks from the saved json."""
    return json.loads((runner.BASE / "results" / "fetch_gold.json").read_text())["checks"].keys()
zoo = load("strategy_zoo")
wf = load("walk_forward")
DAY = 86_400_000


class DataRefreshTest(unittest.TestCase):
    def test_last_complete_month_and_months_after(self):
        self.assertEqual(runner.last_complete_month(date(2026, 12, 19)), (2026, 11))
        self.assertEqual(runner.last_complete_month(date(2026, 1, 1)), (2025, 12))
        ts = int(datetime(2026, 10, 30, 21, tzinfo=timezone.utc).timestamp() * 1000)
        self.assertEqual(runner.months_after(ts, (2026, 11)), [(2026, 10), (2026, 11)])
        self.assertEqual(runner.months_after(ts, (2026, 9)), [])  # nothing to do

    def test_parse_gold_incremental_replaces_partial_month(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_base, runner.BASE = runner.BASE, Path(tmp)
            try:
                (runner.BASE / "data").mkdir()
                (runner.BASE / "results").mkdir()
                raw = runner.gold_raw_path(2026, 11)
                raw.parent.mkdir(parents=True)
                # three hourly records on 2026-11-02 00:00, 01:00, 02:00 in Dukascopy units (price * 1000)
                base_s = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp())
                day_off = 24 * 3600
                # record layout: seconds, open, close, low, high, volume
                recs = b"".join(struct.pack(">5if", day_off + h * 3600, 4000_000 + h, 4000_100 + h, 3999_500 + h, 4000_500 + h, 1.5)
                                for h in range(3))
                raw.write_bytes(lzma.compress(recs))
                oct_ts = int(datetime(2026, 10, 30, 20, tzinfo=timezone.utc).timestamp() * 1000)
                stale_nov = int(datetime(2026, 11, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
                have = [[oct_ts, 3900.0, 3901.0, 3899.0, 3900.5, 1.0], [stale_nov, 1.0, 1.0, 1.0, 1.0, 1.0]]
                runner.save_json("fetch_gold.json", {"checks": {"2026-10": {"records": 1}}})
                info = runner.parse_gold(mlist=[(2026, 11)], have=have)
                rows = runner.load_candles(runner.BASE / "data" / "XAUUSD_H1.csv")
                checks = info_checks_keys(info)
            finally:
                runner.BASE = old_base
        self.assertEqual(len(rows), 4)  # October bar kept, stale November bar replaced by 3 real ones
        self.assertEqual(rows[0][0], oct_ts)
        self.assertEqual(rows[1][0], (base_s + day_off) * 1000)
        self.assertAlmostEqual(rows[1][4], 4000.1, places=3)
        self.assertEqual(info["price_scale"], 1000)
        self.assertIn("2026-10", checks)
        self.assertIn("2026-11", checks)
        self.assertEqual(info["incremental"], {"from": "2026-11", "rows_before": 2})


class WalkForwardTest(unittest.TestCase):
    def test_period_returns_by_half_year(self):
        jan = int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
        jul = int(datetime(2025, 7, 1, tzinfo=timezone.utc).timestamp() * 1000)
        ts = [jan, jan + DAY, jul, jul + DAY]
        curve = [100.0, 110.0, 121.0, 108.9]
        rets = wf.period_returns(curve, ts, "H")
        self.assertEqual(rets, [("2025-H1", 10.0), ("2025-H2", -1.0)])
        s = wf.stability(rets)
        self.assertEqual((s["periods"], s["positive"], s["worst_pct"]), (2, 1, -1.0))


class VolScaledRuleTest(unittest.TestCase):
    def make(self, step):
        days, price = [], 1000.0
        for i in range(260):
            price *= 1 + step * (1 if i % 2 else -0.2)  # upward drift, alternating sign for volatility
            days.append([i * DAY, price, price, price, price, 1.0, 24])
        return days

    def test_allocation_shrinks_with_volatility(self):
        calm = zoo.rule_sma200_mom_volscaled(self.make(0.001), {"target_vol": 0.15})
        wild = zoo.rule_sma200_mom_volscaled(self.make(0.03), {"target_vol": 0.15})
        self.assertEqual(calm(259), 1)        # low realised vol: full size
        self.assertEqual(wild(259), 0.25)     # high realised vol: floor of 25 %
        self.assertIsNone(calm(100))          # not enough history

    def test_run_daily_fractional_allocation_sizes_half(self):
        days = [[i * DAY, 100 + i, 100 + i, 100 + i, 100 + i, 1.0, 24] for i in range(4)]
        r = zoo.run_daily(days, lambda i: 0.5, fee_pct=0.0, start_idx=0)
        # half of 10,000 bought at 101, marked at 103
        self.assertAlmostEqual(r["final_equity"], 10_000 + 5_000 / 101 * 2, places=2)


if __name__ == "__main__":
    unittest.main()
