"""Walk-forward stability of the daily rules: the same fixed rules as research/strategy_zoo.py,
but judged period by period (calendar half-years) instead of on one in-sample / out-of-sample
split. A rule that is positive in most periods with a small worst period is more believable
than one that owes its result to a single year.

  python research/walk_forward.py                       # research/backtests/<today>/walk_forward.{md,json}
  python research/walk_forward.py --out-dir /tmp/wf --period Q   # calendar quarters

No parameter is fitted here; this is a different cut of the same backtests. Past results
are not forecasts.
"""

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import strategy_zoo as zoo  # noqa: E402


def period_key(ts_ms, period):
    d = datetime.fromtimestamp(ts_ms / 1000, timezone.utc)
    if period == "Q":
        return f"{d.year}-Q{(d.month - 1) // 3 + 1}"
    if period == "Y":
        return str(d.year)
    return f"{d.year}-H{1 if d.month <= 6 else 2}"


def period_returns(curve, ts, period):
    """Return % per calendar period from an equity curve marked on daily closes.
    The first period starts at the first marked day (after indicator warm-up)."""
    out, start_val, cur = [], None, None
    for v, t in zip(curve, ts):
        k = period_key(t, period)
        if k != cur:
            if cur is not None:
                out.append((cur, round((prev / start_val - 1) * 100, 2)))
            cur, start_val = k, prev if cur is not None else v
        prev = v
    if cur is not None:
        out.append((cur, round((prev / start_val - 1) * 100, 2)))
    return out


def stability(rets):
    vals = [r for _, r in rets]
    if not vals:
        return {}
    pos = sum(1 for v in vals if v > 0)
    return {"periods": len(vals), "positive": pos, "positive_share_pct": round(pos / len(vals) * 100, 0),
            "median_pct": round(statistics.median(vals), 2), "worst_pct": min(vals), "best_pct": max(vals)}


def run(period="H"):
    results = {}
    for name, fname, fee, split, min_bars in zoo.MARKETS:
        bars = zoo.load_candles(zoo.DATA / fname)
        daily = zoo.to_daily(bars, min_bars)
        results[name] = {}
        rules = dict(zoo.DAILY_RULES)
        rules["buy_and_hold"] = (lambda d, p: (lambda i: 1), {})
        for rule, (factory, p) in rules.items():
            if p.get("target_vol") == "per-market":
                p = {**p, "target_vol": zoo.TARGET_VOL.get(name, 0.50)}
            want = factory(daily, p)
            r = zoo.run_daily(daily, want, fee, 0)
            # drop the warm-up (None decisions) so every rule is judged from the same day
            first = next((i for i in range(len(daily)) if want(i) is not None), 0)
            # want() may be stateful; rebuild and rerun from the warm start
            want = factory(daily, p)
            r = zoo.run_daily(daily, want, fee, first)
            rets = period_returns(r["curve"], r["curve_ts"], period)
            results[name][rule] = {"full": zoo.strip(r), "periods": rets, "stability": stability(rets),
                                   "first_day": zoo.fmt(daily[first][0])}
    return results


def md_report(results, period, today):
    label = {"H": "calendar half-years", "Q": "calendar quarters", "Y": "calendar years"}[period]
    lines = [f"# Walk-forward stability ({today})", "",
             f"Fixed daily rules from `research/strategy_zoo.py`, judged per {label}. Each rule starts on the "
             "first day its indicators are warm (so the first period can be partial). Columns: periods, "
             "share of positive periods, median / worst / best period return, and the full-run return, max "
             "drawdown and return-to-drawdown ratio. Not a forecast.", ""]
    for market, rules in results.items():
        lines += [f"## {market}", "",
                  "| Rule | from | periods | positive | median % | worst % | best % | full return % | max DD % | return/DD |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for rule, r in rules.items():
            s, f = r["stability"], r["full"]
            ratio = f["return_pct"] / f["max_drawdown_pct"] if f["max_drawdown_pct"] else float("inf")
            lines.append(f"| {rule} | {r['first_day']} | {s['periods']} | {s['positive']}/{s['periods']} "
                         f"({s['positive_share_pct']:.0f}%) | {s['median_pct']:.2f} | {s['worst_pct']:.2f} | "
                         f"{s['best_pct']:.2f} | {f['return_pct']:.2f} | {f['max_drawdown_pct']:.2f} | {ratio:.2f} |")
        lines.append("")
        # per-period matrix for the market
        periods = [k for k, _ in next(iter(rules.values()))["periods"]]
        lines += ["Per-period return %:", "", "| Rule | " + " | ".join(periods) + " |", "|---|" + "---|" * len(periods)]
        for rule, r in rules.items():
            d = dict(r["periods"])
            lines.append(f"| {rule} | " + " | ".join(f"{d[k]:.1f}" if k in d else "" for k in periods) + " |")
        lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir")
    ap.add_argument("--period", choices=["H", "Q", "Y"], default="H")
    args = ap.parse_args()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "research" / "backtests" / today
    out_dir.mkdir(parents=True, exist_ok=True)
    results = run(args.period)
    (out_dir / "walk_forward.json").write_text(json.dumps({"generated": today, "period": args.period, "results": results}, indent=1, default=str))
    text = md_report(results, args.period, today)
    (out_dir / "walk_forward.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
