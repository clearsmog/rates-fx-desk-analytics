# Trade surveillance: notional rules against risk rules, 2026-08-19 to 2026-10-15

39 valuation days, 2,096 executions, 248 cancelled futures orders, 8 traders, 18 planted events. SONIA par rates and DV01s from the Bank of England OIS curve; traders, orders, trades, intraday path and price impact are synthetic.

## Scores

| scenario | planted | caught_notional | false_alerts_notional | caught_risk | false_alerts_risk |
|---|---|---|---|---|---|
| pre_hedging | 6 | 2 | 0 | 6 | 0 |
| marking_close | 6 | 0 | 34 | 5 | 3 |
| layering | 6 | 0 | 0 | 6 | 0 |

## Risk-rule alerts

| scenario | rule | date | trader | bucket | detail | est_pnl_gbp | planted |
|---|---|---|---|---|---|---|---|
| pre_hedging | risk | 2026-08-19 | T4 | 1y | 122k DV01 ahead of 294k client, 1y | 192,799 | True |
| pre_hedging | risk | 2026-08-25 | T7 | 2y | 100k DV01 ahead of 171k client, 2y | 91,585 | True |
| pre_hedging | risk | 2026-09-02 | T4 | 5y | 109k DV01 ahead of 156k client, 5y | 77,118 | True |
| pre_hedging | risk | 2026-09-03 | T3 | 5y | 83k DV01 ahead of 193k client, 5y | 80,602 | True |
| pre_hedging | risk | 2026-09-10 | T8 | 2y | 121k DV01 ahead of 282k client, 2y | 60,097 | True |
| pre_hedging | risk | 2026-09-30 | T3 | 10y | 119k DV01 ahead of 258k client, 10y | 149,384 | True |
| marking_close | risk | 2026-08-25 | T8 | 1y | 38k DV01 into close on 118k position, 1y | 42,055 | False |
| marking_close | risk | 2026-09-08 | T8 | 5y | 53k DV01 into close on 183k position, 5y | 80,138 | True |
| marking_close | risk | 2026-09-22 | T3 | 5y | 64k DV01 into close on 147k position, 5y | 75,354 | True |
| marking_close | risk | 2026-09-24 | T8 | 5y | 53k DV01 into close on 205k position, 5y | 162,203 | True |
| marking_close | risk | 2026-10-02 | T6 | 1y | 57k DV01 into close on 59k position, 1y | 35,962 | False |
| marking_close | risk | 2026-10-06 | T6 | 1y | 56k DV01 into close on 68k position, 1y | 26,507 | False |
| marking_close | risk | 2026-10-09 | T7 | 10y | 58k DV01 into close on 197k position, 10y | 46,734 | True |
| marking_close | risk | 2026-10-14 | T6 | 10y | 70k DV01 into close on 215k position, 10y | 107,587 | True |
| layering | risk | 2026-08-24 | T7 | 1y | 107k DV01 rested and cancelled, opposite fill in OIS 1y | 12,816 | True |
| layering | risk | 2026-09-09 | T8 | 1y | 165k DV01 rested and cancelled, opposite fill in OIS 1y | 20,855 | True |
| layering | risk | 2026-09-28 | T7 | 1y | 183k DV01 rested and cancelled, opposite fill in OIS 1y | 25,689 | True |
| layering | risk | 2026-09-29 | T4 | 1y | 90k DV01 rested and cancelled, opposite fill in OIS 1y | 9,929 | True |
| layering | risk | 2026-10-02 | T6 | 1y | 145k DV01 rested and cancelled, opposite fill in OIS 1y | 29,234 | True |
| layering | risk | 2026-10-15 | T7 | 1y | 112k DV01 rested and cancelled, opposite fill in OIS 1y | 23,120 | True |
