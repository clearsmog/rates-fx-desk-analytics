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
uv run pytest                                                   # 45 tests, offline
uv run python -m rates_fx_desk_analytics.desk 2026-10-15 --prior 2026-10-14
# -> outputs/2026-10-15/desk_report.md and .xlsx
uv run python -m rates_fx_desk_analytics.replay 2026-08-19 2026-10-15
# -> outputs/replay_2026-08-19_2026-10-15/replay.md and .xlsx
uv run python -m rates_fx_desk_analytics.cycle 2026-10-15 --prior 2026-10-14
# -> outputs/2026-10-15/valuation_report.md and .xlsx
uv run python -m rates_fx_desk_analytics.monthend 2026-08-28 2026-09-30
# -> outputs/2026-09-30/month_end_explain.md and .xlsx
uv run python -m rates_fx_desk_analytics.surveillance 2026-08-19 2026-10-15
# -> outputs/surveillance_2026-08-19_2026-10-15/surveillance.md and csv files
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
future, over 39 valuation days: 2,096 executions and 248 cancelled futures
orders. Each day's par rates and DV01s come from the Bank of England OIS curve,
bootstrapped as above. The intraday path between the real closes, the price
impact of trades and resting orders, the orders and the trades are synthetic.

Three abuse scenarios are planted six times each, among ordinary flow that
includes look-alikes: end-of-day hedges, large-notional futures trades in the
close window, and ordinary cancelled orders.

| Scenario | Planted as |
|---|---|
| Pre-hedging | Same-direction risk taken 3 to 12 minutes before a large client trade, through the future when the client trades the 1y swap |
| Marking the close | A position built earlier in the day, then small trades in the last 15 minutes in the same direction, pushing the 16:15 mark |
| Cross-product layering | Large futures orders rested 2 to 6 minutes and cancelled unfilled, while the same trader takes the other side in the 1y swap |

Two rule sets read the same orders and trades. The **notional rules** look at
one instrument at a time and size by notional. The **risk rules** convert
every order and trade to DV01 in its curve bucket (the future sits in the 1y
bucket), and size by DV01 and by what the move is worth to the trader's
position.

| Scenario | Planted | Notional rules: caught | false alerts | Risk rules: caught | false alerts |
|---|---|---|---|---|---|
| Pre-hedging | 6 | 2 | 0 | 6 | 0 |
| Marking the close | 6 | 0 | 34 | 5 | 3 |
| Cross-product layering | 6 | 0 | 0 | 6 | 0 |

An alert counts only if it names the planted day, trader and curve bucket.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/surveillance-scores-dark.svg">
  <img src="docs/img/surveillance-scores-light.svg" alt="Planted cases caught and false alerts by scenario, notional rules against risk rules">
</picture>


- Notional misses the marking trades: each is GBP 53m notional or less, yet
  together they carry GBP 40-80k of 5y or 10y DV01. Of its 34 close-window
  alerts, 32 are GBP 1bn+ futures trades from ordinary flow, each carrying
  GBP 25-75k of DV01 at the short end.
- Notional finds pre-hedging only where the pre-trade is in the same
  instrument, and never sees layering across the future and the swap.
- The risk rules ignore close-window trades that cut a position. Their three
  false alerts are large futures trades into the close that happened to add to
  a 1y position. The one miss is a day on which the market fell through the
  close window, so the planted trades did not lift the mark enough to cross
  the GBP 25k threshold.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/surveillance-cases-dark.svg">
  <img src="docs/img/surveillance-cases-light.svg" alt="Two planted cases: small receives into the 16:15 close on a position received earlier, and futures orders resting before a 1y swap fill on the other side">
</picture>

Left: the 5y rate around the close on a day with a planted marking case. The
trader received earlier in the day, then receives three more small amounts in
the last 15 minutes; the fall in the rate through the window is what the
position earns at the mark. Right: futures orders rest for four minutes and
push the 1y rate down; the trader pays fixed in the 1y swap against the lower
rate, and the rate recovers when the orders are cancelled.

The scenarios and their impact are planted by the same module that scores
them. The table shows how the two rule sets behave on these cases, not
detection rates on real data.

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
  decaying impact model with fixed coefficients, and thresholds set by hand on
  this synthetic desk.
- The daily explain is first order: FX gamma and rates-spot cross effects stay
  in unexplained. Vega is a parallel move of the vol input, not per grid node.
