"""Numbers behind the README's explanatory charts."""

from typing import Any

import numpy as np
import pandas as pd

from .data import DataError
from .model import Array, OutlookModel
from .outlook import FREEZING_F, HOT_F

FADE_DAYS = range(1, 11)
MIN_BIN = 100
EXAMPLE_DAYS = 10
WARM_SPELL_F = 10


def carried_over(daily: pd.DataFrame, years: range) -> list[float]:
    """Share of an unusual high still expected 1, 2, ... days later, measured on ``years``."""
    parts = []
    for year in years:
        model = OutlookModel(daily[daily.index < f"{year}-01-01"], (1,))
        actual = daily.loc[f"{year}-01-01" : f"{year}-12-31", "tmax"]
        parts.append(actual - model.normal(pd.DatetimeIndex(actual.index), "tmax"))
    departure = pd.concat(parts)
    shares = []
    for days in FADE_DAYS:
        pair = pd.DataFrame({"now": departure, "later": departure.shift(-days)}).dropna()
        shares.append(float(np.polyfit(pair["now"], pair["later"], 1)[0]))
    return shares


def reliability(rows: pd.DataFrame) -> dict[str, list[dict[str, float]]]:
    """How often the event happened, grouped by the next-day chance that was given."""
    result = {}
    for label, target, threshold in (("frost", "tmin", FREEZING_F), ("heat", "tmax", HOT_F)):
        group = rows[(rows["target"] == target) & (rows["lead"] == 1)]
        actual = group["actual"]
        event = actual >= threshold if label == "heat" else actual <= threshold
        bins = np.minimum((group["chance"] * 10).astype(int), 9)
        table = pd.DataFrame({"chance": group["chance"], "happened": event}).groupby(bins)
        result[label] = [
            {
                "chance": round(float(part["chance"].mean()), 3),
                "happened": round(float(part["happened"].mean()), 3),
                "days": len(part),
            }
            for _, part in table
            if len(part) >= MIN_BIN
        ]
    return result


def example(city: str, daily: pd.DataFrame, year: int) -> dict[str, Any]:
    """Outlook issued during a warm spell, next to what followed.

    Of the year's days at least ``WARM_SPELL_F`` above normal, this picks the one whose average
    miss was the median, so the example is neither the best nor the worst.
    """
    leads = tuple(range(1, EXAMPLE_DAYS + 1))
    model = OutlookModel(daily[daily.index < f"{year}-01-01"], leads)
    days = pd.date_range(f"{year}-01-10", f"{year}-12-20")
    actual = daily["tmax"]
    predicted = np.column_stack(
        [model.predict(daily, days + pd.Timedelta(days=n), "tmax", n) for n in leads]
    )
    followed = np.column_stack(
        [actual.reindex(days + pd.Timedelta(days=n)).to_numpy(np.float64) for n in leads]
    )
    miss = np.abs(predicted - followed).mean(axis=1)
    departure = actual.reindex(days).to_numpy(np.float64) - model.normal(days, "tmax")
    warm = np.flatnonzero((departure >= WARM_SPELL_F) & np.isfinite(miss))
    if warm.size == 0:
        raise DataError(f"No warm spell in {city} in {year} to use as an example")
    chosen = int(warm[np.argsort(miss[warm])[(warm.size - 1) // 2]])

    window = pd.date_range(days[chosen] - pd.Timedelta(days=7), periods=8 + EXAMPLE_DAYS)
    ranges = np.array(
        [
            np.quantile(model.scenarios(value, when, "tmax", lead), [0.1, 0.9])
            for value, when, lead in zip(predicted[chosen], window[8:], leads, strict=True)
        ]
    )
    return {
        "city": city,
        "issued": str(days[chosen].date()),
        "dates": [str(d.date()) for d in window],
        "actual_high_f": _listed(actual.reindex(window).to_numpy(np.float64)),
        "normal_high_f": _listed(model.normal(window, "tmax")),
        "outlook_high_f": _listed(predicted[chosen]),
        "lower_f": _listed(ranges[:, 0]),
        "upper_f": _listed(ranges[:, 1]),
    }


def _listed(values: Array) -> list[float]:
    return [round(float(v), 1) for v in values]
