"""Overfitting checks: out-of-sample holdout, Probabilistic and Deflated Sharpe Ratio.

Bailey & Lopez de Prado (2014), "The Deflated Sharpe Ratio". Sharpe ratios here are
per-period (not annualised), matching the paper.
"""
from __future__ import annotations

import math

import pandas as pd
from scipy.stats import kurtosis, norm, skew

EULER_GAMMA = 0.5772156649


def split_holdout(returns: pd.Series, holdout_start: str) -> tuple[pd.Series, pd.Series]:
    """(in-sample, out-of-sample) split at `holdout_start`; raises if either side is empty."""
    cut = pd.Timestamp(holdout_start)
    ins, oos = returns[returns.index < cut], returns[returns.index >= cut]
    if ins.empty or oos.empty:
        raise ValueError(f"holdout split at {holdout_start} leaves an empty side")
    return ins, oos


def probabilistic_sharpe(returns: pd.Series, sr_benchmark: float = 0.0) -> float:
    """Probability that the true per-period Sharpe exceeds `sr_benchmark`."""
    x = returns.dropna().to_numpy()
    t = len(x)
    sr = x.mean() / x.std(ddof=1)
    g3, g4 = skew(x), kurtosis(x, fisher=False)
    denom = math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    return float(norm.cdf((sr - sr_benchmark) * math.sqrt(t - 1) / denom))


def deflated_sharpe(returns: pd.Series, n_trials: int, sr_trials_var: float) -> float:
    """PSR against the expected maximum Sharpe of `n_trials` unskilled variants.

    `sr_trials_var` is the variance of per-period Sharpe ratios across the variants tried.
    """
    if n_trials < 1:
        raise ValueError("n_trials must be >= 1")
    if n_trials == 1:
        sr0 = 0.0
    else:
        n = n_trials
        sr0 = math.sqrt(sr_trials_var) * (
            (1 - EULER_GAMMA) * norm.ppf(1 - 1 / n) + EULER_GAMMA * norm.ppf(1 - 1 / (n * math.e))
        )
    return probabilistic_sharpe(returns, sr0)
