"""Run the gold daily-trend rule on a MetaTrader 5 DEMO account through MetaApi.

Why: the EA (mt5/XAUUSD_DailyTrend.mq5) needs a Windows terminal that stays on.
MetaApi (metaapi.cloud) hosts the terminal connection and exposes it as REST,
so this module can run the same rule from GitHub Actions or a Linux session,
once a day, against a demo account. It is the "connected demo" in
mt5/VALIDATION.md step 3: same rule, same sizing, same caps as the EA, with a
log and a state file the research loop can compare with the backtest.

Hard limits, by design:
- Demo only. The account's type must be ACCOUNT_TRADE_MODE_DEMO or nothing is
  sent, whatever the config says. There is no live mode in this module.
- Orders go out only with --execute AND env MT5_DEMO_EXECUTE=yes; otherwise
  every run is a dry run that logs what it would do.
- Touches only its own positions: those carrying its magic number (config
  `magic`, the EA's default). Everything is closed by position id, never by
  symbol, so gold trades opened by hand are left alone (on a hedging account;
  a netting account merges them into one position, so do not mix there).
- Risk caps mirror the EA: allocation <= 100 % of equity, vol scaling only
  shrinks it, spread filter, margin cap, disaster stop.
- The 3 % loss lock compares equity with the previous run, because this runs
  once a day. It cannot act between runs; intraday only the disaster stop,
  which sits at the broker, protects the position.
- Secrets come from the environment (METAAPI_TOKEN, METAAPI_ACCOUNT_ID), never
  from the repo.

MetaApi REST (auth-token header; region in the hostname, see app.metaapi.cloud/token):
  client API       https://mt-client-api-v1.<region>.agiliumtrade.ai
  market data API  https://mt-market-data-client-api-v1.<region>.agiliumtrade.ai
"""

import argparse
import datetime as dt
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from trading import daily_trend

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "mt5_demo.json"
STATE = ROOT / "state" / "mt5_demo.json"
LOG = ROOT / "logs" / "mt5_demo.jsonl"
COMMENT = "DT long"
# The codes MetaApi documents as success (MetatraderTradeResponse).
TRADE_OK = {"ERR_NO_ERROR", "TRADE_RETCODE_PLACED", "TRADE_RETCODE_DONE",
            "TRADE_RETCODE_DONE_PARTIAL", "TRADE_RETCODE_NO_CHANGES"}
DAY = dt.timedelta(days=1)


def now():
    return dt.datetime.now(dt.timezone.utc)


def log(event):
    event = {**event, "time": now().isoformat(timespec="seconds")}
    print(json.dumps(event), flush=True)
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a") as f:
        f.write(json.dumps(event) + "\n")


class MetaApiClient:
    """Thin REST client. Every method returns parsed JSON or raises RuntimeError."""

    def __init__(self, token, account_id, region="new-york", timeout=120):
        if not token or not account_id:
            raise RuntimeError("METAAPI_TOKEN and METAAPI_ACCOUNT_ID must be set")
        self.token, self.account_id, self.timeout = token, account_id, timeout
        self.client = f"https://mt-client-api-v1.{region}.agiliumtrade.ai"
        self.market = f"https://mt-market-data-client-api-v1.{region}.agiliumtrade.ai"

    def _call(self, base, path, body=None, params=None):
        url = f"{base}/users/current/accounts/{self.account_id}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                     headers={"auth-token": self.token, "Accept": "application/json",
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"MetaApi {e.code} on {path}: {e.read().decode()[:300]}") from None

    def account_information(self):
        return self._call(self.client, "/account-information")

    def positions(self):
        return self._call(self.client, "/positions")

    def specification(self, symbol):
        return self._call(self.client, f"/symbols/{symbol}/specification")

    def price(self, symbol):
        return self._call(self.client, f"/symbols/{symbol}/current-price")

    def candles(self, symbol, timeframe="1d", limit=400):
        return self._call(self.market, f"/historical-market-data/symbols/{symbol}/timeframes/{timeframe}/candles",
                          params={"limit": limit})

    def margin_per_lot(self, symbol, price):
        """Account-currency margin for 1 lot. Not spec.initialMargin: that is before
        leverage and in the margin currency."""
        r = self._call(self.client, "/calculate-margin",
                       body={"symbol": symbol, "type": "ORDER_TYPE_BUY", "volume": 1.0, "openPrice": price})
        return float(r["margin"])

    def trade(self, body):
        return self._call(self.client, "/trade", body=body)


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"alloc_pct": None, "day": None, "baseline_equity": None, "last_equity": None}


