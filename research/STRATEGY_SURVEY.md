# What the top MT5 gold EAs and copy-trade signals actually do (survey, 2026-12-19)

Question asked: *find more strategies from copy-trade websites and other websites for the best
EA on MT5 (gold).* This note records what the public pages disclose, how far the claims can be
trusted, and what happened when the strategy families were run as fixed rules on this repo's
own data (`research/strategy_zoo.py`, results in `research/backtests/2026-12-19/strategy_zoo.md`).
Everything below is a description of the past or of a vendor's text, not a forecast.

## 1. How the rankings work (and why they are weak evidence)

* **MQL5 Signals ranking.** The default list (`mql5.com/en/signals/mt5/list`) is sorted by a
  site "rating" whose formula is not public; the list is not sorted by growth, drawdown or
  subscribers. The rating is rebuilt every hour or two and a new signal may take about five weeks
  to appear ([forum thread](https://www.mql5.com/en/forum/410246/page3), 2017, still the only
  explanation available). Page 1 on 2026-12-19 mixed gold, forex and crypto accounts; growth
  figures ranged from 346 % to 25,496 % with max drawdowns of 12–53 %.
* **Growth % is relative to the initial deposit, not to the money at risk.** "GoldWave signal"
  shows +907 % growth, but the initial deposit was 50 USD, 2,000 USD was later deposited and
  withdrawn, and the lot stayed at 0.01; a reviewer worked out the real return at a few percent
  a month ([signal 2339082](https://www.mql5.com/en/signals/2339082)). The same page carries
  repeated site warnings ("Too much growth in the last month indicates a high risk", "No trading
  activity … for the last 6 days") and reviews reporting −1,643 USD in a first month.
* **Verified ≠ representative.** Myfxbook / MQL5 verification only confirms the trades happened on
  that account. A study of 164 Market EAs with linked live signals found the printed profit
  factors accurate, but 23 % of the accounts averaged down or ran a grid and another 18 % had the
  "pennies before a steamroller" shape (many small wins, rare huge losses)
  ([blog 783897](https://www.mql5.com/en/blogs/post/783897)).
* **Front-page economics.** Of the 70 EAs on the MQL5 "Popular" page on 2026-10-02, 46 traded
  XAUUSD, the median price was 399 USD, 29 were rated 5.0 but 23 of those had ≤ 10 reviews, 26 %
  said "no grid / no martingale" and 7 % openly described a grid
  ([blog 776753](https://www.mql5.com/en/blogs/post/776753)).

## 2. What the products disclose

| Product / signal | Disclosed rules | Claims | Checkable? |
|---|---|---|---|
| **The Gold Space** (249 USD, rating 5 from 25) [page](https://www.mql5.com/en/market/product/179831) | Swing breakout: buy stop above confirmed swing highs, sell stop below swing lows, 12 sub-strategies on M30–W1; fixed SL 250 pts / TP 4,000 pts; trailing; "No martingale, no grid and no averaging"; up to 4 positions per side per level; news filter; spread ≤ 60 pts | No numbers on the page; live signal linked | Rules partly; levels are "confirmed swings", not defined |
| **The Gold Reaper** (949 USD) [vendor page](https://www.forexeasolutions.com/expert-advisors/gold-reaper) | H1 only; "several breakout strategies side by side, each watching support and resistance over a different lookback window"; hard SL every trade, trailing TP; "no grid, no martingale and no averaging down" | Live, vendor-quoted: +312 % total, +10.6 %/month avg, 15.2 % max DD; dates not given | Family only (multi-lookback breakout) |
| **Institutional XAUUSD** (99 USD, 4.4 from 11) [page](https://www.mql5.com/en/market/product/178602) | H1; "seasonal time filter and a trend direction module", breakout patterns; fixed SL/TP not disclosed (a reviewer reports TP ≈ 30 pips vs SL ≈ 620 pips); default risk ladder sizes 0.03 lot per 150 USD, "full SL loss ≈ 50 %" | No numbers; "low drawdown profile" | No; the review of one stop wiping weeks of gains is the steamroller shape |
| **Gold Digger MT5 5 Years Tested** (99 USD, no reviews) [page](https://www.mql5.com/en/market/product/165322) | H1, "structured strategy with a static trailing stop" | "5 years proven" backtest, no figures | No |
| **Gold Pivot Trend Follower** [launch post](https://www.mql5.com/en/blogs/post/773562) | M1; pivot-level breakout + MA trend filter + stochastic gate; one position; hard SL; 1 % risk | Backtest 2022–2025 real ticks: PF 1.30, ≈ +5.1 %/yr, max DD 6.4 %, 86.8 % wins over 1,022 trades; "loses in 2018–2021" | Family only (needs M1 data) |
| **XAUUSD BreakOut Low Drawdown** signal (MT4) [signal 2402950](https://www.mql5.com/en/signals/2402950) | Momentum scalps, avg hold 1 minute, SL every trade, "zero grid/martingale" | Live: +72 % on 300 EUR, PF 1.33, 733 trades, max balance DD 17.2 %, 80 % of growth in 10 days | Not with H1 data |
| **GoldWave signal** [signal 2339082](https://www.mql5.com/en/signals/2339082) | "multi-layer momentum and volatility", avg hold 2 h, fixed 0.01 lot | Live: 907 % on a 50 USD base (see §1), PF 5.15, 95.7 % wins, avg loss 4.3× avg win | No rules |
| EAs that were in earlier search results but are gone: *EA Super Trend XAUUSD* (product withdrawn), two product IDs now redirect to the catalogue | — | — | — |

Two MQL5 blog posts are the only sources that publish a complete, reproducible rule set together
with an honestly labelled backtest:

* **London Breakout on Gold** ([blog 777540](https://www.mql5.com/en/blogs/post/777540), Oct 2026):
  Asian range 03:00–08:00 server time; buy/sell stops at the range edges from 08:00; SL on the
  other side capped at 0.6 % of price; TP 2.5 R; break-even at 1.5 R; flat at 21:00; one trade a
  day; skip days whose range is < 0.30 % or > 1.60 % of price; 1 % risk. Author's MT5 real-tick
  backtest Jan 2023–Sep 2026: PF 1.38, max equity DD 17.3 %, 715 trades, ≈ 49 % winners; settings
  chosen on 2023–2025, unseen 2026 PF 1.61 over 157 trades. The author says it is "now forward
  testing on a demo" and sells the EA.
* **Asian box + H1 EMA100 filter + ATR sizing** ([blog 784155](https://www.mql5.com/en/blogs/post/784155),
  Dec 2026): M30 box, width 0.6–3.0 × H1 ATR(14), enter when a bar closes 0.05 ATR beyond the
  box before midday GMT, long only above the H1 EMA100 / short only below, SL 2 ATR, TP 3 ATR,
  break-even at 1 ATR, trail 1 ATR from 1.5 ATR, flat 23:00, stop at 3 % daily loss. Author's
  2-year backtest: 277 trades, 71.5 % winners, PF 1.47 (fixed 0.01 lot, so the DD figure is not
  meaningful). Sells the EA.

Other reads worth the time: a vendor's own warnings that most gold EAs only show post-2022
backtests and that tight-stop breakouts and thin-TP scalps are the first casualties of whipsaw
([blog 774959](https://www.mql5.com/en/blogs/post/774959),
[blog 774275](https://www.mql5.com/en/blogs/post/774275)); the Donchian/turtle write-ups
([Quantified Strategies](https://quantifiedstrategies.substack.com/p/donchian-breakout-strategy),
[PineForge XAUUSD Donchian](https://getpineforge.com/strategies/xauusd-donchian-breakout));
grid "drawdown control" articles that describe how grids lose
([forextradingtools.eu](https://forextradingtools.eu/en/blog/gold-martingale-ea-drawdown-control)).

## 3. Strategy families seen, and how they did on our data

`research/strategy_zoo.py` runs each family with the parameters named in the sources, nothing
tuned, on `research/data/` (gold H1 2022-01 → 2026-10, Dukascopy bid; crypto 4h 2021-01 →
2026-10), with the main study's in-sample / out-of-sample split and one fee per side (gold
0.02 %, crypto 0.26 %). Daily rules use 100 % of equity when in the market; session rules risk
1 % per trade with a 1× notional cap. Full tables: `research/backtests/2026-12-19/strategy_zoo.md`.

| Family (as sold) | Rule tested | XAUUSD full 2022–26: return / max DD / trades / PF | XAUUSD out-of-sample 2025-05 → 2026-10 | Verdict on our data |
|---|---|---|---|---|
| Daily trend (current bots) | close > SMA200 and > 90 days ago | +132.4 % / 20.1 % / 8 / 21.5 | +32.4 % / 20.1 % / 3 / 74.6 | Best risk-adjusted line, few trades (!) |
| Golden cross | SMA50 > SMA200 | +89.6 % / 27.2 % / 2 / 82.7 | +22.3 % / 27.2 % / 1 | Same idea, slower; 2 trades is not evidence |
| Donchian / turtle | 20-day break in, 10-day break out, long+short | +37.1 % / 19.6 % / 34 / 1.79 | +28.7 % / 14.7 % / 8 / 3.25 | Positive every window but far below trend/B&H |
| Donchian long-only | same, no shorts | +53.9 % / 15.4 % / 19 / 3.11 | +16.9 % / 15.4 % / 5 / 2.34 | Positive in every window, 15 % drawdown |
| Donchian 55/20 | classic turtle long+short | +55.8 % / 27.0 % / 14 / 2.42 | +21.2 % / 27.0 % / 4 / 1.96 | Positive, few trades |
| SuperTrend (10, 3) long/flat | ATR line flips | +70.4 % / 15.2 % / 16 / 4.16 | +34.8 % / 14.5 % / 3 / inf | Positive; collapses when shorts are added (−15.6 % in-sample) |
| Bollinger mean reversion + trend filter | buy close < lower band while > SMA200, exit at the mean | +14.0 % / 9.0 % / 12 / 3.40 | +2.0 % / 9.0 % / 4 / 1.58 | Small, rarely in the market (9 %) |
| **Asian-range breakout** (the most common gold-EA family) | 00–07 UTC range, break 07–12, stop other side, 1.5 R, flat 20:00 | **−4.8 % / 25.7 % / 1,023 / 1.06** | −0.8 % / 16.1 % / 274 / 1.05 | Loses after fees; 1.0 R and 2.0 R targets and a 07–10 "London" range all lose too |
| Asian-range breakout + H1 EMA100 filter | same, trade with the EMA only | +8.5 % / 17.9 % / 742 / 1.13 | +4.5 % / 9.8 % / 196 / 1.14 | Only session variant positive in every window; +1.9 %/yr is not worth 742 trades |
| Published London Breakout (blog 777540) | as published, server time → UTC | −4.8 % / 19.9 % / 966 / 1.06 | −11.0 % / 19.9 % / 331 / 0.95 | Author's PF 1.38 not reproduced on H1 bid data with 0.02 % per side; the edge, if any, lives inside the hour bar |
| Published Asian box + EMA100 + ATR (blog 784155) | as published, M30 → H1 | −6.6 % / 15.3 % / 450 / 1.02 | +5.5 % / 3.6 % / 99 / 1.39 | Author's 71 % win rate becomes 35 % on H1; not reproduced |
| Grid / martingale / averaging (GoldGrid, Golden Nuggets, many top-rated signals) | not tested | — | — | Not a candidate: unbounded loss per position; the skills forbid it |
| M1 scalping / pivot breakout (Gold Pivot Trend Follower, BreakOut Low Drawdown signal) | not testable on H1 data | — | — | Needs tick or M1 data and a real spread model; outside the repo's data |

Crypto (BTC/ETH/SOL daily, same rules): SuperTrend long/flat beats buy-and-hold on SOL in-sample
with two thirds of its drawdown, every daily rule except the current one loses out of sample on
BTC, and SuperTrend long/flat on ETH is the one line that
is positive in every window (+249 % full, +67 % out-of-sample, 46 % max DD) but with 25 trades
in total. Nothing in the zoo beats the current SMA200 + momentum rule on risk-adjusted terms
across all three coins. Tables in `strategy_zoo.md`.

## 4. Conclusions

1. **The marketing and the mechanics are different things.** The best-selling gold EAs describe
   themselves as breakout systems with fixed stops; their pages publish no rules precise enough
   to test, and where numbers exist they are either growth-on-a-tiny-deposit or vendor-quoted.
   The two posts that do publish complete rules show PF 1.38–1.47 on the author's own tester
   and PF 1.02–1.06 on our H1 bid data.
2. **On our data the intraday session family does not pay for its trading.** A thousand trades
   a year at PF ≈ 1.05 is a fee-and-spread business; with a realistic spread it is a loss. The
   EMA-filtered variant is the only one that survives and it earns ≈ 2 % a year.
3. **The slow daily rules keep winning.** Trend (SMA200 + momentum), Donchian long-only and
   SuperTrend long/flat are positive in every gold window with 15–20 % drawdowns; they trade
   8–34 times in five years, so none of them has statistical weight yet, including the rule the
   bots run today.
4. **Nothing here changes the bots.** The current daily rule stays. Worth a second study (not a
   config change): Donchian 20/10 long-only or SuperTrend long/flat as a *diversifying* second
   rule on gold, since they enter and exit at different times than SMA200 and had lower
   drawdowns. That needs the walk-forward step from `IMPROVEMENT_PLAN.md` §4 first.
5. **What a copy-trade subscriber should check before paying:** initial deposit vs deposits
   and withdrawals, lot size over time, average loss vs average win, maximum simultaneous
   positions, and whether the account has any history before the current gold uptrend.

## Sources

MQL5 Market: [179831 The Gold Space](https://www.mql5.com/en/market/product/179831),
[178602 Institutional XAUUSD](https://www.mql5.com/en/market/product/178602),
[165322 Gold Digger MT5](https://www.mql5.com/en/market/product/165322),
[195876 EA Super Trend XAUUSD (withdrawn)](https://www.mql5.com/en/market/product/195876).
MQL5 Signals: [list](https://www.mql5.com/en/signals/mt5/list),
[2402950](https://www.mql5.com/en/signals/2402950), [2339082](https://www.mql5.com/en/signals/2339082)
(2335084 and 2361748 were deleted by 2026-12-19).
MQL5 blogs: [777540](https://www.mql5.com/en/blogs/post/777540), [784155](https://www.mql5.com/en/blogs/post/784155),
[774959](https://www.mql5.com/en/blogs/post/774959), [773562](https://www.mql5.com/en/blogs/post/773562),
[774275](https://www.mql5.com/en/blogs/post/774275), [773542](https://www.mql5.com/en/blogs/post/773542),
[776753](https://www.mql5.com/en/blogs/post/776753), [783897](https://www.mql5.com/en/blogs/post/783897);
[forum 410246](https://www.mql5.com/en/forum/410246/page3).
Vendors / others: [Gold Reaper](https://www.forexeasolutions.com/expert-advisors/gold-reaper),
[MetaTrader signal monitoring help](https://www.metatrader5.com/en/terminal/help/signals/signal_monitoring),
[Quantified Strategies Donchian](https://quantifiedstrategies.substack.com/p/donchian-breakout-strategy),
[PineForge XAUUSD Donchian](https://getpineforge.com/strategies/xauusd-donchian-breakout),
[forextradingtools.eu grid drawdown](https://forextradingtools.eu/en/blog/gold-martingale-ea-drawdown-control),
[hw.online gold EA FAQ](https://hw.online/faq/gold-trading-ea-mt5/).
Pages were read on 2026-12-19; vendor pages change often.
