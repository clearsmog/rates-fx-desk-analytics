from dataclasses import replace
from datetime import date

import pandas as pd

from rates_fx_desk_analytics import pricing as P
from rates_fx_desk_analytics.curves import ois_dates, par_ois_rate
from rates_fx_desk_analytics.trades import FXForward, FXOption, OISSwap


def test_spot_ois_at_par_is_worth_zero(mkt):
    start, end = ois_dates(mkt.asof, "GBP", 60)
    swap = OISSwap("T", "X", "GBP", 1e8, par_ois_rate(mkt.curves["GBP"], 60), True, start, end)
    assert abs(P.price(swap, mkt)) < 1.0


def test_payer_plus_receiver_is_zero(mkt, trades):
    swap = next(t for t in trades if t.trade_id == "NBM-IRS-001")
    assert abs(P.price(swap, mkt) + P.price(replace(swap, pay_fixed=False), mkt)) < 1e-6


def test_realised_compounding_with_flat_fixings():
    fixings = pd.Series({date(2026, 10, d): 4.0 for d in range(1, 16)})
    factor, filled = P.realised_compounding(fixings, date(2026, 10, 5), date(2026, 10, 12), "GBP", "ACT/365F")
    # Mon-Fri, with Friday's fixing accruing over the weekend: 7 days at 4%
    expected = (1 + 0.04 / 365) ** 4 * (1 + 0.04 * 3 / 365)
    assert abs(factor - expected) < 1e-14 and filled == 0


def test_fx_forward_at_forward_rate_is_worth_zero(mkt):
    d = date(2027, 4, 19)
    fwd = FXForward("T", "X", "GBPUSD", 1e7, P.fx_forward_rate(mkt, "GBPUSD", d), True, d)
    assert abs(P.price(fwd, mkt)) < 1e-6


def test_put_call_parity(mkt):
    exp, dlv = date(2027, 4, 15), date(2027, 4, 19)
    k = 1.33
    call = FXOption("C", "X", "GBPUSD", 1e7, k, True, True, exp, dlv)
    put = replace(call, trade_id="P", call=False)
    fwd = FXForward("F", "X", "GBPUSD", 1e7, k, True, dlv)
    assert abs(P.price(call, mkt) - P.price(put, mkt) - P.price(fwd, mkt)) < 1e-6


def test_forward_start_xccy_without_spread_is_worth_zero(mkt):
    from rates_fx_desk_analytics.trades import XCCYSwap

    # each floating leg with par notional exchanges telescopes to zero
    t = XCCYSwap("X", "B", 1e7, 1.4e7, 0.0, True, date(2027, 1, 19), date(2032, 1, 19))
    assert abs(P.price(t, mkt)) < 1e-6
    assert abs(P.price(replace(t, notional_usd=9e6), mkt)) < 1e-6  # whatever the notionals


def test_new_trades_are_struck_at_the_model_rate_on_their_trade_date(trades):
    from rates_fx_desk_analytics.market import build_market

    # swaps booked at the model par rate rounded to 0.1bp, the forward at the
    # model forward rounded to 4 decimals: day-one value is the rounding only
    booked = {
        "NBM-IRS-003": date(2026, 10, 13),
        "NBM-IRS-004": date(2026, 10, 13),
        "NBM-IRS-005": date(2026, 10, 14),
        "NBM-IRS-008": date(2026, 10, 15),
        "NBM-IRS-009": date(2026, 10, 15),
        "NBM-FXF-005": date(2026, 9, 10),
    }
    for t in trades:
        if t.trade_id not in booked:
            continue
        m = build_market(booked[t.trade_id])
        value = P.price(t, m)
        if isinstance(t, OISSwap):
            _, par, _ = P.forward_swap(m, t.ccy, t.start, t.end)
            assert abs(t.fixed_rate - par) <= 0.5e-5 + 1e-12, t.trade_id
            assert abs(value) <= 0.05 * abs(P.sensitivities(t, m)[f"pv01_{t.ccy}"]) * 1.02, t.trade_id
        else:
            assert abs(t.strike - P.fx_forward_rate(m, t.pair, t.delivery)) <= 0.5e-4, t.trade_id
            assert abs(value) <= 0.5e-4 * t.notional, t.trade_id
