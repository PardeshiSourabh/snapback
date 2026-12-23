"""Turn the model into the day-by-day numbers people plan with."""

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from .data import DataError
from .model import MAX_LEAD, OutlookModel

FREEZING_F = 32.0
HOT_F = 90.0
DEGREE_DAY_BASE_F = 65.0


@dataclass(frozen=True)
class DayOutlook:
    date: date
    days_since_last_reading: int
    high_f: float
    low_f: float
    high_range_f: tuple[float, float]
    low_range_f: tuple[float, float]
    normal_high_f: float
    normal_low_f: float
    frost_chance: float
    heat_chance: float
    heating_degree_days: float
    cooling_degree_days: float


def build_outlook(
    daily: pd.DataFrame, start: date, days: int, hot_f: float = HOT_F
) -> list[DayOutlook]:
    """Outlook for ``days`` days from ``start``, or from the day after the last reading."""
    if days < 1:
        raise DataError("Ask for at least one day")
    last = pd.Timestamp(daily.index.max())
    first = max(pd.Timestamp(start), last + pd.Timedelta(days=1))
    leads = tuple(range((first - last).days, (first - last).days + days))
    if leads[-1] > MAX_LEAD:
        raise DataError(
            f"Last reading is {last.date()}; outlooks reach {MAX_LEAD} days past it. "
            "Ask for fewer days or supply newer readings."
        )
    model = OutlookModel(daily, leads)
    return [_day(model, daily, last + pd.Timedelta(days=lead), lead, hot_f) for lead in leads]


def _day(
    model: OutlookModel, daily: pd.DataFrame, when: pd.Timestamp, lead: int, hot_f: float
) -> DayOutlook:
    dates = pd.DatetimeIndex([when])
    centre = {n: float(model.predict(daily, dates, n, lead)[0]) for n in ("tmax", "tmin", "tmean")}
    if not np.isfinite(list(centre.values())).all():
        raise DataError("The last three days of readings are incomplete")
    high, low, mean = (model.scenarios(centre[n], when, n, lead) for n in ("tmax", "tmin", "tmean"))
    return DayOutlook(
        date=when.date(),
        days_since_last_reading=lead,
        high_f=round(centre["tmax"], 1),
        low_f=round(centre["tmin"], 1),
        high_range_f=_range(high),
        low_range_f=_range(low),
        normal_high_f=round(float(model.normal(dates, "tmax")[0]), 1),
        normal_low_f=round(float(model.normal(dates, "tmin")[0]), 1),
        frost_chance=round(float(np.mean(low <= FREEZING_F)), 3),
        heat_chance=round(float(np.mean(high >= hot_f)), 3),
        heating_degree_days=round(float(np.mean(np.maximum(0, DEGREE_DAY_BASE_F - mean))), 1),
        cooling_degree_days=round(float(np.mean(np.maximum(0, mean - DEGREE_DAY_BASE_F))), 1),
    )


def _range(values: np.ndarray) -> tuple[float, float]:
    low, high = np.quantile(values, [0.1, 0.9])
    return round(float(low), 1), round(float(high), 1)
