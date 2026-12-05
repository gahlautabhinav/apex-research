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

    def periods_per_year(self) -> float:
        """Rows per calendar year, measured from the index (NSE has ~247.5, incl. weekend special sessions)."""
        idx = self.net.index
        if isinstance(idx, pd.DatetimeIndex) and len(idx) > 1 and idx[-1] > idx[0]:
            return (len(idx) - 1) / ((idx[-1] - idx[0]).days / 365.25)
        return 252.0

    def summary(self, periods_per_year: float | None = None, rf_annual: float = 0.0) -> dict:
        """CAGR, volatility, Sharpe and turnover annualised on calendar time unless periods_per_year is given."""
        n = len(self.net)
        ppy = periods_per_year or self.periods_per_year()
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
    rebalance: pd.DatetimeIndex | None = None,
) -> BacktestResult:
    """Simulate a long-only portfolio.

    Without `rebalance`, every weight row is a target, so the portfolio is traded back to
    target daily. With `rebalance` (decision dates on the price calendar), only those rows
    are targets; between fills the holdings drift with prices and nothing is traded.
    """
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

    w = weights.reindex(index=prices.index, columns=prices.columns).fillna(0.0)
    if (w < 0).any().any():
        raise ValueError("long-only engine: weights must be >= 0")
    over = w.sum(axis=1) > 1 + 1e-9
    if over.any():
        raise ValueError(f"weights sum above 1 on {str(over.idxmax())[:10]} (long-only, remainder is cash)")

    dates = prices.index
    if rebalance is None:
        decision_pos = range(len(dates))
    else:
        off_r = pd.DatetimeIndex(rebalance).difference(dates)
        if len(off_r):
            raise ValueError(f"rebalance dates not on the price calendar: {', '.join(str(d)[:10] for d in off_r[:5])}")
        decision_pos = [dates.get_loc(d) for d in pd.DatetimeIndex(rebalance)]
    fills = {i + exec_lag: w.iloc[i].to_numpy() for i in decision_pos if i + exec_lag < len(dates)}

    r = (prices / prices.shift(1) - 1).to_numpy()  # no forward-fill: a missing price stays missing
    buy_rate, sell_rate = costs.rate("buy"), costs.rate("sell")
    n, m = r.shape
    gross, net, turnover, cost = (np.zeros(n) for _ in range(4))
    cur = np.zeros(m)  # weights held over day t, set at the close of day t-1
    for t in range(n):
        held = cur > 0
        bad = held & np.isnan(r[t])
        if bad.any():
            syms = [str(c) for c, b in zip(prices.columns, bad) if b]
            raise ValueError(f"holding {', '.join(syms)} on {str(dates[t])[:10]} but its price/return is missing")
        rt = np.where(held, r[t], 0.0)
        g = float(cur @ rt)
        drift = cur * (1 + rt) / (1 + g) if held.any() else cur
        target = fills.get(t, drift)
        delta = target - drift
        b, s_ = delta.clip(min=0).sum(), (-delta).clip(min=0).sum()
        gross[t], turnover[t] = g, b + s_
        cost[t] = b * buy_rate + s_ * sell_rate
        net[t] = (1 + g) * (1 - cost[t]) - 1  # costs are a fraction of end-of-day value
        cur = target
    mk = lambda a: pd.Series(a, index=dates)
    return BacktestResult(gross=mk(gross), net=mk(net), turnover=mk(turnover), costs=mk(cost))
