import numpy as np
import pandas as pd
import pytest

from apexlab.backtest.costs import ZERO_COSTS, IndiaDeliveryCosts
from apexlab.backtest.engine import BacktestResult, run_backtest

IDX = pd.date_range("2024-01-01", periods=4, freq="B")


def frame(**cols):
    return pd.DataFrame({k: [float(x) for x in v] for k, v in cols.items()}, index=IDX)


def test_buy_and_hold_matches_price_ratio():
    p = frame(A=[100, 110, 99, 120])
    w = frame(A=[1, 1, 1, 1])
    assert run_backtest(p, w, ZERO_COSTS, exec_lag=0).equity().iloc[-1] == pytest.approx(1.2)


def test_no_lookahead():
    p = frame(A=[100, 110, 99, 120])
    w = frame(A=[0, 1, 0, 0])  # decided at close of day 1
    g = run_backtest(p, w, ZERO_COSTS, exec_lag=0).gross
    r2 = 99 / 110 - 1
    assert g.iloc[2] == pytest.approx(r2)
    assert g.iloc[1] == 0 and g.iloc[3] == 0


def test_equal_weight_two_assets_hand_computed():
    p = frame(A=[100, 110, 99, 120], B=[50, 50, 55, 44])
    w = frame(A=[0.5] * 4, B=[0.5] * 4)
    g = run_backtest(p, w, ZERO_COSTS, exec_lag=0).gross
    r = p / p.shift(1) - 1
    for t in range(1, 4):
        assert g.iloc[t] == pytest.approx(0.5 * r["A"].iloc[t] + 0.5 * r["B"].iloc[t])


def test_costs_charged_on_entry_only():
    p = frame(A=[100, 110, 99, 120])
    w = frame(A=[0, 1, 1, 1])
    res = run_backtest(p, w, IndiaDeliveryCosts(), exec_lag=0)
    assert res.costs.iloc[1] == pytest.approx(IndiaDeliveryCosts().rate("buy"))
    assert res.costs.iloc[2] == pytest.approx(0) and res.costs.iloc[3] == pytest.approx(0)
    assert res.net.iloc[1] == pytest.approx(-IndiaDeliveryCosts().rate("buy"))


def test_exit_charges_sell_rate():
    p = frame(A=[100, 110, 99, 120])
    w = frame(A=[1, 1, 0, 0])
    res = run_backtest(p, w, IndiaDeliveryCosts(), exec_lag=0)
    assert res.costs.iloc[2] == pytest.approx(IndiaDeliveryCosts().rate("sell"))
    assert res.turnover.iloc[2] == pytest.approx(1.0)


def test_negative_weight_raises():
    with pytest.raises(ValueError, match="long-only"):
        run_backtest(frame(A=[1, 2, 3, 4]), frame(A=[0, -0.5, 0, 0]))


def test_overweight_raises():
    with pytest.raises(ValueError, match="2024-01-02"):
        run_backtest(frame(A=[1, 2, 3, 4], B=[1, 2, 3, 4]), frame(A=[0, 0.6, 0, 0], B=[0, 0.6, 0, 0]))


def test_unknown_weight_column_raises():
    with pytest.raises(ValueError, match="ZZZ"):
        run_backtest(frame(A=[1, 2, 3, 4]), frame(ZZZ=[1, 1, 1, 1]))


def test_late_listing_ok_when_unweighted():
    p = frame(A=[100, 101, 102, 103], B=[np.nan, np.nan, 50, 55])
    w = frame(A=[1, 1, 0.5, 0.5], B=[0, 0, 0.5, 0.5])  # B first held on day 3, where its return exists
    res = run_backtest(p, w, ZERO_COSTS, exec_lag=0)
    assert res.gross.iloc[3] == pytest.approx(0.5 * (103 / 102 - 1) + 0.5 * (55 / 50 - 1))


def test_holding_nan_price_raises():
    p = frame(A=[100, 101, 102, 103], B=[np.nan, np.nan, 50, 55])
    w = frame(A=[0.5, 0.5, 0.5, 0.5], B=[0.5, 0.5, 0.5, 0.5])
    with pytest.raises(ValueError, match=r"B.*2024-01-02"):
        run_backtest(p, w, ZERO_COSTS, exec_lag=0)


def test_summary_keys_and_drawdown():
    idx = pd.date_range("2024-01-01", periods=3, freq="B")
    z = pd.Series(0.0, index=idx)
    res = BacktestResult(gross=z, net=pd.Series([0.0, 0.2, -0.25], index=idx), turnover=z, costs=z)
    s = res.summary()
    assert set(s) == {"cagr", "ann_vol", "sharpe", "max_drawdown", "avg_annual_turnover", "total_costs"}
    assert s["max_drawdown"] == pytest.approx(-0.25)
    assert res.equity().iloc[-1] == pytest.approx(0.9)


