import datetime as dt
import json
import unittest
from pathlib import Path

from trading import mt5_bridge

ROOT = Path(__file__).resolve().parent.parent
NOW = dt.datetime(2026, 12, 22, 1, 25, tzinfo=dt.timezone.utc)
CFG = json.loads((ROOT / "config" / "mt5_demo.json").read_text())


def candles(n=320, start=2000.0, drift=1.0, wiggle=0.0, forming=True):
    """Daily candles ending yesterday, plus a forming one for today when `forming`."""
    out = []
    first = NOW.replace(hour=0, minute=0) - dt.timedelta(days=n)
    for i in range(n + (1 if forming else 0)):
        t = first + dt.timedelta(days=i)
        c = (start + drift * i) * (1 + wiggle * (1 if i % 2 else -1))
        out.append({"symbol": "XAUUSD", "timeframe": "1d", "time": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "open": c, "high": c + 1, "low": c - 1, "close": c, "tickVolume": 100})
    return out


class FakeClient:
    def __init__(self, candle_list, positions=(), account_type="ACCOUNT_TRADE_MODE_DEMO", equity=10_000.0, ask=2320.5):
        self._candles, self._positions = candle_list, list(positions)
        self.info = {"type": account_type, "equity": equity, "balance": equity, "freeMargin": equity,
                     "broker": "Test", "server": "Test-Demo", "login": 1}
        self.ask = ask
        self.trades = []

    def account_information(self):
        return self.info

    def positions(self):
        return self._positions

    def specification(self, symbol):
        return {"contractSize": 100, "volumeMin": 0.01, "volumeStep": 0.01, "volumeMax": 50, "digits": 2}

    def price(self, symbol):
        return {"ask": self.ask, "bid": self.ask - 0.25}

    def candles(self, symbol, timeframe, limit):
        return self._candles

    def trade(self, body):
        self.trades.append(body)
        return {"stringCode": "TRADE_RETCODE_DONE", "orderId": str(len(self.trades))}


class BridgeTest(unittest.TestCase):
    def setUp(self):
        mt5_bridge.log = lambda e: None

    def test_forming_candle_is_dropped(self):
        closes = mt5_bridge.closed_daily_closes(candles(5), NOW)
        self.assertEqual(len(closes), 5)
        closes = mt5_bridge.closed_daily_closes(candles(5, forming=False), NOW)
        self.assertEqual(len(closes), 5)

    def test_refuses_non_demo_account(self):
        c = FakeClient(candles(), account_type="ACCOUNT_TRADE_MODE_REAL")
        r = mt5_bridge.run(CFG, c, {"alloc_pct": None, "day": None, "day_start_equity": None}, execute=True, at=NOW)
        self.assertEqual(r["event"], "halt")
        self.assertEqual(c.trades, [])

    def test_uptrend_enters_with_vol_scaled_size_when_executing(self):
        c = FakeClient(candles())
        state = {"alloc_pct": None, "day": None, "day_start_equity": None}
        s = mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertTrue(s["want_long"])
        self.assertEqual(len(c.trades), 1)
        t = c.trades[0]
        self.assertEqual(t["actionType"], "ORDER_TYPE_BUY")
        self.assertEqual(t["comment"], "DT long")
        # calm series -> 100 % allocation: 10000 / (2320.5 * 100) = 0.043 -> 0.04 lots
        self.assertEqual(t["volume"], 0.04)
        self.assertAlmostEqual(t["stopLoss"], round(2320.5 * 0.9, 2))
        self.assertEqual(state["alloc_pct"], 100.0)

    def test_dry_run_sends_nothing_but_reports_action(self):
        c = FakeClient(candles())
        s = mt5_bridge.run(CFG, c, {"alloc_pct": None, "day": None, "day_start_equity": None}, execute=False, at=NOW)
        self.assertEqual(c.trades, [])
        self.assertEqual(s["actions"][0]["label"], "entry")
        self.assertFalse(s["execute"])

    def test_holds_when_step_unchanged_and_resizes_when_it_changes(self):
        pos = [{"id": "1", "symbol": "XAUUSD", "type": "POSITION_TYPE_BUY", "volume": 0.04, "comment": "DT long"}]
        c = FakeClient(candles(), positions=pos)
        state = {"alloc_pct": 100.0, "day": None, "day_start_equity": None}
        s = mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertEqual(c.trades, [])
        self.assertEqual(s["lots_before"], 0.04)
        # wild market: allocation floor 25 % -> 0.01 lots, so close 0.03 of the 0.04
        c2 = FakeClient(candles(wiggle=0.03), positions=pos)
        state = {"alloc_pct": 100.0, "day": None, "day_start_equity": None}
        mt5_bridge.run(CFG, c2, state, execute=True, at=NOW)
        self.assertEqual(len(c2.trades), 1)
        self.assertEqual(c2.trades[0]["actionType"], "POSITION_PARTIAL")
        self.assertEqual(c2.trades[0]["volume"], 0.03)
        self.assertEqual(state["alloc_pct"], 25.0)

    def test_adopts_existing_position_after_restart(self):
        pos = [{"id": "1", "symbol": "XAUUSD", "type": "POSITION_TYPE_BUY", "volume": 0.04, "comment": "DT long"}]
        c = FakeClient(candles(), positions=pos)
        state = {"alloc_pct": None, "day": None, "day_start_equity": None}
        mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertEqual(c.trades, [])
        self.assertEqual(state["alloc_pct"], 100.0)

    def test_trend_off_closes_everything(self):
        pos = [{"id": "1", "symbol": "XAUUSD", "type": "POSITION_TYPE_BUY", "volume": 0.04, "comment": "DT long"}]
        c = FakeClient(candles(start=2600, drift=-1.0), positions=pos)
        state = {"alloc_pct": 100.0, "day": None, "day_start_equity": None}
        s = mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertFalse(s["want_long"])
        self.assertEqual(c.trades, [{"actionType": "POSITIONS_CLOSE_SYMBOL", "symbol": "XAUUSD"}])
        self.assertIsNone(state["alloc_pct"])

    def test_daily_loss_limit_closes_and_halts(self):
        pos = [{"id": "1", "symbol": "XAUUSD", "type": "POSITION_TYPE_BUY", "volume": 0.04, "comment": "DT long"}]
        c = FakeClient(candles(), positions=pos, equity=9_600.0)
        state = {"alloc_pct": 100.0, "day": NOW.date().isoformat(), "day_start_equity": 10_000.0}
        s = mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertEqual(c.trades[0]["actionType"], "POSITIONS_CLOSE_SYMBOL")
        self.assertEqual(s["daily_loss_pct"], 4.0)

    def test_ignores_positions_that_are_not_ours(self):
        pos = [{"id": "9", "symbol": "XAUUSD", "type": "POSITION_TYPE_BUY", "volume": 1.0, "comment": "manual"}]
        self.assertEqual(mt5_bridge.my_positions(pos, "XAUUSD"), [])

    def test_repo_config_is_demo_with_ea_defaults(self):
        self.assertEqual(CFG["mode"], "demo")
        self.assertLessEqual(CFG["strategy"]["allocation_pct"], 100)
        self.assertLessEqual(CFG["risk"]["max_daily_loss_pct"], 3.0)
        self.assertEqual(CFG["strategy"]["vol_target_pct"], 15.0)
