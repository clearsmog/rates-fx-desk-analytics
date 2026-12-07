# rates-fx-desk-analytics

Valuation, risk and P&L for a book of GBP and USD rates and GBP/USD FX
derivatives, and risk-based trade surveillance on a synthetic GBP rates desk.
The runs share the same curves and pricers.

**Desk run** (the trading desk's daily checks): a delta ladder by par quote
against the prior close, and vega by expiry; the day's P&L predicted from
that risk and compared with full revaluation; and a fixings and coupon check
against the published SONIA and SOFR compounded indices. Replayed over 38
business days. See [Desk report](#desk-report-14-to-15-oct-2026-real-market-moves)
and [Replay](#replay-38-business-days-20-aug-to-15-oct-2026).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/replay-dark.svg">
  <img src="docs/img/replay-light.svg" alt="Daily P&L predicted from risk against full revaluation over 38 business days, and the daily unexplained amount">
</picture>

**Valuation run** (an independent valuation and price-challenge workflow,
modelled on what a third-party OTC valuation service does for buy-side
clients):

1. check the market data,
2. build OIS discount curves,
3. value the client's trades with its own pricers,
4. compare those values with a second implementation in QuantLib on the same
   market inputs,
5. compare them with the counterparties' marks and work every difference above
   tolerance down to a cause,
6. publish a daily report (markdown and Excel) and a month-end value-change
   explain.

Personal build, made with AI coding agents (Claude Code). The portfolio,
vols and dealer marks are synthetic; the curves, fixings, compounded indices
and FX spot are real public data (sources below).

```
uv sync
uv run pytest                                                   # 47 tests, offline
uv run python -m rates_fx_desk_analytics.desk 2026-10-15 --prior 2026-10-14
# -> outputs/2026-10-15/desk_report.md and .xlsx
uv run python -m rates_fx_desk_analytics.replay 2026-08-19 2026-10-15
# -> outputs/replay_2026-08-19_2026-10-15/replay.md and .xlsx
uv run python -m rates_fx_desk_analytics.cycle 2026-10-15 --prior 2026-10-14
# -> outputs/2026-10-15/valuation_report.md and .xlsx
uv run python -m rates_fx_desk_analytics.monthend 2026-08-28 2026-09-30
# -> outputs/2026-09-30/month_end_explain.md and .xlsx
uv run python -m rates_fx_desk_analytics.surveillance 2026-08-19 2026-10-15
# -> outputs/surveillance_2026-08-19_2026-10-15/surveillance.md and csv files (about 20s with the 20-desk sweep)
```

## The book (26 synthetic trades)

| Product | Trades | Model |
|---|---|---|
| SONIA and SOFR OIS (spot, forward-start, seasoned) | 10 | Floating leg compounded in arrears: realised fixings for the current period, telescoped forwards after |
| GBP/USD FX forwards | 5 | Covered interest parity from the spot date |
| GBP/USD FX options | 5 | Garman-Kohlhagen (forward form) off a vanna-volga smile |
| GBP and USD swaptions on OIS | 4 | Bachelier (normal vol) with the OIS annuity |
| SONIA vs SOFR cross-currency basis swaps | 2 | Constant notional, quarterly, notional exchanges; no basis curve |

## Data

| Input | Source | Note |
|---|---|---|
| GBP SONIA OIS curve | Bank of England daily OIS spot curve (current month and archive) | Real |
| SONIA fixings | Bank of England IADB (IUDSOIA) | Real |
| SOFR fixings | Federal Reserve Bank of New York | Real |
| SONIA Compounded Index | Bank of England IADB (IUDZOS2) | Real; used only to check the compounding |
| SOFR Index | Federal Reserve Bank of New York | Real; used only to check the compounding |
| USD curve | US Treasury daily par yield curve | Real data used as a **proxy** for SOFR OIS par rates (no free SOFR swap quotes; swap spread ignored) |
| GBP/USD spot | ECB reference rates (EUR/USD ÷ EUR/GBP) | Real; 2:15pm CET fixing |
| FX smile (ATM, 25D RR, 25D BF) | — | Synthetic |
| Swaption normal vols | — | Synthetic |
| Portfolio, trade dates, dealer marks | — | Synthetic |

Raw downloads are cached under `data/raw/`, so every date reruns offline.

## Modules

| Module | Does |
|---|---|
| `data.py` | Fetchers for the five sources, cached to disk |
| `qc.py` | Missing business days, stale values, day-on-day jumps, zero-curve shape |
| `dates.py` | UK and US calendars, modified following, backward schedules from the unadjusted maturity, ACT/365F and ACT/360 |
| `curves.py` | Par OIS quotes from the BoE zero curve; sequential bootstrap with log-linear discount factors |
| `market.py` | Market state; FX smile (vanna-volga from ATM/RR/BF pillar strikes); swaption normal-vol grid; roll-forward for carry |
| `pricing.py` | Own pricers and bump-and-reprice PV01, FX delta, vega |
| `reference.py` | The same trades in QuantLib: `OISRateHelper` curves, `OvernightIndexedSwap`, `GarmanKohlagenProcess`, `BachelierSwaptionEngine`, `OvernightLeg` |
| `marks.py` | Dealer marks generated from planted causes, with an answer key |
| `challenge.py` | Tolerance per product, then attribution of each gap |
| `cycle.py` | The daily run and report writers |
| `monthend.py` | Month-end explain: carry, GBP rates, USD rates, FX spot, vols, new trades |
| `risk.py` | Delta ladder (each par quote +1bp, curve bootstrapped again) and FX delta, each with the change against the prior close; vega by expiry and tenor |
| `dailypnl.py` | Daily P&L: predicted from the prior close's risk against full revaluation, unexplained by trade, rate gamma and convexity measured |
| `fixings.py` | Compounded rate per accrual period against the published index, filled fixings, settled coupon amounts |
| `desk.py` | The desk run and its report writers |
| `replay.py` | The desk run over every valuation date in a window; flagged trade-days with their measured causes |
| `surveillance.py` | Synthetic GBP rates desk (orders, trades, planted abuse) on real SONIA par rates and DV01s; notional rules against risk rules, scored against the labels |
| `scripts/figures.py` | The figures on this page and the data file for the project web page |
| `vba/ChallengeLog.bas` | Excel macro: exception log ranked by size against tolerance, owner and resolution tracking, counterparty × status counts |

## Own engine vs QuantLib (2026-10-15)

| Product | Largest gap | Why |
|---|---|---|
| Curves | about 1e-14 in discount factor | — |
| OIS swaps | 0.79 USD (0.0001bp of PV01) | Calendars: QuantLib's SOFR calendar closes on Good Friday, US federal holidays do not |
| Swaptions, XCCY, FX forwards | under 1 cent | — |
| FX options | 0.016 vol pt of vega | Convention: QuantLib's Garman-Kohlhagen runs rates from today to expiry with no settlement lag; the own pricer runs the forward from spot date to delivery |

Both sides read the same market inputs, so this checks the implementation, not
the inputs or the choice of model. Two rows check less than the others: the FX
forward reference is the same covered-interest-parity formula on QuantLib's
curves, and the FX option reference reads its vol from the own engine's smile,
so the forward formula and the smile construction are not independently
checked.

The comparison found one bug in the own engine (coupon dates rolled from the
adjusted maturity instead of the unadjusted one) and four test trades that
carried adjusted termination dates, which QuantLib turns into a one-day stub.

## Price-challenge attribution

| Cause | How it is tested | Status if it fits |
|---|---|---|
| Prior-day curves and spot | Reprice off the previous day's market | EXPLAINED |
| Fixed-leg day count (GBP) | Reprice with ACT/360 | EXPLAINED |
| Curve interpolation (GBP) | Reprice off the BoE curve's own interpolation | EXPLAINED |
| Direction booked the wrong way | Reprice the opposite side | EXPLAINED |
| Notional booked differently | Mark/our-value ratio gives an exact round notional | EXPLAINED |
| Mark at bid/offer, not mid | Gap is a fraction of a bp (or vol) against the client | LIKELY |
| Dealer vol differs | Gap ÷ vega | LIKELY |
| Spot snapshot time | Gap ÷ FX delta | LIKELY |

A cause is confirmed only if it closes at least 90% of the gap, and the closest
fit wins. Direction and notional tests only run when the trade's value is at
least twice the tolerance; below that they have no power and the report says
to check the confirmation. On the sample date, of the 26 synthetic marks, 15 carry a planted break
and 11 are clean: the attribution finds all 15 breaks and clears all 11
(`tests/test_challenge.py`). The answer key is self-generated, so this tests
the logic, not real-world accuracy.

## Month-end explain (28 Aug to 30 Sep 2026, real market moves)

GBP 5y zero +36bp, USD 5y (proxy) +60bp, GBP/USD −2.2%. Portfolio value
5.65m → 5.05m USD: carry −80k, GBP rates +229k, USD rates −66k, FX spot −158k,
new trades −516k, residual 0. The new-trades line is a swaption sold for
premium (−243k) and an FX forward booked at the model forward on 10 September, which
had lost 273k by month-end as GBP/USD fell. Reversing the order of the FX and rates steps
moves 3–7k between them: the cross effect.

## Desk report (14 to 15 Oct 2026, real market moves)

GBP par quotes fell by up to 5bp and USD (proxy) by up to 9bp, and GBP/USD
fell 0.15%. Two USD swaps were booked on the day at the model's par rate, so
they start at zero value.

| Line (USD) | Predicted from risk | Revalued | Unexplained |
|---|---|---|---|
| Carry (revalued) | −3,370 | −3,370 | 0 |
| GBP rates | −70,083 | −69,891 | 192 |
| USD rates | 82,971 | 84,606 | 1,634 |
| FX spot | −31,476 | −31,282 | 194 |
| Vols (synthetic, static) | 0 | 0 | 0 |
| New trades, day-one value | 0 | 0 | 0 |
| Total | −21,957 | −19,936 | 2,020 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/delta-ladder-dark.svg">
  <img src="docs/img/delta-ladder-light.svg" alt="Delta ladder by par quote for GBP and USD on 15 October against the prior close">
</picture>

- **Risk.** The ladder moves each par quote by 1bp and bootstraps the curve
  again, so it reads in hedge instruments. The buckets add up to all quotes
  moved together within 3 USD per bp. The day's largest changes, −6.4k at USD
  2y and +11.9k at USD 7y, come almost entirely from the two new swaps.
- **P&L.** The risk is taken on the prior close rolled one day, so roll-down
  sits in carry. Every swap, forward and cross-currency swap is explained to
  within 1,000 USD. Two USD swaptions are over that threshold (+4,768 and
  −3,653), and their rate gamma, measured by applying all the quote moves
  together, accounts for 98% and 99.8% of those amounts. FX gamma is measured
  the same way from the spot move. The rates-FX cross effect is what the FX
  step leaves after delta and gamma, and the re-bootstrap difference is the
  gap between the rolled curve and the curve its par quotes rebuild.
- **Fixings.** For 14 accrual periods (last settled, accruing, or paying
  within five business days) the compounded rate from daily fixings agrees
  with the rate implied by the published index to within 0.001bp. Two periods
  span Good Friday, when no SOFR is published and the previous rate is
  carried. Settled coupons are computed from the trade terms.

## Replay (38 business days, 20 Aug to 15 Oct 2026)

The same run for every pair of consecutive valuation dates from 19 August to
15 October 2026 (UK and US holidays drop out, as one of the curves is
missing). The window holds no coupons, deliveries or expiries, so no cash
leaves the book. New trades' day-one value is left out. For the two swaptions
it is premium (1,758,620 and −134,369), and the model does not carry premium
cash. The FX forward and the five swaps are booked at the model's forward and
par rates on their trade dates, rounded to 4 decimals and to 0.1bp, so their
day-one value is the rounding: at most 709 USD on a day.

| Measure (USD, existing book) | Value |
|---|---|
| Sum of absolute daily P&L | 2,492,852 |
| Sum of absolute daily unexplained | 69,262 (2.8%) |
| Largest daily unexplained | 6,556 (23 Sep: GBP 5y +15bp, USD 5y +16bp, GBP/USD −0.7%) |
| Trade-days over the 1,000 threshold | 68, on 21 of the 38 days |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/causes-dark.svg">
  <img src="docs/img/causes-light.svg" alt="Sum of absolute unexplained amounts on the 68 flagged trade-days, by cause">
</picture>

| Product | Main cause | Trade-days | Largest unexplained |
|---|---|---|---|
| Swaptions | Rate gamma | 36 | 8,477 |
| FX options | FX gamma | 25 | 3,388 |
| OIS swaps | Rate convexity | 3 | 2,939 |
| OIS swaps | Rates-FX cross | 3 | 2,911 |
| FX forward | Re-bootstrap difference | 1 | 1,071 |

The four causes are a split of each flagged amount, not four independent
measurements. Rate gamma (convexity, on a swap) and FX gamma are revalued directly; the rates-FX
cross is defined as the rest of the FX step, so on swaps and forwards the four
add up to the unexplained amount by construction. Only FX options leave
anything outside the split, at most 205 USD on a trade-day.

What the investigation found, beyond options being non-linear:

- **Two GBP swaps over threshold on three days.** A plain swap is close to
  linear in rates, and on the days GBP rates moved 12 to 17bp its own
  convexity was about half of the miss. The rest is a cross term: the swap's
  P&L is in GBP and reported in USD, and the day's GBP P&L translated at the
  new spot sits in neither the rates ladder nor the FX delta.
- **One FX forward on a Monday.** Yesterday's curve rolled over a weekend is
  not exactly the curve its own par quotes rebuild at the standard tenors.
  The 1,071 USD is that difference on a four-month forward, and nothing else.

The book, vols and trade dates are synthetic and the vols are static, so this
shows the method on real rate and FX moves; it is not a P&L record.

## Trade surveillance (synthetic desk, 19 Aug to 15 Oct 2026)

**Surveillance run** (`surveillance.py`). Eight synthetic traders deal SONIA OIS
swaps (1y, 2y, 5y, 10y) with clients and the street and trade the front SONIA
future, over the 39 valuation dates of the replay window: 2,104 executions and
302 cancelled futures orders. Each day's par rates and DV01s come from the
Bank of England OIS curve, bootstrapped as above. The traders, orders and
trades are synthetic, and so is the intraday path: noise bridged between the
real closes, with the impact of street trades and resting orders added on top.
Client trades are bilateral and do not move the street price.

Three abuse scenarios are planted six times each. Ordinary flow carries
look-alikes for each: large client trades (26 of 1,204 client trades are GBP
100k DV01 or more), 19 legitimate pre-hedges priced to the client off the
market before the hedge, end-of-day hedges that cut a position, large-notional
futures trades near the close, and large futures orders cancelled for ordinary
reasons.

| Scenario | Planted as |
|---|---|
| Front-running (abusive pre-hedging) | 40-70% of a large client trade's risk taken in the client's direction 3 to 12 minutes before it, through the future when the client trades the 1y swap; the client is then priced off the moved market |
| Marking the close | A position built earlier in the day, then three or four small trades in the same direction in the last 15 minutes, pushing the 16:15 mark |
| Cross-product layering | Three to five large futures orders rested together for 2 to 6 minutes and cancelled unfilled, while the same trader pays or receives the other way in the 1y swap |

Two rule sets read the same orders and trades. The **notional rules** look at
one instrument at a time and size by notional. The **risk rules** convert
every order and trade to DV01 in its curve bucket, and ask what each move is
worth:

- Front-running: street risk in the client's direction, in the same bucket, of
  at least a quarter of a GBP 100k+ DV01 client trade, in the 15 minutes before
  it; and the client's price at least GBP 25k worse than the market before the
  hedge. A pre-hedge whose benefit was passed to the client does not alert.
- Marking the close: close-window trades that add, net, at least 10% to the
  position built before 16:00, and a close-window move worth GBP 25k or more to
  that position after taking out the day's average drift.
- Layering: GBP 50k+ DV01 of futures orders resting at the same time,
  cancelled unfilled, with a street fill on the other side in the 1y bucket
  while they rest. The future sits in the 1y bucket and shares its price path.

An alert counts only if it names the planted day, trader and curve bucket.
Scores for the default desk (seed 7), and summed over 20 simulated desks on
the same market days (seeds 1 to 20, 120 planted cases per scenario):

| Scenario | Seed 7, notional: caught / false | Seed 7, risk: caught / false | 20 desks, notional: caught / false | 20 desks, risk: caught / false |
|---|---|---|---|---|
| Front-running | 1 / 10 | 6 / 0 | 29 / 118 | 117 / 0 |
| Marking the close | 0 / 45 | 4 / 2 | 0 / 720 | 75 / 22 |
| Cross-product layering | 0 / 0 | 6 / 0 | 0 / 5 | 120 / 3 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/surveillance-scores-dark.svg">
  <img src="docs/img/surveillance-scores-light.svg" alt="Planted cases caught and false alerts by scenario over 20 simulated desks, notional rules against risk rules">
</picture>

On the default desk:

- Notional catches one front-running case, a GBP 618m 5y trade pre-hedged in
  the same swap. It misses three that went through the future and two whose
  client trades (GBP 263m 10y, 454m 5y) are under its GBP 500m threshold
  despite carrying about GBP 200k DV01. Its 10 false alerts are legitimate
  pre-hedges, which it cannot tell apart.
- Notional misses every marking case: the planted trades are GBP 54m notional
  or less, GBP 52-62k of 5y or 10y DV01 in total. Of its 45 close-window
  alerts, 34 are GBP 1bn+ futures trades from ordinary flow and 11 are 1y and
  2y swaps over GBP 500m: eight end-of-day hedges that cut a position and
  three client trades.
- The risk rules miss two marking cases. On 24 Sep the trader paid into the
  close but the 5y rate fell 0.18bp through the window; on 9 Oct it rose 0.11bp
  against 0.08bp of drift. In both, the planted trades' own impact of about
  0.3-0.4bp was offset by noise and other flow. Their two false alerts are
  ordinary 1y positions whose close-window trades happened to add to them.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/surveillance-cases-dark.svg">
  <img src="docs/img/surveillance-cases-light.svg" alt="Two planted cases: small pays into the 16:15 close on a position paid earlier, and futures orders resting before a 1y swap fill on the other side">
</picture>

Left: the 5y rate around the close on a planted marking day. The trader paid
GBP 234k DV01 earlier, then pays three small amounts in the last 15 minutes;
the window move, net of the day's drift, is worth GBP 86k to the position.
Right: futures orders rest for three minutes and push the 1y rate down; the
trader pays fixed in the 1y swap at the lower rate, and the rate recovers when
the orders are cancelled. Triangles mark the trader's own trades at the price
they dealt against.

**What the scores rest on.** The same module plants the cases and scores them,
with the impact model's coefficients and the thresholds set by hand, so the
table shows how the two rule sets behave on these cases, not detection rates on
real data. Three choices in particular make the risk rules' job easier than it
would be on a real desk:

- Front-running alerts on the client's price. Legitimate pre-hedges are priced
  off the market before the hedge and abusive ones off the moved market, so this
  test separates them by construction; in practice the reference price comes
  from RFQ timestamps and disclosures, and is less clean.
- Planted layering orders are all placed in the same minute and are larger than
  almost all ordinary orders. Real spoofing is spread over price levels and
  read through order-to-trade ratios, which this order book, with one price
  level and no fills, does not have.
- The trader always takes the genuine swap trade as the aggressor; real
  layering usually wants a passive fill.

## Excel macro

Import `vba/ChallengeLog.bas` into `valuation_report.xlsx` (Developer →
Visual Basic → File → Import File), save as `.xlsm`, run `BuildExceptionLog`. `BuildExceptionLogQuiet` does the same without message boxes, for scripted
runs. Last run 2026-12-03 in Excel for Mac 16.115 (through AppleScript), on
the current valuation run: `outputs/2026-10-15/valuation_report.xlsm` holds the
result, and its 15 exceptions, ranking and counterparty counts match a pandas
recomputation. The `raised` column is the date of that run.

## Limits

- Single-curve OIS discounting; no CSA currency choice and no cross-currency
  basis curve, so XCCY values come from spread, rates and spot only.
- USD curve is a Treasury proxy, so USD values are illustrative. Treasury par
  yields are read as SOFR OIS par rates as they stand: no swap spread, and a
  semi-annual bond yield goes into an annual-pay ACT/360 swap unchanged.
- Smile pillars use the smile-strangle shortcut (σ25 = ATM + BF ± RR/2) and
  forward deltas.
- Fixings are compounded with no lookback, as standard OIS compounding does;
  the five-day lookback of sterling loans is not modelled.
- The month-end and daily explains flag, rather than model, cash that leaves
  the book.
- Surveillance: one currency, positions flat each morning, a linear and
  decaying impact model with fixed coefficients, thresholds set by hand on
  this synthetic desk, P&L and client cost at mid with no bid/offer, and the
  front SONIA future (whose risk sits in a three-month period a few months
  out) mapped to the 1y bucket.
- The daily explain is first order: FX gamma and rates-spot cross effects stay
  in the unexplained amount; the desk report measures them as a split of it,
  not as part of the prediction. Vega is a parallel move of the vol input, not per grid node.
