import datetime as dt
import json
import unittest
from pathlib import Path

from trading import mt5_bridge

ROOT = Path(__file__).resolve().parent.parent
NOW = dt.datetime(2026, 12, 22, 1, 25, tzinfo=dt.timezone.utc)
CFG = json.loads((ROOT / "config" / "mt5_demo.json").read_text())


# Field names as in MetaApi's MetatraderSymbolSpecification. initialMargin is before
# leverage there, so it must not be read as margin per lot.
SPEC = {"contractSize": 100, "minVolume": 0.01, "volumeStep": 0.01, "maxVolume": 50, "digits": 2,
        "point": 0.01, "initialMargin": 100_000}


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


def fresh(alloc=None):
    return {"alloc_pct": alloc, "day": None, "baseline_equity": None, "last_equity": None}


def position(pid="1", volume=0.04, magic=CFG["magic"], comment="DT long"):
    return {"id": pid, "symbol": "XAUUSD", "type": "POSITION_TYPE_BUY", "volume": volume,
            "magic": magic, "comment": comment}


class FakeClient:
    def __init__(self, candle_list, positions=(), account_type="ACCOUNT_TRADE_MODE_DEMO", equity=10_000.0, ask=2320.5):
        self._candles, self._positions = candle_list, list(positions)
        self.info = {"type": account_type, "equity": equity, "balance": equity, "freeMargin": equity,
                     "broker": "Test", "server": "Test-Demo", "login": 1}
        self.ask = ask
        self.trades = []
        self.margin = ask * 100 / 100      # 1 lot at 1:100
        self.reply = "TRADE_RETCODE_DONE"

    def margin_per_lot(self, symbol, price):
        return self.margin

    def account_information(self):
        return self.info

    def positions(self):
        return self._positions

    def specification(self, symbol):
        return {**SPEC}

    def price(self, symbol):
        return {"ask": self.ask, "bid": self.ask - 0.25}

    def candles(self, symbol, timeframe, limit):
        return self._candles

    def trade(self, body):
        self.trades.append(body)
        return {"stringCode": self.reply, "orderId": str(len(self.trades))}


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
        r = mt5_bridge.run(CFG, c, fresh(), execute=True, at=NOW)
        self.assertEqual(r["event"], "halt")
        self.assertEqual(c.trades, [])

    def test_uptrend_enters_with_vol_scaled_size_when_executing(self):
        c = FakeClient(candles())
        state = fresh()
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
        s = mt5_bridge.run(CFG, c, fresh(), execute=False, at=NOW)
        self.assertEqual(c.trades, [])
        self.assertEqual(s["actions"][0]["label"], "entry")
        self.assertFalse(s["execute"])

    def test_holds_when_step_unchanged_and_resizes_when_it_changes(self):
        pos = [position()]
        c = FakeClient(candles(), positions=pos)
        state = fresh(100.0)
        s = mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertEqual(c.trades, [])
        self.assertEqual(s["lots_before"], 0.04)
        # wild market: allocation floor 25 % -> 0.01 lots, so close 0.03 of the 0.04
        c2 = FakeClient(candles(wiggle=0.03), positions=pos)
        state = fresh(100.0)
        mt5_bridge.run(CFG, c2, state, execute=True, at=NOW)
        self.assertEqual(len(c2.trades), 1)
        self.assertEqual(c2.trades[0]["actionType"], "POSITION_PARTIAL")
        self.assertEqual(c2.trades[0]["volume"], 0.03)
        self.assertEqual(state["alloc_pct"], 25.0)

    def test_adopts_existing_position_after_restart(self):
        pos = [position()]
        c = FakeClient(candles(), positions=pos)
        state = fresh()
        mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertEqual(c.trades, [])
        self.assertEqual(state["alloc_pct"], 100.0)

    def test_trend_off_closes_everything(self):
        pos = [position()]
        c = FakeClient(candles(start=2600, drift=-1.0), positions=pos)
        state = fresh(100.0)
        s = mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertFalse(s["want_long"])
        self.assertEqual(c.trades, [{"actionType": "POSITION_CLOSE_ID", "positionId": "1"}])
        self.assertIsNone(state["alloc_pct"])

    def test_daily_loss_limit_closes_and_halts(self):
        pos = [position()]
        c = FakeClient(candles(), positions=pos, equity=9_600.0)
        state = {**fresh(100.0), "day": "2026-12-21", "last_equity": 10_000.0}
        s = mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertEqual(c.trades, [{"actionType": "POSITION_CLOSE_ID", "positionId": "1"}])
        self.assertEqual(s["loss_since_prev_run_pct"], 4.0)

    def test_loss_lock_fires_across_daily_runs_and_holds_that_day(self):
        state, day = fresh(100.0), dt.timedelta(days=1)
        mt5_bridge.run(CFG, FakeClient(candles(), [position()], equity=10_000.0), state, execute=True, at=NOW)
        c = FakeClient(candles(), [position()], equity=9_600.0)
        mt5_bridge.run(CFG, c, state, execute=True, at=NOW + day)
        self.assertEqual([t["actionType"] for t in c.trades], ["POSITION_CLOSE_ID"])
        again = FakeClient(candles(), equity=9_600.0)
        mt5_bridge.run(CFG, again, state, execute=True, at=NOW + day + dt.timedelta(hours=3))
        self.assertEqual(again.trades, [])          # no re-entry on the day of the lock
        later = FakeClient(candles(), equity=9_600.0)
        mt5_bridge.run(CFG, later, state, execute=True, at=NOW + 2 * day)
        self.assertEqual([t["actionType"] for t in later.trades], ["ORDER_TYPE_BUY"])

    def test_small_loss_does_not_lock(self):
        state = {**fresh(100.0), "day": "2026-12-21", "last_equity": 10_000.0}
        c = FakeClient(candles(), [position()], equity=9_750.0)
        mt5_bridge.run(CFG, c, state, execute=True, at=NOW)
        self.assertEqual(c.trades, [])

    def test_exits_never_touch_positions_that_are_not_ours(self):
        manual = position("9", 1.0, magic=0, comment="manual")
        lookalike = position("8", 1.0, magic=0, comment="DT long")
        ours = [position("1"), position("2", 0.01)]
        down = FakeClient(candles(start=2600, drift=-1.0), [manual, lookalike, *ours])
        mt5_bridge.run(CFG, down, fresh(100.0), execute=True, at=NOW)
        lossy = FakeClient(candles(), [manual, lookalike, *ours], equity=9_000.0)
        mt5_bridge.run(CFG, lossy, {**fresh(100.0), "day": "2026-12-21", "last_equity": 10_000.0}, execute=True, at=NOW)
        for c in (down, lossy):
            self.assertEqual(c.trades, [{"actionType": "POSITION_CLOSE_ID", "positionId": i} for i in ("1", "2")])

    def test_entry_carries_our_magic_so_the_next_run_recognises_it(self):
        c = FakeClient(candles())
        mt5_bridge.run(CFG, c, fresh(), execute=True, at=NOW)
        t = c.trades[0]
        opened = position("5", t["volume"], magic=t["magic"], comment=None)   # brokers may drop comments
        self.assertEqual(len(mt5_bridge.my_positions([opened], "XAUUSD", CFG["magic"])), 1)

    def test_failed_close_still_tries_the_rest_then_raises(self):
        c = FakeClient(candles(start=2600, drift=-1.0), [position("1"), position("2")])
        c.reply = "TRADE_RETCODE_MARKET_CLOSED"
        with self.assertRaises(RuntimeError):
            mt5_bridge.run(CFG, c, fresh(100.0), execute=True, at=NOW)
        self.assertEqual(len(c.trades), 2)

    def test_partial_fill_is_not_an_error(self):
        c = FakeClient(candles())
        c.reply = "TRADE_RETCODE_DONE_PARTIAL"
        mt5_bridge.run(CFG, c, fresh(), execute=True, at=NOW)
        self.assertEqual(len(c.trades), 1)

    def test_dry_run_does_not_record_a_resize(self):
        state = fresh(100.0)
        mt5_bridge.run(CFG, FakeClient(candles(wiggle=0.03), [position()]), state, execute=False, at=NOW)
        self.assertEqual(state["alloc_pct"], 100.0)

    def test_margin_cap_and_broker_minimum_lot(self):
        args = dict(equity=10_000, alloc_pct=100, ask=2000.0, current_lots=0, free_margin=10_000, max_margin_pct=30)
        self.assertEqual(mt5_bridge.target_lots(**args, spec=SPEC, margin_per_lot=2_000), 0.05)
        self.assertEqual(mt5_bridge.target_lots(**args, spec=SPEC, margin_per_lot=100_000), 0.03)
        big = {**SPEC, "minVolume": 0.1, "volumeStep": 0.1}
        self.assertEqual(mt5_bridge.target_lots(**args, spec=big, margin_per_lot=2_000), 0.0)

    def test_repo_config_is_demo_with_ea_defaults(self):
        self.assertEqual(CFG["mode"], "demo")
        self.assertLessEqual(CFG["strategy"]["allocation_pct"], 100)
        self.assertLessEqual(CFG["risk"]["max_daily_loss_pct"], 3.0)
        self.assertEqual(CFG["strategy"]["vol_target_pct"], 15.0)
