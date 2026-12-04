import numpy as np
import pandas as pd
import pytest

from apexlab.econ.event_study import event_study

IDX = pd.bdate_range("2018-01-01", periods=1000)
EVENT_POS = [300 + 60 * i for i in range(10)]


def synthetic():
    rng = np.random.default_rng(0)
    market = pd.Series(rng.normal(0, 0.01, len(IDX)), index=IDX)
    asset = 0.0001 + 1.2 * market + pd.Series(rng.normal(0, 0.001, len(IDX)), index=IDX)
    for p in EVENT_POS:
        asset.iloc[p] += 0.02
    return asset, market


def test_recovers_abnormal_return():
    asset, market = synthetic()
    res = event_study(asset, market, [str(IDX[p].date()) for p in EVENT_POS])
    assert res.n_events == 10
    assert res.mean_car.iloc[-1] == pytest.approx(0.02, abs=0.004)
    assert res.mean_car[0] - res.mean_car[-1] == pytest.approx(0.02, abs=0.002)
    assert res.t_stat > 3
    assert list(res.car.index) == list(range(-5, 6))


def test_weekend_event_shifts_forward():
    asset, market = synthetic()
    saturday = IDX[500] + pd.offsets.Week(weekday=5)
    res = event_study(asset, market, [str(saturday.date())])
    assert list(res.car.columns) == [saturday + pd.offsets.BDay(1)]


def test_insufficient_history_skipped():
    asset, market = synthetic()
    early = str(IDX[20].date())
    res = event_study(asset, market, [early, str(IDX[500].date())])
    assert res.skipped == [early]
    assert res.n_events == 1


def test_no_valid_events_raises():
    asset, market = synthetic()
    with pytest.raises(ValueError):
        event_study(asset, market, [str(IDX[20].date())])
