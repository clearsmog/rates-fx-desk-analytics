from datetime import date

from rates_fx_desk_analytics.monthend import explain


def test_explain_ties_out_and_orders_agree_on_totals():
    per_trade, summary, notes = explain(date(2026, 8, 28), date(2026, 9, 30))
    s = summary.set_index("step")
    assert abs(per_trade["check"]).max() < 1e-6
    total_move = s.loc["value at T1", "usd"] - s.loc["value at T0", "usd"]
    assert abs(sum(s.loc[k, "usd"] for k in ("carry", "gbp_rates", "usd_rates", "fx_spot", "vols", "new_trades")) - total_move) < 1e-6
    # the order changes the split, not the total
    assert abs(sum(s.loc[k, "reverse_order"] for k in ("carry", "gbp_rates", "usd_rates", "fx_spot", "vols", "new_trades")) - total_move) < 1e-6
    assert set(per_trade.loc[per_trade["status"].str.startswith("new"), "trade_id"]) == {"NBM-FXF-005", "NBM-SWO-004"}


def test_xccy_cash_events_use_each_legs_own_calendar():
    from rates_fx_desk_analytics.monthend import cash_events
    from rates_fx_desk_analytics.trades import XCCYSwap

    # 31 Aug 2026 is a UK bank holiday and a US business day: the GBP leg pays
    # on 28 Aug and the USD leg on 31 Aug, as the pricer has it
    t = XCCYSwap("X", "B", 1e7, 1.4e7, 0.0, True, date(2025, 8, 31), date(2028, 8, 31))
    assert cash_events(t, date(2026, 8, 28), date(2026, 8, 31)) == ["USD coupon 2026-08-31"]
    assert cash_events(t, date(2026, 8, 27), date(2026, 8, 28)) == ["GBP coupon 2026-08-28"]
