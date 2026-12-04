import numpy as np
import pandas as pd
import pytest

from apexlab.backtest.evaluate import deflated_sharpe, probabilistic_sharpe, split_holdout

IDX = pd.date_range("2020-01-01", periods=500, freq="B")


def positive_returns():
    rng = np.random.default_rng(0)
    return pd.Series(rng.normal(0.001, 0.01, len(IDX)), index=IDX)


def test_psr_half_at_benchmark():
    r = pd.Series(np.tile([0.01, -0.01, 0.02, -0.02], 125), index=IDX)  # mean exactly 0
    assert probabilistic_sharpe(r, 0.0) == pytest.approx(0.5)


def test_psr_high_for_strong_strategy():
    assert probabilistic_sharpe(positive_returns(), 0.0) > 0.9


def test_dsr_one_trial_equals_psr():
    r = positive_returns()
    assert deflated_sharpe(r, 1, 0.01) == pytest.approx(probabilistic_sharpe(r, 0.0))


def test_dsr_decreases_with_trials():
    r = positive_returns()
    assert deflated_sharpe(r, 100, 0.01) < deflated_sharpe(r, 10, 0.01)


def test_n_trials_zero_raises():
    with pytest.raises(ValueError):
        deflated_sharpe(positive_returns(), 0, 0.01)


def test_split_holdout_partitions():
    r = positive_returns()
    ins, oos = split_holdout(r, "2021-01-01")
    assert len(ins) + len(oos) == len(r)
    assert ins.index.max() < oos.index.min()


def test_split_holdout_empty_side_raises():
    with pytest.raises(ValueError):
        split_holdout(positive_returns(), "2030-01-01")
