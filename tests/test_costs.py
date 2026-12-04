import pytest

from apexlab.backtest.costs import ZERO_COSTS, IndiaDeliveryCosts


def test_buy_rate_exact():
    c = IndiaDeliveryCosts()
    expected = 0.001 + 0.0000297 + 0.000001 + 0.18 * (0.0000297 + 0.000001) + 0.00015 + 0.0005
    assert c.rate("buy") == pytest.approx(expected)


def test_sell_has_no_stamp():
    c = IndiaDeliveryCosts()
    assert c.rate("buy") - c.rate("sell") == pytest.approx(0.00015)


def test_zero_costs():
    assert ZERO_COSTS.rate("buy") == 0 and ZERO_COSTS.rate("sell") == 0


def test_bad_side_raises():
    with pytest.raises(ValueError):
        IndiaDeliveryCosts().rate("short")
