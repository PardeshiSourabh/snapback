"""Temperature model: seasonal normal plus a fading share of the recent departure from it.

1. The seasonal normal is a smooth yearly curve fitted to past readings.
2. For each lead time (days since the last reading), a linear regression learns how much of
   the last three days' departure from normal carries forward.
3. The spread comes from the model's own misses on held-back years, taken from the same time
   of year. Quantiles and event probabilities are read from that spread.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd

from .data import DataError

Array = npt.NDArray[np.float64]

TARGETS = ("tmax", "tmin", "tmean")
MAX_LEAD = 21
TRAIN_YEARS = 15
CALIBRATION_YEARS = 3
SEASON_HALF_WIDTH = 45
HARMONICS = 3
LAGS = 3
MIN_ROWS = 365


def _day_of_year(dates: pd.DatetimeIndex) -> Array:
    return np.asarray(dates.day_of_year, dtype=np.float64)


def _season_terms(dates: pd.DatetimeIndex) -> Array:
    angle = 2 * np.pi * _day_of_year(dates) / 365.25
    waves = [f(k * angle) for k in range(1, HARMONICS + 1) for f in (np.sin, np.cos)]
    return np.column_stack([np.ones(len(dates)), *waves])


def _least_squares(x: Array, y: Array) -> Array:
    keep = np.isfinite(y) & np.isfinite(x).all(axis=1)
    if keep.sum() < MIN_ROWS:
        raise DataError(f"Only {keep.sum()} usable days of history; need {MIN_ROWS}")
    return np.asarray(np.linalg.lstsq(x[keep], y[keep], rcond=None)[0], dtype=np.float64)


@dataclass(frozen=True)
class _Coefficients:
    normal: dict[str, Array]
    carry: dict[tuple[str, int], Array]


def _features(daily: pd.DataFrame, normal: dict[str, Array]) -> pd.DataFrame:
    season = _season_terms(pd.DatetimeIndex(daily.index))
    lagged = {
        f"{name}_{lag}": (daily[name] - season @ normal[name]).shift(lag)
        for name in ("tmax", "tmin")
        for lag in range(LAGS)
    }
    return pd.DataFrame(lagged, index=daily.index).assign(intercept=1.0)


def _fit(daily: pd.DataFrame, leads: tuple[int, ...]) -> _Coefficients:
    season = _season_terms(pd.DatetimeIndex(daily.index))
    normal = {name: _least_squares(season, daily[name].to_numpy(np.float64)) for name in TARGETS}
    features = _features(daily, normal)
    carry = {
        (name, lead): _least_squares(
            features.shift(lead).to_numpy(np.float64),
            daily[name].to_numpy(np.float64) - season @ normal[name],
        )
        for name in TARGETS
        for lead in leads
    }
    return _Coefficients(normal, carry)


def _predict(
    fit: _Coefficients, features: pd.DataFrame, dates: pd.DatetimeIndex, name: str, lead: int
) -> Array:
    """Predict ``name`` for ``dates`` using only readings up to ``lead`` days earlier."""
    known = features.reindex(dates - pd.Timedelta(days=lead)).to_numpy(np.float64)
    result: Array = _season_terms(dates) @ fit.normal[name] + known @ fit.carry[name, lead]
    return result


class OutlookModel:
    def __init__(self, history: pd.DataFrame, leads: tuple[int, ...]) -> None:
        """Fit on the most recent ``TRAIN_YEARS`` of ``history``; nothing later is seen."""
        end = history.index.max()
        window = history[history.index > end - pd.DateOffset(years=TRAIN_YEARS)]
        split = end - pd.DateOffset(years=CALIBRATION_YEARS)

        early = _fit(window[window.index <= split], leads)
        held_back = window[window.index > split]
        dates = pd.DatetimeIndex(held_back.index)
        features = _features(window, early.normal)
        season = _season_terms(dates)
        self._miss_day = _day_of_year(dates)
        self._misses = {
            (name, lead): held_back[name].to_numpy(np.float64)
            - _predict(early, features, dates, name, lead)
            for name in TARGETS
            for lead in leads
        }
        self._normal_misses = {
            name: held_back[name].to_numpy(np.float64) - season @ early.normal[name]
            for name in TARGETS
        }
        self._fit = _fit(window, leads)

    def normal(self, dates: pd.DatetimeIndex, name: str) -> Array:
        result: Array = _season_terms(dates) @ self._fit.normal[name]
        return result

    def predict(self, daily: pd.DataFrame, dates: pd.DatetimeIndex, name: str, lead: int) -> Array:
        return _predict(self._fit, _features(daily, self._fit.normal), dates, name, lead)

    def scenarios(self, centre: float, date: pd.Timestamp, name: str, lead: int | None) -> Array:
        """Plausible values around ``centre``; ``lead=None`` uses the seasonal-normal spread."""
        misses = self._normal_misses[name] if lead is None else self._misses[name, lead]
        gap = np.abs(self._miss_day - date.day_of_year)
        nearby = misses[np.minimum(gap, 365.25 - gap) <= SEASON_HALF_WIDTH]
        nearby = nearby[np.isfinite(nearby)]
        if nearby.size == 0:
            raise DataError(f"No past misses near {date.date()} to estimate uncertainty from")
        result: Array = centre + nearby
        return result
