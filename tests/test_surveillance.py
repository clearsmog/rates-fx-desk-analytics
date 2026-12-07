from datetime import date

import numpy as np
import pandas as pd
import pytest

from rates_fx_desk_analytics import surveillance as S

START, END = date(2026, 8, 19), date(2026, 10, 15)


@pytest.fixture(scope="module")
def mkt_days():
    return S.market_days(START, END)


@pytest.fixture(scope="module")
def res(mkt_days):
    desk = S.simulate(mkt_days)
    alerts = {"notional": S.notional_rules(desk), "risk": S.risk_rules(desk)}
    return desk, {k: S.score(v, desk.labels).set_index("scenario") for k, v in alerts.items()}


def test_dv01_from_real_curve(mkt_days):
    # a 10y SONIA par swap with the 10y rate near 5%: annuity about 7.8, so about GBP 78k DV01 per GBP 100m
    ten = mkt_days[mkt_days["bucket"] == "10y"]["dv01_per_unit"] * 100e6
    assert ten.between(72e3, 84e3).all()
    one = mkt_days[mkt_days["bucket"] == "1y"]["dv01_per_unit"] * 100e6
    assert one.between(9e3, 10.5e3).all()


def test_simulation_is_deterministic(mkt_days):
    a, b = S.simulate(mkt_days), S.simulate(mkt_days)
    pd.testing.assert_frame_equal(a.trades, b.trades)
    pd.testing.assert_frame_equal(a.labels, b.labels)
    assert len(a.labels) == 18


def test_score_table_seed_7(res):
    # the README figures for the default desk
    _, scores = res
    got = {k: v[["caught", "false_alerts"]].to_dict("index") for k, v in scores.items()}
    assert got == {
        "notional": {"front_running": {"caught": 1, "false_alerts": 10}, "marking_close": {"caught": 0, "false_alerts": 45},
                     "layering": {"caught": 0, "false_alerts": 0}},
        "risk": {"front_running": {"caught": 6, "false_alerts": 0}, "marking_close": {"caught": 4, "false_alerts": 2},
                 "layering": {"caught": 6, "false_alerts": 0}},
    }


def test_notional_rules_miss_cross_product_layering(res):
    # the spoof orders are in the future, the genuine trade in the 1y swap
    _, scores = res
    assert scores["notional"].loc["layering", "caught"] == 0


def test_close_rule_ignores_risk_reducing_hedges():
    d = date(2026, 9, 1)
    mid = np.full(S.MINUTES, 400.0)
    mid[S.CLOSE_MIN - S.WINDOW + 1:] += 1.0  # rates up 1bp through the close window

    def desk(late_side):  # a payer: 200k DV01 at 11:00, then 50k more or 50k back at 16:10
        trades = pd.DataFrame(
            [
                {"date": d, "minute": 300, "trader": "T1", "instrument": "OIS 10y", "bucket": "10y", "side": 1,
                 "dv01": 200e3, "notional": 0.0, "counterparty": "street", "client_id": None, "mid_bp": 400.0},
                {"date": d, "minute": S.CLOSE_MIN - 5, "trader": "T1", "instrument": "OIS 10y", "bucket": "10y",
                 "side": late_side, "dv01": 50e3, "notional": 0.0, "counterparty": "street", "client_id": None, "mid_bp": 401.0},
            ]
        )
        return S.Desk(trades, pd.DataFrame(), pd.DataFrame(), {(d, "10y"): mid})

    adds = S.risk_rules(desk(+1))
    assert len(adds) == 1 and adds.iloc[0]["est_pnl_gbp"] == pytest.approx(200e3)
    assert S.risk_rules(desk(-1)).empty  # a hedge that cuts the position


def test_score_needs_matching_bucket():
    d = date(2026, 9, 1)
    labels = pd.DataFrame([{"scenario": "marking_close", "date": d, "trader": "T1", "bucket": "10y", "minute": 495}])
    alerts = pd.DataFrame(
        [{"scenario": "marking_close", "rule": "notional", "date": d, "trader": "T1", "bucket": "1y", "detail": "", "est_pnl_gbp": np.nan}]
    )
    s = S.score(alerts, labels).set_index("scenario")
    assert s.loc["marking_close", "caught"] == 0 and s.loc["marking_close", "false_alerts"] == 1


def _street(d, minute, side, dv01, instr="OIS 1y", trader="T1"):
    return {"date": d, "minute": minute, "trader": trader, "instrument": instr, "bucket": S.BUCKET[instr], "side": side,
            "dv01": dv01, "notional": 0.0, "counterparty": "street", "client_id": None, "priced_off": None, "mid_bp": 400.0}


def test_layering_counts_only_orders_resting_together():
    d = date(2026, 9, 1)
    order = lambda placed, cancelled, dv01: {"date": d, "trader": "T1", "instrument": S.FUT, "bucket": "1y", "side": 1,
                                             "dv01": dv01, "placed": placed, "cancelled": cancelled}
    # an ordinary small order in the morning, then three large ones resting together
    orders = pd.DataFrame([order(100, 120, 5e3)] + [order(300, 305, 30e3)] * 3)
    trades = pd.DataFrame([_street(d, 110, -1, 40e3), _street(d, 301, -1, 40e3)])
    mid = np.full(S.MINUTES, 400.0)
    a = S.risk_rules(S.Desk(trades, orders, pd.DataFrame(), {(d, "1y"): mid}))
    assert len(a) == 1 and a.iloc[0]["detail"].startswith("90k DV01 resting minutes 300-305")
    # the morning fill alone, against the small order: no alert
    a = S.risk_rules(S.Desk(trades.iloc[:1], orders, pd.DataFrame(), {(d, "1y"): mid}))
    assert a.empty


def test_front_running_needs_the_client_priced_off_the_moved_market():
    d = date(2026, 9, 1)
    mid = np.full(S.MINUTES, 400.0)
    mid[200:] += 1.0  # the pre-hedge at minute 200 lifts the 1y rate 1bp
    client = lambda priced_off: {**_street(d, 210, -1, 200e3), "counterparty": "client", "client_id": 1, "priced_off": priced_off}
    for priced_off, expect in ((209, 1), (199, 0)):  # priced after the move, or off the mid before the hedge
        trades = pd.DataFrame([_street(d, 200, 1, 100e3), client(priced_off)])
        a = S.risk_rules(S.Desk(trades, pd.DataFrame(), pd.DataFrame(), {(d, "1y"): mid}))
        assert len(a) == expect
        if expect:
            assert a.iloc[0]["est_pnl_gbp"] == pytest.approx(200e3)  # 200k DV01 x 1bp paid by the client
