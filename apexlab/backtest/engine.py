"""Long-only, daily-frequency backtest engine.

Weights in row t are decided with data up to the close of day t. By default (exec_lag=1)
they are filled at the close of day t+1 and earn returns from t+2 on: the NSE close is a
VWAP of the last 30 minutes, so you cannot observe it and still trade at it. exec_lag=0
fills at the close of day t itself (idealised). The engine applies these shifts itself, so
a caller cannot trade on information from the same bar.

Weights must be daily rows on the price calendar: forward-fill a rebalance schedule first.
Turnover is two-sided (buys + sells).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from apexlab.backtest.costs import IndiaDeliveryCosts


@dataclass
class BacktestResult:
    gross: pd.Series
    net: pd.Series
    turnover: pd.Series
    costs: pd.Series

    def equity(self) -> pd.Series:
        return (1 + self.net).cumprod()

    def summary(self, periods_per_year: int = 252, rf_annual: float = 0.0) -> dict:
        n, ppy = len(self.net), periods_per_year
        eq = self.equity()
        std = self.net.std(ddof=1)
        rf_daily = (1 + rf_annual) ** (1 / ppy) - 1
        return {
            "cagr": float(eq.iloc[-1] ** (ppy / n) - 1),
            "ann_vol": float(std * np.sqrt(ppy)),
            "sharpe": float((self.net.mean() - rf_daily) / std * np.sqrt(ppy)) if std > 0 else float("nan"),
            "max_drawdown": float((eq / eq.cummax() - 1).min()),
            "avg_annual_turnover": float(self.turnover.mean() * ppy),
            "total_costs": float(self.costs.sum()),
        }


def run_backtest(
    prices: pd.DataFrame,
    weights: pd.DataFrame,
    costs: IndiaDeliveryCosts = IndiaDeliveryCosts(),
    exec_lag: int = 1,
) -> BacktestResult:
    if exec_lag < 0:
        raise ValueError("exec_lag must be >= 0")
    unknown = [c for c in weights.columns if c not in prices.columns]
    if unknown:
        raise ValueError(f"weights reference symbols with no prices: {', '.join(map(str, unknown))}")

    off = weights.index.difference(prices.index)
    if len(off):
        raise ValueError(
            f"weight dates not on the price calendar: {', '.join(str(d)[:10] for d in off[:5])}"
            " (weights must be daily rows on trading days; forward-fill a rebalance schedule)"
        )

    r = prices / prices.shift(1) - 1  # no forward-fill: a missing price stays missing
    w = weights.reindex(index=prices.index, columns=prices.columns).fillna(0.0)
    if (w < 0).any().any():
        raise ValueError("long-only engine: weights must be >= 0")
    over = w.sum(axis=1) > 1 + 1e-9
    if over.any():
        raise ValueError(f"weights sum above 1 on {over.idxmax().date()} (long-only, remainder is cash)")

    w = w.shift(exec_lag).fillna(0.0)  # fill date
    held = w.shift(1).fillna(0.0)
    bad = (held > 0) & r.isna()
    if bad.any().any():
        date = bad.any(axis=1).idxmax()
        syms = [c for c in bad.columns if bad.at[date, c]]
        raise ValueError(f"holding {', '.join(syms)} on {date.date()} but its price/return is missing")

    rr = r.fillna(0.0)
    gross = (held * rr).sum(axis=1)
    drift = (held * (1 + rr)).div(1 + gross, axis=0)  # pre-rebalance weights at close t
    delta = w - drift
    buys = delta.clip(lower=0).sum(axis=1)
    sells = (-delta).clip(lower=0).sum(axis=1)
    cost = buys * costs.rate("buy") + sells * costs.rate("sell")
    return BacktestResult(gross=gross, net=gross - cost, turnover=buys + sells, costs=cost)
