"""Compare the paper crypto bot's log with what the daily rule says it should have done.

  python research/paper_vs_backtest.py            # prints a short report
  python research/paper_vs_backtest.py --json     # machine-readable

Reads logs/crypto.jsonl and state/crypto_paper.json (written by the crypto Action) and the
data snapshot in research/data/. It reports run reliability (gaps between runs), the current
paper equity and positions, and, for every day the snapshot covers, whether the bot's
position agreed with the rule computed from the snapshot. Nothing here is a profit figure
that is not already in the log.
"""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from trading import daily_trend  # noqa: E402

LOG = ROOT / "logs" / "crypto.jsonl"
STATE = ROOT / "state" / "crypto_paper.json"
CONFIG = ROOT / "config" / "crypto.json"
DATA = {"BTC/USD": "BTCUSDT_4h.csv", "ETH/USD": "ETHUSDT_4h.csv", "SOL/USD": "SOLUSDT_4h.csv"}


def read_log(path=LOG):
    events = []
    if not path.exists():
        return events
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def run_reliability(events, now=None, days=7):
    """Runs per day and the longest gap between summaries over the last `days` days."""
    now = now or datetime.now(timezone.utc)
    times = sorted(parse_time(e["time"]) for e in events if e.get("event") == "summary" and "time" in e)
    recent = [t for t in times if t >= now - timedelta(days=days)]
    gaps = [(b - a).total_seconds() / 3600 for a, b in zip(recent, recent[1:])]
    return {"summaries_total": len(times), "first_run": times[0].isoformat() if times else None,
            "last_run": times[-1].isoformat() if times else None,
            f"runs_last_{days}d": len(recent), "longest_gap_h": round(max(gaps), 1) if gaps else None,
            "gaps_over_26h": sum(1 for g in gaps if g > 26),
            "hours_since_last_run": round((now - times[-1]).total_seconds() / 3600, 1) if times else None}


def rule_positions(cfg, min_bars=1):
    """{symbol: [(day_ts, want_long)]} from the data snapshot with the live config's rule."""
    p = {**daily_trend.DEFAULTS, **cfg.get("strategy", {})}
    out = {}
    for sym, fname in DATA.items():
        path = ROOT / "research" / "data" / fname
        if not path.exists():
            continue
        rows = []
        with open(path) as f:
            next(f)
            for line in f:
                t, o, h, l, c, v = line.split(",")
                rows.append([int(t), float(o), float(h), float(l), float(c), float(v)])
        daily = daily_trend.to_daily(rows, min_bars)
        closes = [d[4] for d in daily]
        sma = daily_trend.sma(closes, p["sma_days"])
        out[sym] = [(d[0], daily_trend.want_long(closes, i, p, sma)) for i, d in enumerate(daily)]
    return out


def compare(events, rule_pos):
    """For each summary event on a day the snapshot covers, compare open positions with
    the rule's decision for the previous daily close."""
    agree, disagree, checked = 0, 0, []
    for sym, series in rule_pos.items():
        by_day = {datetime.fromtimestamp(t / 1000, timezone.utc).date(): w for t, w in series}
        for e in events:
            if e.get("event") != "summary" or "time" not in e:
                continue
            day = parse_time(e["time"]).date() - timedelta(days=1)  # decision made on the previous close
            if day not in by_day or by_day[day] is None:
                continue
            held = any((o.get("symbol") == sym) for o in e.get("open", []))
            want = bool(by_day[day])
            if held == want:
                agree += 1
            else:
                disagree += 1
                checked.append({"symbol": sym, "run": e["time"], "rule_long": want, "bot_long": held})
    return {"checks": agree + disagree, "agree": agree, "disagree": disagree, "disagreements": checked[:20]}


def report(now=None):
    events = read_log()
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    cfg = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    summaries = [e for e in events if e.get("event") == "summary"]
    last = summaries[-1] if summaries else {}
    trades = [e for e in events if e.get("event") in ("buy", "sell")]
    rule_pos = rule_positions(cfg)
    snapshot_last = {sym: datetime.fromtimestamp(s[-1][0] / 1000, timezone.utc).date().isoformat()
                     for sym, s in rule_pos.items() if s}
    return {
        "mode": last.get("mode"), "strategy": cfg.get("strategy", {}).get("type"),
        "equity": last.get("equity"), "cash": last.get("cash"), "open": last.get("open", []),
        "state_day": state.get("day"), "trades_logged": len(trades),
        "last_trades": trades[-5:],
        "reliability": run_reliability(events, now),
        "snapshot_last_day": snapshot_last,
        "rule_vs_bot": compare(events, rule_pos),
    }


def to_markdown(r):
    rel, cmp_ = r["reliability"], r["rule_vs_bot"]
    lines = [f"- Mode **{r['mode']}**, strategy `{r['strategy']}`, equity **{r['equity']}**, cash {r['cash']}, "
             f"open positions {len(r['open'])}, trades logged {r['trades_logged']}.",
             f"- Runs: {rel['summaries_total']} total, {rel.get('runs_last_7d')} in the last 7 days, longest gap "
             f"{rel['longest_gap_h']} h, gaps over 26 h: {rel['gaps_over_26h']}, hours since last run: "
             f"{rel['hours_since_last_run']}."]
    if cmp_["checks"]:
        lines.append(f"- Rule vs bot on days the snapshot covers: {cmp_['agree']} agree, {cmp_['disagree']} disagree.")
    else:
        lines.append(f"- Rule vs bot: no overlap yet between the log and the data snapshot (snapshot ends "
                     f"{r['snapshot_last_day']}); the check starts once the snapshot is refreshed past the log's first day.")
    if r["last_trades"]:
        lines.append("- Last trades: " + "; ".join(f"{t['event']} {t.get('symbol')} @ {t.get('price')} ({t.get('time', '')[:10]})" for t in r["last_trades"]))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = report()
    print(json.dumps(r, indent=1, default=str) if a.json else to_markdown(r))


if __name__ == "__main__":
    main()
