# Trade surveillance: notional rules against risk rules, 2026-08-19 to 2026-10-15

39 valuation days, 2,104 executions, 302 cancelled futures orders, 8 traders, 18 planted events. SONIA par rates and DV01s from the Bank of England OIS curve; traders, orders, trades, intraday path and price impact are synthetic.

## Scores

| scenario | planted | caught_notional | false_alerts_notional | caught_risk | false_alerts_risk |
|---|---|---|---|---|---|
| front_running | 6 | 1 | 10 | 6 | 0 |
| marking_close | 6 | 0 | 45 | 4 | 2 |
| layering | 6 | 0 | 0 | 6 | 0 |

## Risk-rule alerts

| scenario | rule | date | trader | bucket | detail | est_pnl_gbp | planted |
|---|---|---|---|---|---|---|---|
| front_running | risk | 2026-08-19 | T3 | 1y | 85k DV01 ahead of 199k client, 1y; client priced 0.61bp worse | 120,833 | True |
| front_running | risk | 2026-08-25 | T4 | 5y | 117k DV01 ahead of 201k client, 5y; client priced 0.46bp worse | 91,933 | True |
| front_running | risk | 2026-09-02 | T6 | 1y | 128k DV01 ahead of 201k client, 1y; client priced 0.75bp worse | 151,356 | True |
| front_running | risk | 2026-09-03 | T6 | 10y | 112k DV01 ahead of 208k client, 10y; client priced 0.58bp worse | 120,365 | True |
| front_running | risk | 2026-09-10 | T7 | 1y | 144k DV01 ahead of 208k client, 1y; client priced 1.02bp worse | 211,230 | True |
| front_running | risk | 2026-09-30 | T7 | 5y | 140k DV01 ahead of 269k client, 5y; client priced 0.90bp worse | 242,953 | True |
| marking_close | risk | 2026-09-08 | T5 | 10y | 58k DV01 into close on 144k payer position, 10y; window +0.51bp, drift +0.15bp | 51,296 | True |
| marking_close | risk | 2026-09-14 | T6 | 1y | 26k DV01 into close on 91k receiver position, 1y; window -0.52bp, drift +0.09bp | 56,062 | False |
| marking_close | risk | 2026-09-17 | T2 | 5y | 62k DV01 into close on 173k receiver position, 5y; window -0.39bp, drift -0.01bp | 65,994 | True |
| marking_close | risk | 2026-09-22 | T4 | 10y | 52k DV01 into close on 182k receiver position, 10y; window -0.19bp, drift +0.10bp | 52,044 | True |
| marking_close | risk | 2026-09-30 | T6 | 1y | 132k DV01 into close on 43k payer position, 1y; window +0.65bp, drift -0.02bp | 29,088 | False |
| marking_close | risk | 2026-10-14 | T4 | 5y | 60k DV01 into close on 234k payer position, 5y; window +0.23bp, drift -0.14bp | 86,043 | True |
| layering | risk | 2026-08-24 | T3 | 1y | 109k DV01 resting minutes 398-402, cancelled; opposite fill in OIS 1y | 29,203 | True |
| layering | risk | 2026-09-09 | T2 | 1y | 167k DV01 resting minutes 138-144, cancelled; opposite fill in OIS 1y | 19,323 | True |
| layering | risk | 2026-09-28 | T1 | 1y | 141k DV01 resting minutes 376-381, cancelled; opposite fill in OIS 1y | 12,549 | True |
| layering | risk | 2026-09-29 | T1 | 1y | 131k DV01 resting minutes 310-313, cancelled; opposite fill in OIS 1y | 39,891 | True |
| layering | risk | 2026-10-02 | T3 | 1y | 138k DV01 resting minutes 100-106, cancelled; opposite fill in OIS 1y | 34,300 | True |
| layering | risk | 2026-10-15 | T5 | 1y | 169k DV01 resting minutes 389-393, cancelled; opposite fill in OIS 1y | 29,478 | True |

## Over 20 simulated desks (seeds 1 to 20), same market days

| rule | scenario | planted | caught | false_alerts |
|---|---|---|---|---|
| notional | front_running | 120 | 29 | 118 |
| notional | marking_close | 120 | 0 | 720 |
| notional | layering | 120 | 0 | 5 |
| risk | front_running | 120 | 117 | 0 |
| risk | marking_close | 120 | 75 | 22 |
| risk | layering | 120 | 120 | 3 |