def save_state(state):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2) + "\n")


def parse_time(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def closed_daily_closes(candles, at=None):
    """Closes of completed D1 candles, oldest first. MetaApi returns candles in
    time order; the last one is still forming if it started less than a day ago."""
    at = at or now()
    cs = sorted(candles, key=lambda c: c["time"])
    if cs and at - parse_time(cs[-1]["time"]) < DAY:
        cs = cs[:-1]
    return [c["close"] for c in cs]


def my_positions(positions, symbol, magic):
    return [p for p in positions if p.get("symbol") == symbol and p.get("type") == "POSITION_TYPE_BUY"
            and p.get("magic") == magic]


def floor_step(x, step):
    return math.floor(x / step + 1e-9) * step if step > 0 else x


def target_lots(equity, alloc_pct, ask, spec, current_lots, free_margin, max_margin_pct, margin_per_lot):
    """Lots so that notional = alloc_pct of equity, floored to the volume step, never
    below the minimum lot (then 0). The margin cap limits only what is added."""
    contract = spec.get("contractSize") or 0
    if contract <= 0 or ask <= 0 or equity <= 0:
        return 0.0
    lots = equity * alloc_pct / 100 / (ask * contract)
    if margin_per_lot > 0:
        lots = min(lots, current_lots + max(0.0, free_margin) * max_margin_pct / 100 / margin_per_lot)
    step, vmin, vmax = spec["volumeStep"], spec["minVolume"], spec["maxVolume"]
    lots = floor_step(lots, step)
    if lots < vmin:
        return 0.0
    return round(min(lots, vmax), 2)


def daily_loss_pct(state, equity, today):
    """Loss since the previous day's last run. Re-runs on the same day keep the same
    baseline, so a lock holds for the rest of that day."""
    if state.get("day") != today:
        state["day"], state["baseline_equity"] = today, state.get("last_equity") or equity
    state["last_equity"] = equity
    start = state.get("baseline_equity") or equity
    return max(0.0, (start - equity) / start * 100) if start > 0 else 0.0


def run(cfg, client, state, execute=False, at=None):
    """One daily decision. Returns the summary event. Sends orders only when
    execute is True, the account is a demo and trading_enabled is set."""
    at = at or now()
    p = {**daily_trend.DEFAULTS, **cfg.get("strategy", {})}
    risk, symbol, magic = cfg["risk"], cfg["symbol"], cfg["magic"]
    alloc_before = state.get("alloc_pct")

    info = client.account_information()
    if info.get("type") != "ACCOUNT_TRADE_MODE_DEMO":
        log({"event": "halt", "reason": f"account type {info.get('type')} is not a demo account; this bridge is demo-only"})
        return {"event": "halt"}
    equity = float(info["equity"])
    loss = daily_loss_pct(state, equity, at.date().isoformat())

    closes = closed_daily_closes(client.candles(symbol, "1d", 400), at)
    want = daily_trend.want_long(closes, len(closes) - 1, p) if closes else None
    alloc = daily_trend.vol_allocation_pct(closes, len(closes) - 1, p) if want else None
    positions = my_positions(client.positions(), symbol, magic)
    held = round(sum(float(x["volume"]) for x in positions), 2)
    actions = []

    def send(body, label):
        actions.append({**body, "label": label})
        if not execute:
            return
        r = client.trade(body)
        log({"event": "order", "label": label, "request": body, "response": r})
        if r.get("stringCode") not in TRADE_OK:
            raise RuntimeError(f"trade failed: {r}")

    def close_mine(label):
        """Close our positions one by one; try them all before reporting a failure."""
        errors = []
        for pos in positions:
            try:
                send({"actionType": "POSITION_CLOSE_ID", "positionId": pos["id"]}, label)
            except RuntimeError as e:
                errors.append(str(e))
        if errors:
            raise RuntimeError("; ".join(errors))
        state["alloc_pct"] = None

    if loss >= risk["max_daily_loss_pct"]:
        log({"event": "halt", "reason": f"loss since previous run {loss:.2f}% hit limit"})
        close_mine("daily loss limit")
    elif want is None:
        log({"event": "skip", "reason": f"not enough history ({len(closes)} closed days)"})
    elif not want:
        close_mine("trend off")
    else:
        spec = client.specification(symbol)
        price = client.price(symbol)
        ask, bid = float(price["ask"]), float(price["bid"])
        point = spec.get("point") or 10 ** -int(spec["digits"])
        spread_points = (ask - bid) / point if point else 0
        stored = state.get("alloc_pct")
        if held > 0 and stored is None:
            state["alloc_pct"] = alloc              # adopt, like the EA after a restart
            log({"event": "adopt", "alloc_pct": alloc, "lots": held})
        elif held <= 0 or abs((stored or 0) - alloc) > 1e-6:
            target = target_lots(equity, alloc, ask, spec, held, float(info.get("freeMargin", equity)),
                                 risk["max_margin_pct"], client.margin_per_lot(symbol, ask))
            diff = round(target - held, 2)
            step = spec["volumeStep"]
            if diff >= step - 1e-9:
                if not cfg.get("trading_enabled", True):
                    log({"event": "skip", "reason": "trading disabled"})
                elif spread_points > risk["max_spread_points"]:
                    log({"event": "skip", "reason": f"spread {spread_points:.0f} > {risk['max_spread_points']} points"})
                elif diff < spec["minVolume"]:
                    state["alloc_pct"] = alloc
                else:
                    body = {"actionType": "ORDER_TYPE_BUY", "symbol": symbol, "volume": diff, "comment": COMMENT, "magic": magic}
                    if risk.get("disaster_stop_pct", 0) > 0:
                        body["stopLoss"] = round(ask * (1 - risk["disaster_stop_pct"] / 100), int(spec.get("digits", 2)))
                    send(body, "entry" if held <= 0 else "vol scaling up")
                    state["alloc_pct"] = alloc
            elif diff <= -step + 1e-9:
                if target <= 0:
                    close_mine("below minimum lot")
                else:
                    remaining = -diff
                    for pos in sorted(positions, key=lambda x: float(x["volume"])):
                        if remaining < step - 1e-9:
                            break
                        part = min(float(pos["volume"]), remaining)
                        if float(pos["volume"]) - part < spec["minVolume"] - 1e-9:
                            send({"actionType": "POSITION_CLOSE_ID", "positionId": pos["id"]}, "vol scaling down")
                            remaining -= float(pos["volume"])
                        else:
                            send({"actionType": "POSITION_PARTIAL", "positionId": pos["id"],
                                  "volume": round(floor_step(part, step), 2)}, "vol scaling down")
                            remaining -= part
                    state["alloc_pct"] = alloc
            else:
                state["alloc_pct"] = alloc
        else:
            log({"event": "hold", "alloc_pct": alloc, "lots": held})

    if not execute:
        state["alloc_pct"] = alloc_before       # nothing was traded, so nothing was sized

    summary = {"event": "summary", "mode": "demo", "execute": execute, "symbol": symbol,
               "broker": info.get("broker"), "server": info.get("server"), "login": info.get("login"),
               "equity": round(equity, 2), "balance": round(float(info.get("balance", 0)), 2),
               "closed_days": len(closes), "want_long": want, "alloc_pct": alloc, "lots_before": held,
               "actions": actions, "loss_since_prev_run_pct": round(loss, 2)}
    log(summary)
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=str(CONFIG))
    ap.add_argument("--execute", action="store_true", help="send orders (demo account only; also needs MT5_DEMO_EXECUTE=yes)")
    ap.add_argument("--account-info", action="store_true", help="print account information and exit")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text())
    client = MetaApiClient(os.environ.get("METAAPI_TOKEN"), os.environ.get("METAAPI_ACCOUNT_ID"), cfg.get("region", "new-york"))
    if a.account_info:
        info = client.account_information()
        print(json.dumps({k: info.get(k) for k in ("broker", "server", "login", "type", "currency", "balance", "equity", "leverage")}, indent=2))
        return
    execute = a.execute and os.environ.get("MT5_DEMO_EXECUTE") == "yes"
    if a.execute and not execute:
        print("--execute ignored: set MT5_DEMO_EXECUTE=yes to send orders", file=sys.stderr)
    state = load_state()
    run(cfg, client, state, execute=execute)
    save_state(state)    # not reached when an order failed: the next run then retries from the old state


if __name__ == "__main__":
    main()