def test_default_executes_next_day():
    # spec §4: a signal at day t (data up to t) trades at t+1
    p = frame(A=[100, 110, 99, 120])
    w = frame(A=[0, 1, 0, 0])  # decided at close of day 1 -> filled at close of day 2 -> earns day 3
    g = run_backtest(p, w, ZERO_COSTS).gross
    assert g.iloc[2] == 0
    assert g.iloc[3] == pytest.approx(120 / 99 - 1)


def test_negative_exec_lag_raises():
    with pytest.raises(ValueError, match="exec_lag"):
        run_backtest(frame(A=[1, 2, 3, 4]), frame(A=[1, 1, 1, 1]), exec_lag=-1)


def test_weight_dates_off_calendar_raise():
    p = frame(A=[100, 110, 99, 120])
    w = pd.DataFrame({"A": [1.0]}, index=[pd.Timestamp("2024-01-06")])  # a Saturday, no price row
    with pytest.raises(ValueError, match="2024-01-06"):
        run_backtest(p, w, ZERO_COSTS)


def test_rebalance_dates_hold_and_drift_between():
    # 50/50 bought (decision day 0, filled day 1), then left to drift: no trades until next rebalance
    p = frame(A=[100, 100, 110, 121], B=[100, 100, 100, 100])
    w = frame(A=[0.5, 0.5, 0.5, 0.5], B=[0.5, 0.5, 0.5, 0.5])
    res = run_backtest(p, w, ZERO_COSTS, rebalance=pd.DatetimeIndex([IDX[0]]))
    assert res.turnover.iloc[1] == pytest.approx(1.0)        # initial buy
    assert res.turnover.iloc[2:].sum() == pytest.approx(0)   # drift, no rebalancing
    # buy-and-hold basket: final value = 0.5*1.21 + 0.5*1.0
    assert res.equity().iloc[-1] == pytest.approx(1.105)


def test_rebalance_trades_back_to_target():
    p = frame(A=[100, 100, 110, 110], B=[100, 100, 100, 100])
    w = frame(A=[0.5, 0.5, 0.5, 0.5], B=[0.5, 0.5, 0.5, 0.5])
    res = run_backtest(p, w, ZERO_COSTS, exec_lag=0, rebalance=pd.DatetimeIndex([IDX[0], IDX[2]]))
    # at close of day 2, A drifted to 0.55/1.05; rebalancing back to 0.5 trades 2*(0.5238-0.5)
    assert res.turnover.iloc[2] == pytest.approx(2 * (0.55 / 1.05 - 0.5))


def test_rebalance_date_off_calendar_raises():
    p = frame(A=[100, 110, 99, 120])
    w = frame(A=[1, 1, 1, 1])
    with pytest.raises(ValueError, match="rebalance"):
        run_backtest(p, w, ZERO_COSTS, rebalance=pd.DatetimeIndex(["2024-01-06"]))


def test_summary_annualises_on_calendar_time():
    idx = pd.date_range("2020-01-01", "2022-01-01", periods=401)  # ~200 rows a year, not 252
    r = 4 ** (1 / 400) - 1
    net = pd.Series([0.0] + [r] * 400, index=idx)  # equity x4 over 2 calendar years
    z = pd.Series(0.0, index=idx)
    s = BacktestResult(gross=net, net=net, turnover=z, costs=z).summary()
    assert s["cagr"] == pytest.approx(1.0, rel=6e-3)  # n returns span n intervals (~2.006 yrs)
    assert BacktestResult(gross=net, net=net, turnover=z, costs=z).summary(periods_per_year=252)["cagr"] > 1.3  # 252/yr overstates: 4**(252/401)-1 = 1.39


def test_cost_charged_on_end_of_day_value():
    p = frame(A=[100, 100, 110, 110], B=[100, 100, 100, 100])
    w = frame(A=[0.5, 0.5, 0.5, 0.5], B=[0.5, 0.5, 0.5, 0.5])
    c = IndiaDeliveryCosts()
    res = run_backtest(p, w, c, exec_lag=0, rebalance=pd.DatetimeIndex([IDX[0], IDX[2]]))
    g = res.gross.iloc[2]
    assert res.net.iloc[2] == pytest.approx((1 + g) * (1 - res.costs.iloc[2]) - 1)
