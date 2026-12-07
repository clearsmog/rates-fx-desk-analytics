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
    # a 10y SONIA par swap with rates near 5%: annuity about 7.8, so about GBP 78k DV01 per GBP 100m
    ten = mkt_days[mkt_days["bucket"] == "10y"]["dv01_per_unit"] * 100e6
    assert ten.between(72e3, 84e3).all()
    one = mkt_days[mkt_days["bucket"] == "1y"]["dv01_per_unit"] * 100e6
    assert one.between(9e3, 10.5e3).all()


def test_simulation_is_deterministic(mkt_days):
    a, b = S.simulate(mkt_days), S.simulate(mkt_days)
    pd.testing.assert_frame_equal(a.trades, b.trades)
    pd.testing.assert_frame_equal(a.labels, b.labels)
    assert len(a.labels) == 18


def test_risk_rules_catch_pre_hedging_and_cross_product_layering(res):
    _, scores = res
    for sc in ["pre_hedging", "layering"]:
        assert scores["risk"].loc[sc, "caught"] == scores["risk"].loc[sc, "planted"]
        assert scores["risk"].loc[sc, "false_alerts"] == 0


def test_notional_rules_miss_cross_product_layering(res):
    # the spoof orders are in the future, the genuine trade in the 1y swap
    _, scores = res
    assert scores["notional"].loc["layering", "caught"] == 0


def test_close_rule_ignores_risk_reducing_hedges():
    d = date(2026, 9, 1)
    mid = np.full(S.MINUTES, 400.0)
    mid[S.CLOSE_MIN - S.WINDOW + 1:] += 1.0  # rates up 1bp through the close window

    def desk(late_side):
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
