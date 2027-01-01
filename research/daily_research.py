"""Daily research note: one page that says what the data, the paper bot and the fixed-rule
studies look like today, and lists candidate improvements that passed the pre-registered
screens. It changes no bot setting; proposals wait for a human.

  python research/daily_research.py                 # research/notes/<today>.md + LATEST.md
  python research/daily_research.py --out-dir /tmp  # elsewhere

Run daily by .github/workflows/research.yml after the data refresh. Screens (fixed in
advance, see research/IMPROVEMENT_PLAN.md section 4):
  1. a candidate must be positive out of sample on the main split;
  2. its share of positive walk-forward periods must not be below the current rule's;
  3. its worst period must not be worse than the current rule's worst period;
  4. its full-run return-to-drawdown ratio must beat the current rule's;
  5. rules with fewer than 30 trades in the full window are reported but flagged.
Passing the screens makes a rule a proposal to study further (walk-forward on fresh data,
paper trade), not a change.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import paper_vs_backtest  # noqa: E402
import strategy_zoo as zoo  # noqa: E402
import walk_forward as wf  # noqa: E402

CURRENT = "sma200_mom (current bot)"
MIN_TRADES = 30
# Rules already running, per market: the note reports them but no longer proposes them.
ADOPTED = {"XAUUSD": {"sma200_mom_volscaled"}}   # gold EA 1.10+, approved 2026-12-22


def ratio(r):
    return r["return_pct"] / r["max_drawdown_pct"] if r["max_drawdown_pct"] else float("inf")


def screen(zoo_daily, wf_rules):
    """Apply the five screens to every daily rule of one market."""
    cur_z, cur_w = zoo_daily[CURRENT], wf_rules[CURRENT]
    cur_oos = cur_z.get("out-of-sample", cur_z["full"])
    rows = []
    for rule, by_w in zoo_daily.items():
        if rule == CURRENT:
            continue
        oos = by_w.get("out-of-sample", by_w["full"])
        w = wf_rules.get(rule)
        if not w:
            continue
        s, cs = w["stability"], cur_w["stability"]
        checks = {
            "oos_positive": oos["return_pct"] > 0,
            "positive_share": s["positive_share_pct"] >= cs["positive_share_pct"],
            "worst_period": s["worst_pct"] >= cs["worst_pct"],
            "return_to_dd": ratio(by_w["full"]) > ratio(cur_z["full"]),
        }
        rows.append({"rule": rule, "passes": all(checks.values()), "checks": checks,
                     "few_trades": by_w["full"]["trades"] < MIN_TRADES,
                     "oos_return_pct": oos["return_pct"], "oos_dd_pct": oos["max_drawdown_pct"],
                     "full_return_pct": by_w["full"]["return_pct"], "full_dd_pct": by_w["full"]["max_drawdown_pct"],
                     "trades": by_w["full"]["trades"], "positive_share_pct": s["positive_share_pct"],
                     "worst_pct": s["worst_pct"], "return_to_dd": round(ratio(by_w["full"]), 2)})
    rows.sort(key=lambda r: (not r["passes"], -r["return_to_dd"]))
    current = {"oos_return_pct": cur_oos["return_pct"], "oos_dd_pct": cur_oos["max_drawdown_pct"],
               "full_return_pct": cur_z["full"]["return_pct"], "full_dd_pct": cur_z["full"]["max_drawdown_pct"],
               "trades": cur_z["full"]["trades"], "positive_share_pct": cur_w["stability"]["positive_share_pct"],
               "worst_pct": cur_w["stability"]["worst_pct"], "return_to_dd": round(ratio(cur_z["full"]), 2)}
    return current, rows


def data_coverage(today):
    out = {}
    for name, fname, fee, split, min_bars in zoo.MARKETS:
        path = zoo.DATA / fname
        if not path.exists():
            out[name] = {"error": "missing"}
            continue
        bars = zoo.load_candles(path)
        last = datetime.fromtimestamp(bars[-1][0] / 1000, timezone.utc).date()
        out[name] = {"bars": len(bars), "first": zoo.fmt(bars[0][0]), "last": last.isoformat(),
                     "days_behind": (today - last).days}
    return out


def build(today=None):
    today = today or datetime.now(timezone.utc).date()
    zoo_results, wf_results = {}, wf.run("H")
    for name, fname, fee, split, min_bars in zoo.MARKETS:
        bars = zoo.load_candles(zoo.DATA / fname)
        daily = zoo.to_daily(bars, min_bars)
        sp = zoo.split_ts(split)
        res = {"daily": {r: {w: zoo.strip(x) for w, x in bw.items()}
                         for r, bw in zoo.run_daily_family(daily, fee, sp, market=name).items()}}
        if name == "XAUUSD":
            res["session"] = {r: {w: zoo.strip(x) for w, x in bw.items()}
                              for r, bw in zoo.run_session_family(bars, fee, sp).items()}
        zoo_results[name] = res
    screens = {m: screen(zoo_results[m]["daily"], wf_results[m]) for m in zoo_results}
    paper = paper_vs_backtest.report()
    return {"date": today.isoformat(), "coverage": data_coverage(today), "paper": paper,
            "screens": screens, "zoo": zoo_results,
            "walk_forward": {m: {r: {"stability": v["stability"], "first_day": v["first_day"]}
                                 for r, v in rules.items()} for m, rules in wf_results.items()}}


def fmt_row(name, r, flag=""):
    return (f"| {name}{flag} | {r['oos_return_pct']:.1f} / {r['oos_dd_pct']:.1f} | {r['full_return_pct']:.1f} / "
            f"{r['full_dd_pct']:.1f} | {r['trades']} | {r['positive_share_pct']:.0f}% | {r['worst_pct']:.1f} | {r['return_to_dd']:.2f} |")


def to_markdown(note):
    d = note["date"]
    lines = [f"# Daily research note {d}", "",
             "Automated. Fixed rules, no fitting, no bot setting changed. Past results are not forecasts.", "",
             "## Data", "", "| Market | bars | first | last | days behind |", "|---|---|---|---|---|"]
    for m, c in note["coverage"].items():
        if "error" in c:
            lines.append(f"| {m} | missing | | | |")
        else:
            lines.append(f"| {m} | {c['bars']} | {c['first']} | {c['last']} | {c['days_behind']} |")
    lines += ["", "## Paper crypto bot", "", paper_vs_backtest.to_markdown(note["paper"]), ""]
    lines += ["## Candidate screen (daily rules vs the current SMA200 + momentum rule)", "",
              "Columns: out-of-sample return / max DD %, full return / max DD %, trades, share of positive "
              "half-years, worst half-year %, full return-to-drawdown. **bold** = passes all four screens; "
              "(!) = fewer than 30 trades, no statistical weight.", ""]
    proposals = []
    for m, (cur, rows) in note["screens"].items():
        lines += [f"### {m}", "", "| Rule | OOS ret / DD | full ret / DD | trades | positive | worst | ret/DD |",
                  "|---|---|---|---|---|---|---|", fmt_row("current rule", cur, " (!)" if cur["trades"] < MIN_TRADES else "")]
        for r in rows:
            name = f"**{r['rule']}**" if r["passes"] else r["rule"]
            lines.append(fmt_row(name, r, " (!)" if r["few_trades"] else ""))
            if r["passes"]:
                proposals.append((m, r))
        lines.append("")
    if "XAUUSD" in note["zoo"] and "session" in note["zoo"]["XAUUSD"]:
        lines += ["### XAUUSD session rules (H1)", "", "| Rule | OOS ret / DD | full ret / DD | trades | PF full |", "|---|---|---|---|---|"]
        for r, by_w in note["zoo"]["XAUUSD"]["session"].items():
            f, o = by_w["full"], by_w.get("out-of-sample", by_w["full"])
            lines.append(f"| {r} | {o['return_pct']:.1f} / {o['max_drawdown_pct']:.1f} | {f['return_pct']:.1f} / "
                         f"{f['max_drawdown_pct']:.1f} | {f['trades']} | {f['profit_factor']} |")
        lines.append("")
    lines += ["## Proposals (not applied)", ""]
    for m, rules in ADOPTED.items():
        for rule in sorted(rules):
            if any(mm == m and r["rule"] == rule for mm, r in proposals):
                lines.append(f"- {m}: `{rule}` still passes all screens; it is already the rule the gold EA runs "
                             "(InpVolTargetPct 15), so nothing to change.")
    proposals = [(m, r) for m, r in proposals if r["rule"] not in ADOPTED.get(m, ())]
    if proposals:
        for m, r in proposals:
            lines.append(f"- **{m}: {r['rule']}** passed all screens (OOS {r['oos_return_pct']:.1f} %, positive half-years "
                         f"{r['positive_share_pct']:.0f} %, worst {r['worst_pct']:.1f} %, return/DD {r['return_to_dd']:.2f} vs "
                         f"{note['screens'][m][0]['return_to_dd']:.2f}){' with fewer than 30 trades' if r['few_trades'] else ''}. "
                         "Next step: keep it on the daily note for a month of fresh data, then paper trade it beside the current rule.")
    else:
        lines.append("- No rule passed all screens today.")
    lines += ["", "Any change to a bot or EA parameter still needs the owner's explicit approval of the exact value "
              "(see the trading skills). Paper and demo only.", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir", default=str(ROOT / "research" / "notes"))
    a = ap.parse_args()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    note = build()
    text = to_markdown(note)
    (out / f"{note['date']}.md").write_text(text)
    (out / "LATEST.md").write_text(text)
    slim = {k: v for k, v in note.items() if k != "zoo"}
    (out / "latest.json").write_text(json.dumps(slim, indent=1, default=str))
    print(text)


if __name__ == "__main__":
    main()
