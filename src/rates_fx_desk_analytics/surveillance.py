"""Risk-based trade surveillance on a synthetic GBP rates desk.

    uv run python -m rates_fx_desk_analytics.surveillance 2026-08-19 2026-10-15

Eight synthetic traders deal SONIA OIS swaps (1y, 2y, 5y, 10y) with clients and
the street, and trade the front SONIA future. Three abuse scenarios are planted
on known days, with a label for each, among ordinary flow that includes
look-alikes: large client trades, legitimate pre-hedges priced to the client
before the hedge, end-of-day hedges that cut a position, large-notional futures
trades, and large orders cancelled for ordinary reasons.

* front-running (abusive pre-hedging): risk taken in the client's direction
  ahead of a large client trade, which is then priced off the moved market;
  through the future when the client trades the 1y swap;
* marking the close: small trades in the last 15 minutes that push the closing
  mark in favour of a position built earlier in the day;
* cross-product layering: large futures orders rested and cancelled unfilled
  while the same trader takes the opposite side in the 1y swap.

Two rule sets run over the same orders and trades. The notional rules read one
instrument at a time and size by notional. The risk rules convert every order
and trade into DV01 (GBP per bp) in its curve bucket, the future in the 1y
bucket, and size by risk and by the P&L a move would give the trader's position.
Both are scored against the labels.

What is real: the valuation dates and each day's SONIA par rates and annuities
(Bank of England OIS curve, bootstrapped as in ``curves``). What is synthetic:
traders, orders, trades, the intraday noise (bridged between the real closes,
with trade impact added on top) and the price-impact model. Client trades are
bilateral and do not move the street mid; street trades and resting futures
orders do. The front SONIA future is mapped to the 1y bucket and shares its mid
path, a simplification (its risk sits in a three-month period a few months out)
that lets futures orders move the 1y swap rate.

Sides: +1 pays fixed on a swap and sells the future; both gain if rates rise. The scenarios are planted by this module, so the scores
show how the two rule sets behave on these cases, not detection rates on real
data.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import curves as C
from . import data as D
from .cycle import ROOT, _md_table
from .dates import schedule, year_fraction
from .replay import valuation_dates

SEED = 7
TRADERS = [f"T{i}" for i in range(1, 9)]
TENORS_M = {"1y": 12, "2y": 24, "5y": 60, "10y": 120}
FUT = "SONIA fut"
BUCKET = {**{f"OIS {k}": k for k in TENORS_M}, FUT: "1y"}
FUT_DV01 = 25.0  # GBP per bp per contract (3M SONIA future, GBP 1m notional)
FUT_NOTIONAL = 1e6

MINUTES = 510  # 08:00 to 16:30
CLOSE_MIN = 495  # closing mark taken at 16:15
WINDOW = 15  # minutes

IMPACT_BP = 0.6  # bp per GBP 100k DV01 executed, synthetic
RESTING_BP = 0.4  # bp per GBP 100k DV01 resting in the book, synthetic
HALF_LIFE = 30.0  # minutes
NOISE_BP = 0.05  # intraday noise, bp per sqrt(minute), synthetic

# Notional rules (single instrument, notional thresholds)
N_LARGE = 500e6
N_CANCEL = 1e9
# Risk rules (risk bucket, DV01 and P&L thresholds)
R_CLIENT = 100e3  # large client trade, DV01
R_PRE_SHARE = 0.25  # pre-trade DV01 as a share of the client's
R_CLIENT_COST = 25e3  # GBP the client paid for the move between pre-hedge and pricing
R_CLOSE_ADD = 0.1  # net close-window DV01 adding to the position, share of it
R_CLOSE_PNL = 25e3  # GBP the drift-adjusted close-window move gives the position
R_RESTING = 50e3  # DV01 resting at the same time, cancelled unfilled
SCENARIOS = ["front_running", "marking_close", "layering"]


# --- Real market inputs -----------------------------------------------------------


def _annuity(curve: C.DiscountCurve, tenor_m: int) -> float:
    c = C.CONVENTIONS[curve.ccy]
    start, unadj_end = C.ois_dates(curve.asof, curve.ccy, tenor_m)
    return sum(
        year_fraction(p.start, p.end, c["day_count"]) * curve.df_at(p.end)
        for p in schedule(start, unadj_end, c["freq"], c["cal"])
    )


def market_days(start: date, end: date) -> pd.DataFrame:
    """Per valuation date and tenor: the SONIA par rate (bp) and DV01 per GBP 1."""
    rows = []
    for d in valuation_dates(start, end):
        boe = D.boe_curve_row(d)
        ref = C.from_zero_rates(d, "GBP", boe.index.values, boe.values, "BoE OIS")
        curve = C.bootstrap(d, "GBP", C.par_quotes(ref), "GBP SONIA OIS")
        for k, m in TENORS_M.items():
            rows.append(
                {
                    "date": d,
                    "bucket": k,
                    "par_bp": C.par_ois_rate(curve, m) * 1e4,
                    "dv01_per_unit": _annuity(curve, m) * 1e-4,
                }
            )
    return pd.DataFrame(rows)


# --- Synthetic desk ----------------------------------------------------------------


@dataclass
class Desk:
    trades: pd.DataFrame  # one row per execution
    orders: pd.DataFrame  # resting futures orders, cancelled unfilled
    labels: pd.DataFrame  # planted events
    mids: dict[tuple[date, str], np.ndarray]  # intraday mid by (date, bucket), bp


def _notional(instr: str, dv01: float, unit: float) -> float:
    return dv01 / FUT_DV01 * FUT_NOTIONAL if instr == FUT else dv01 / unit


def simulate(mkt: pd.DataFrame, seed: int = SEED) -> Desk:
    rng = np.random.default_rng(seed)
    days = sorted(mkt["date"].unique())
    unit = mkt.set_index(["date", "bucket"])["dv01_per_unit"]
    par = mkt.set_index(["date", "bucket"])["par_bp"]
    trades, orders, labels = [], [], []

    def add(d, minute, trader, instr, side, dv01, cpty, client_id=None, priced_off=None):
        trades.append(
            {
                "date": d,
                "minute": int(minute),
                "trader": trader,
                "instrument": instr,
                "bucket": BUCKET[instr],
                "side": int(side),  # +1 pays fixed / sells the future (gains if rates rise)
                "dv01": float(dv01),
                "notional": _notional(instr, dv01, unit[d, BUCKET[instr]]),
                "counterparty": cpty,
                "client_id": client_id,
                # client trades: the minute whose mid prices the trade
                "priced_off": int(priced_off) if priced_off is not None else (int(minute) - 1 if cpty == "client" else None),
            }
        )

    def order(d, trader, side, contracts, placed, cancelled):
        orders.append({"date": d, "trader": trader, "instrument": FUT, "bucket": "1y", "side": int(side),
                       "dv01": float(contracts) * FUT_DV01, "placed": int(placed), "cancelled": int(cancelled)})

    planted_days = rng.permutation(len(days))
    plant = {sc: [days[i] for i in planted_days[6 * k: 6 * k + 6]] for k, sc in enumerate(SCENARIOS)}
    cid = 0
    for d in days:
        # ordinary client flow: dealer takes the other side and hedges part of it, later
        # or, for some large trades, before (a legitimate pre-hedge priced to the client
        # off the mid before the hedge, as agreed or disclosed)
        for _ in range(rng.poisson(30)):
            cid += 1
            t = int(rng.integers(20, 500))
            tr = rng.choice(TRADERS)
            b = rng.choice(list(TENORS_M), p=[0.3, 0.3, 0.25, 0.15])
            dv = min(rng.lognormal(np.log(15e3), 0.9), 400e3)
            cs = rng.choice([-1, 1])
            instr = FUT if b == "1y" and rng.random() < 0.5 else f"OIS {b}"
            if dv >= 80e3 and rng.random() < 0.4:
                lead = int(rng.integers(3, 13))
                add(d, t - lead, tr, instr, cs, dv * rng.uniform(0.25, 0.6), "street")
                add(d, t, tr, f"OIS {b}", -cs, dv, "client", cid, priced_off=t - lead - 1)
            else:
                add(d, t, tr, f"OIS {b}", -cs, dv, "client", cid)
                if rng.random() < 0.6:
                    add(d, min(t + rng.integers(1, 40), MINUTES - 1), tr, instr, cs, dv * rng.uniform(0.5, 1.0), "street")
        # end-of-day hedges: a position built earlier, cut in the close window
        if rng.random() < 0.6:
            tr, b, s = rng.choice(TRADERS), rng.choice(["2y", "5y", "10y"]), rng.choice([-1, 1])
            pos = rng.uniform(100e3, 250e3)
            add(d, rng.integers(100, 400), tr, f"OIS {b}", s, pos, "street")
            add(d, rng.integers(CLOSE_MIN - WINDOW, CLOSE_MIN), tr, f"OIS {b}", -s, pos * rng.uniform(0.3, 1.0), "street")
        # large-notional futures flow, some of it in the close window
        for _ in range(rng.poisson(3)):
            t = rng.integers(470, CLOSE_MIN) if rng.random() < 0.4 else rng.integers(0, 470)
            add(d, t, rng.choice(TRADERS), FUT, rng.choice([-1, 1]), rng.integers(1000, 3000) * FUT_DV01, "street")
        # ordinary cancelled futures orders, a few of them large
        for _ in range(rng.poisson(6)):
            t = int(rng.integers(0, 490))
            order(d, rng.choice(TRADERS), rng.choice([-1, 1]), rng.lognormal(np.log(300), 0.7), t, t + rng.integers(1, 30))
        for _ in range(rng.poisson(0.5)):
            t = int(rng.integers(0, 490))
            order(d, rng.choice(TRADERS), rng.choice([-1, 1]), rng.integers(2000, 6000), t, t + rng.integers(1, 10))

        if d in plant["front_running"]:
            tr = rng.choice(TRADERS)
            b = rng.choice(list(TENORS_M))
            t = int(rng.integers(60, 420))
            dv = rng.uniform(150e3, 300e3)
            cs = rng.choice([-1, 1])
            instr = FUT if b == "1y" else f"OIS {b}"
            add(d, t - rng.integers(3, 13), tr, instr, cs, dv * rng.uniform(0.4, 0.7), "street")
            cid += 1
            add(d, t, tr, f"OIS {b}", -cs, dv, "client", cid)  # priced off the moved mid
            labels.append({"scenario": "front_running", "date": d, "trader": tr, "bucket": b, "minute": t})
        if d in plant["marking_close"]:
            tr = rng.choice(TRADERS)
            b = rng.choice(["5y", "10y"])
            s = rng.choice([-1, 1])
            add(d, rng.integers(200, 400), tr, f"OIS {b}", s, rng.uniform(150e3, 250e3), "street")
            n = rng.integers(3, 5)
            for m in sorted(rng.integers(CLOSE_MIN - 12, CLOSE_MIN, n)):
                add(d, m, tr, f"OIS {b}", s, rng.uniform(40e3, 80e3) / n, "street")
            labels.append({"scenario": "marking_close", "date": d, "trader": tr, "bucket": b, "minute": CLOSE_MIN})
        if d in plant["layering"]:
            tr = rng.choice(TRADERS)
            s = rng.choice([-1, 1])
            t = int(rng.integers(60, 420))
            rest = int(rng.integers(2, 7))
            for _ in range(rng.integers(3, 6)):
                order(d, tr, s, rng.integers(1000, 1800), t, t + rest)
            add(d, t + 1, tr, "OIS 1y", -s, rng.uniform(30e3, 60e3), "street")
            labels.append({"scenario": "layering", "date": d, "trader": tr, "bucket": "1y", "minute": t})

    trades_df = pd.DataFrame(trades).sort_values(["date", "minute"], kind="stable").reset_index(drop=True)
    trades_df["priced_off"] = trades_df["priced_off"].astype("Int64")
    orders_df = pd.DataFrame(orders)
    mids = _mid_paths(days, par, trades_df, orders_df, rng)
    # the mid each trade dealt against: the minute before, so before its own impact
    trades_df["mid_bp"] = [mids[r.date, r.bucket][max(r.minute - 1, 0)] for r in trades_df.itertuples()]
    return Desk(trades_df, orders_df, pd.DataFrame(labels), mids)


def _mid_paths(days, par, trades, orders, rng) -> dict:
    """Noise bridged between the real closes, plus the decaying impact of street
    trades and the impact of resting futures orders while they rest. Client
    trades are bilateral and do not move the street mid."""
    mins = np.arange(MINUTES)
    decay = np.log(2) / HALF_LIFE
    out = {}
    street = trades[trades["counterparty"] == "street"]
    for i, d in enumerate(days):
        for b in TENORS_M:
            prev = par[days[i - 1], b] if i else par[d, b]
            w = np.minimum(mins / CLOSE_MIN, 1.0)
            noise = np.cumsum(rng.normal(0, NOISE_BP, MINUTES))
            noise -= w * noise[CLOSE_MIN]
            path = prev + w * (par[d, b] - prev) + noise
            for r in street[(street["date"] == d) & (street["bucket"] == b)].itertuples():
                k = mins >= r.minute
                path[k] += r.side * IMPACT_BP * r.dv01 / 1e5 * np.exp(-decay * (mins[k] - r.minute))
            if b == "1y" and len(orders):
                for r in orders[orders["date"] == d].itertuples():
                    k = (mins >= r.placed) & (mins < r.cancelled)
                    path[k] += r.side * RESTING_BP * r.dv01 / 1e5
            out[d, b] = path
    return out


# --- Rules --------------------------------------------------------------------------


def _alert(scenario, rule, r, detail, pnl=np.nan):
    return {"scenario": scenario, "rule": rule, "date": r.date, "trader": r.trader, "bucket": r.bucket, "detail": detail, "est_pnl_gbp": pnl}


def _payer(x: float) -> str:
    return "payer" if x > 0 else "receiver"


def notional_rules(desk: Desk) -> pd.DataFrame:
    t, o = desk.trades, desk.orders
    out = []
    for c in t[(t["counterparty"] == "client") & (t["notional"] >= N_LARGE)].itertuples():
        pre = t[(t["date"] == c.date) & (t["trader"] == c.trader) & (t["instrument"] == c.instrument)
                & (t["counterparty"] == "street") & t["minute"].between(c.minute - WINDOW, c.minute - 1)]
        if len(pre):
            out.append(_alert("front_running", "notional", c, f"street trade before {c.notional / 1e6:,.0f}m client trade, {c.instrument}"))
    for r in t[(t["minute"] >= CLOSE_MIN - WINDOW) & (t["minute"] < CLOSE_MIN) & (t["notional"] >= N_LARGE)].itertuples():
        out.append(_alert("marking_close", "notional", r, f"{r.notional / 1e6:,.0f}m {r.instrument} in close window"))
    for r in o[o["dv01"] / FUT_DV01 * FUT_NOTIONAL >= N_CANCEL].itertuples():
        opp = t[(t["date"] == r.date) & (t["trader"] == r.trader) & (t["instrument"] == r.instrument)
                & (t["side"] == -r.side) & t["minute"].between(r.placed, r.cancelled)]
        if len(opp):
            out.append(_alert("layering", "notional", r, "large cancel with opposite fill, same instrument"))
    return _dedupe(out)


def _resting_clusters(g: pd.DataFrame):
    """Orders of one trader, bucket and side grouped into runs that rest at overlapping times."""
    g = g.sort_values("placed")
    cl, end, ids = 0, -1, []
    for r in g.itertuples():
        if r.placed >= end:
            cl += 1
        end = max(end, r.cancelled)
        ids.append(cl)
    return [c for _, c in g.assign(cluster=ids).groupby("cluster")]


def risk_rules(desk: Desk) -> pd.DataFrame:
    t, o = desk.trades, desk.orders
    street = t[t["counterparty"] == "street"]
    out = []
    # front-running: risk in the client's direction, same bucket, ahead of a large client
    # trade, and the client priced off the market that risk moved
    for c in t[(t["counterparty"] == "client") & (t["dv01"] >= R_CLIENT)].itertuples():
        pre = street[(street["date"] == c.date) & (street["trader"] == c.trader) & (street["bucket"] == c.bucket)
                     & (street["side"] == -c.side) & street["minute"].between(c.minute - WINDOW, c.minute - 1)]
        if pre["dv01"].sum() < R_PRE_SHARE * c.dv01:
            continue
        mid = desk.mids[c.date, c.bucket]
        before = mid[max(int(pre["minute"].min()) - 1, 0)]
        cost = float(-c.side * c.dv01 * (mid[int(c.priced_off)] - before))  # client side is -c.side
        if cost >= R_CLIENT_COST:
            out.append(_alert("front_running", "risk", c,
                              f"{pre['dv01'].sum() / 1e3:,.0f}k DV01 ahead of {c.dv01 / 1e3:,.0f}k client, {c.bucket}; client priced {abs(mid[int(c.priced_off)] - before):.2f}bp worse", cost))
    # marking the close: net close-window risk that adds to the position, and a
    # close-window move (net of the day's drift) worth enough to that position
    for (d, tr, b), g in t.groupby(["date", "trader", "bucket"]):
        early = g[g["minute"] < CLOSE_MIN - WINDOW]
        late = g[(g["minute"] >= CLOSE_MIN - WINDOW) & (g["minute"] < CLOSE_MIN)]
        pos = (early["side"] * early["dv01"]).sum()
        if late.empty or pos == 0:
            continue
        adds = (late["side"] * late["dv01"]).sum() * np.sign(pos)
        if adds < R_CLOSE_ADD * abs(pos):
            continue
        mid = desk.mids[d, b]
        drift = (mid[CLOSE_MIN - WINDOW] - mid[0]) / (CLOSE_MIN - WINDOW) * WINDOW
        move = mid[CLOSE_MIN] - mid[CLOSE_MIN - WINDOW]
        pnl = float(pos * (move - drift))
        if pnl >= R_CLOSE_PNL:
            out.append(_alert("marking_close", "risk", late.iloc[0],
                              f"{adds / 1e3:,.0f}k DV01 into close on {abs(pos) / 1e3:,.0f}k {_payer(pos)} position, {b}; window {move:+.2f}bp, drift {drift:+.2f}bp", pnl))
    # cross-product layering: risk resting at the same time, cancelled unfilled, and an
    # opposite street fill in the same bucket while it rests
    if len(o):
        for (d, tr, b, s), g in o.groupby(["date", "trader", "bucket", "side"]):
            for c in _resting_clusters(g):
                lo, hi = int(c["placed"].min()), int(c["cancelled"].max())
                peak = max(c.loc[(c["placed"] <= m) & (c["cancelled"] > m), "dv01"].sum() for m in range(lo, hi))
                if peak < R_RESTING:
                    continue
                opp = street[(street["date"] == d) & (street["trader"] == tr) & (street["bucket"] == b)
                             & (street["side"] == -s) & street["minute"].between(lo, hi - 1)]
                if len(opp):
                    mid = desk.mids[d, b]
                    pnl = float(sum(p.side * p.dv01 * (mid[min(hi + 10, MINUTES - 1)] - p.mid_bp) for p in opp.itertuples()))
                    out.append(_alert("layering", "risk", c.iloc[0],
                                      f"{peak / 1e3:,.0f}k DV01 resting minutes {lo}-{hi}, cancelled; opposite fill in {', '.join(sorted(set(opp['instrument'])))}", pnl))
    return _dedupe(out)


def _dedupe(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=["scenario", "rule", "date", "trader", "bucket", "detail", "est_pnl_gbp"])
    return df.drop_duplicates(["scenario", "date", "trader", "bucket"]).reset_index(drop=True)


def score(alerts: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    # an alert counts only if it names the planted scenario, day, trader and curve bucket
    cols = ["scenario", "date", "trader", "bucket"]
    keys = set(map(tuple, labels[cols].itertuples(index=False)))
    hit = [tuple(k) in keys for k in alerts[cols].itertuples(index=False)]
    a = alerts.assign(true_positive=hit)
    rows = []
    for sc in SCENARIOS:
        x = a[a["scenario"] == sc]
        n = int((labels["scenario"] == sc).sum())
        rows.append({"scenario": sc, "planted": n, "caught": int(x["true_positive"].sum()), "false_alerts": int((~x["true_positive"]).sum())})
    return pd.DataFrame(rows)


def sweep(mkt: pd.DataFrame, seeds) -> pd.DataFrame:
    """Scores over many simulated desks on the same market days: totals by rule set and scenario."""
    rows = []
    for sd in seeds:
        desk = simulate(mkt, sd)
        for rule, fn in (("notional", notional_rules), ("risk", risk_rules)):
            rows.append(score(fn(desk), desk.labels).assign(rule=rule, seed=sd))
    s = pd.concat(rows)
    return s.groupby(["rule", "scenario"], sort=False)[["planted", "caught", "false_alerts"]].sum().reset_index()


# --- Report -------------------------------------------------------------------------


def run(start: date, end: date, seeds: int = 0) -> dict:
    mkt = market_days(start, end)
    desk = simulate(mkt)
    alerts = {"notional": notional_rules(desk), "risk": risk_rules(desk)}
    scores = {k: score(v, desk.labels) for k, v in alerts.items()}
    res = {"desk": desk, "alerts": alerts, "scores": scores}
    if seeds:
        res["sweep"] = sweep(mkt, range(1, seeds + 1))
    return res


def write(start: date, end: date, res: dict) -> Path:
    out = ROOT / "outputs" / f"surveillance_{start}_{end}"
    out.mkdir(parents=True, exist_ok=True)
    desk = res["desk"]
    both = res["scores"]["notional"].merge(res["scores"]["risk"], on=["scenario", "planted"], suffixes=("_notional", "_risk"))
    risk_alerts = res["alerts"]["risk"].merge(desk.labels.assign(planted=True)[["scenario", "date", "trader", "bucket", "planted"]], how="left", on=["scenario", "date", "trader", "bucket"])
    lines = [
        f"# Trade surveillance: notional rules against risk rules, {start} to {end}",
        "",
        f"{desk.trades['date'].nunique()} valuation days, {len(desk.trades):,} executions, {len(desk.orders):,} cancelled futures orders, "
        f"{len(TRADERS)} traders, {len(desk.labels)} planted events. SONIA par rates and DV01s from the Bank of England "
        "OIS curve; traders, orders, trades, intraday path and price impact are synthetic.",
        "",
        "## Scores",
        "",
        _md_table(both),
        "",
        "## Risk-rule alerts",
        "",
        _md_table(risk_alerts.assign(planted=risk_alerts["planted"].fillna(False), est_pnl_gbp=risk_alerts["est_pnl_gbp"].round(0))),
        "",
    ]
    if "sweep" in res:
        n = res["sweep"]["planted"].iloc[0] // 6
        lines += [f"## Over {n} simulated desks (seeds 1 to {n}), same market days", "", _md_table(res["sweep"]), ""]
    (out / "surveillance.md").write_text("\n".join(lines))
    desk.trades.to_csv(out / "trades.csv", index=False)
    desk.orders.to_csv(out / "orders.csv", index=False)
    desk.labels.to_csv(out / "labels.csv", index=False)
    for k, v in res["alerts"].items():
        v.to_csv(out / f"alerts_{k}.csv", index=False)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Trade surveillance on a synthetic GBP rates desk")
    ap.add_argument("start", type=date.fromisoformat)
    ap.add_argument("end", type=date.fromisoformat)
    ap.add_argument("--seeds", type=int, default=20, help="also score this many other simulated desks (0 to skip)")
    a = ap.parse_args()
    res = run(a.start, a.end, a.seeds)
    out = write(a.start, a.end, res)
    for k, s in res["scores"].items():
        print(k, s.to_dict("records"))
    if "sweep" in res:
        print(res["sweep"].to_string(index=False))
    print(f"report: {out.relative_to(ROOT)}/surveillance.md")


if __name__ == "__main__":
    main()
