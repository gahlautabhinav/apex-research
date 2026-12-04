"""Market-model event study (MacKinlay 1997).

Abnormal return = asset - (alpha + beta * market), with alpha/beta fit by OLS on an
estimation window before each event, excluding days inside any event's window
so frequent events (e.g. RBI meetings) do not bias alpha/beta. Windows are in trading days
relative to day 0.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import statsmodels.api as sm


@dataclass
class EventStudyResult:
    car: pd.DataFrame            # index: relative day; columns: event dates actually used
    mean_car: pd.Series
    t_stat: float                # cross-sectional t of the final-day CAR
    n_events: int
    skipped: list[str] = field(default_factory=list)


def event_study(
    asset: pd.Series,
    market: pd.Series,
    event_dates: list[str],
    est_window: tuple[int, int] = (-250, -30),
    event_window: tuple[int, int] = (-5, 5),
) -> EventStudyResult:
    data = pd.concat({"asset": asset, "market": market}, axis=1).dropna()
    idx = data.index
    rel_days = list(range(event_window[0], event_window[1] + 1))
    cars, skipped = {}, []
    # positions covered by any event's window: excluded from every estimation sample,
    # so frequent events (e.g. RBI meetings ~6x/year) don't bias alpha/beta
    positions = [idx.searchsorted(pd.Timestamp(d)) for d in event_dates]
    contaminated = np.zeros(len(idx), dtype=bool)
    for p in positions:
        contaminated[max(p + event_window[0], 0) : min(p + event_window[1] + 1, len(idx))] = True

    for d in event_dates:
        pos = idx.searchsorted(pd.Timestamp(d))  # non-trading day -> next trading day
        lo, hi = pos + est_window[0], pos + event_window[1]
        if pos >= len(idx) or lo < 0 or hi >= len(idx):
            skipped.append(d)
            continue
        est_slice = slice(lo, pos + est_window[1] + 1)
        est = data.iloc[est_slice][~contaminated[est_slice]]
        fit = sm.OLS(est["asset"], sm.add_constant(est["market"])).fit()
        alpha, beta = fit.params["const"], fit.params["market"]
        win = data.iloc[pos + event_window[0] : hi + 1]
        ar = win["asset"] - (alpha + beta * win["market"])
        cars[idx[pos]] = pd.Series(ar.cumsum().to_numpy(), index=rel_days)

    if not cars:
        raise ValueError(f"no event had enough data around it; skipped: {skipped}")
    car = pd.DataFrame(cars)
    final = car.iloc[-1]
    n = len(final)
    t = float(final.mean() / (final.std(ddof=1) / np.sqrt(n))) if n > 1 else float("nan")
    return EventStudyResult(car=car, mean_car=car.mean(axis=1), t_stat=t, n_events=n, skipped=skipped)
