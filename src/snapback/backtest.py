"""Replay past years as if live, and score the outlook against simpler and rival methods.

Each test year is predicted by a model fitted only on earlier years. The simple rules
are "same as the last reading" and "normal for the time of year". The rival is ARIMA.
"""

from typing import Any

import numpy as np
import pandas as pd

from .arima import arima_departures
from .model import Array, OutlookModel
from .outlook import DEGREE_DAY_BASE_F, FREEZING_F, HOT_F

LEADS = (1, 2, 3, 5, 7, 10, 14, 21)
ALERT_CHANCE = 0.3
METHODS = ("outlook", "arima", "normal", "last")


def replay(city: str, daily: pd.DataFrame, years: range) -> pd.DataFrame:
    """One row per city, date, lead and target, with predictions next to what happened."""
    frames = []
    for year in years:
        model = OutlookModel(daily[daily.index < f"{year}-01-01"], LEADS)
        dates = pd.DatetimeIndex(daily.loc[f"{year}-01-01" : f"{year}-12-31"].index)
        for name, threshold, is_event in (
            ("tmax", HOT_F, np.greater_equal),
            ("tmin", FREEZING_F, np.less_equal),
        ):
            normal = model.normal(dates, name)
            every_day = pd.DatetimeIndex(daily.index)
            arima = arima_departures(
                daily[name] - model.normal(every_day, name),
                pd.Timestamp(year - 1, 12, 31),
                LEADS,
            )
            normal_chance = [
                np.mean(is_event(model.scenarios(c, d, name, None), threshold))
                for c, d in zip(normal, dates, strict=True)
            ]
            for lead in LEADS:
                predicted = model.predict(daily, dates, name, lead)
                spread = [
                    model.scenarios(c, d, name, lead) for c, d in zip(predicted, dates, strict=True)
                ]
                bounds = np.array([np.quantile(s, [0.1, 0.9]) for s in spread])
                frames.append(
                    pd.DataFrame(
                        {
                            "city": city,
                            "date": dates,
                            "target": name,
                            "lead": lead,
                            "actual": daily[name].reindex(dates).to_numpy(),
                            "outlook": predicted,
                            "arima": normal + arima[lead].reindex(dates).to_numpy(),
                            "normal": normal,
                            "last": daily[name].shift(lead).reindex(dates).to_numpy(),
                            "lower": bounds[:, 0],
                            "upper": bounds[:, 1],
                            "chance": [np.mean(is_event(s, threshold)) for s in spread],
                            "normal_chance": normal_chance,
                        }
                    )
                )
    # Score every method on the same days.
    return pd.concat(frames, ignore_index=True).dropna()


def replay_energy(city: str, daily: pd.DataFrame, years: range) -> pd.DataFrame:
    """Like ``replay``, for daily degree days (heating plus cooling)."""
    frames = []
    for year in years:
        model = OutlookModel(daily[daily.index < f"{year}-01-01"], LEADS)
        dates = pd.DatetimeIndex(daily.loc[f"{year}-01-01" : f"{year}-12-31"].index)

        def expected(
            centre: Array, lead: int | None, model: OutlookModel = model, dates: Any = dates
        ) -> list[float]:
            return [
                float(np.mean(np.abs(model.scenarios(c, d, "tmean", lead) - DEGREE_DAY_BASE_F)))
                for c, d in zip(centre, dates, strict=True)
            ]

        actual = (daily["tmean"] - DEGREE_DAY_BASE_F).abs()
        normal = expected(model.normal(dates, "tmean"), None)
        for lead in LEADS:
            frames.append(
                pd.DataFrame(
                    {
                        "city": city,
                        "lead": lead,
                        "actual": actual.reindex(dates).to_numpy(),
                        "outlook": expected(model.predict(daily, dates, "tmean", lead), lead),
                        "normal": normal,
                        "last": actual.shift(lead).reindex(dates).to_numpy(),
                    }
                )
            )
    return pd.concat(frames, ignore_index=True).dropna()


def summarise(rows: pd.DataFrame, energy: pd.DataFrame) -> dict[str, Any]:
    by_lead = []
    for lead, group in rows.groupby("lead"):
        actual = group["actual"]
        energy_group = energy[energy["lead"] == lead]
        by_lead.append(
            {
                "lead_days": int(str(lead)),
                "average_miss_f": {
                    name: _round((group[name] - actual).abs().mean()) for name in METHODS
                },
                "average_miss_degree_days": {
                    name: _round((energy_group[name] - energy_group["actual"]).abs().mean())
                    for name in ("outlook", "normal", "last")
                },
                "range_80_coverage": _round(actual.between(group["lower"], group["upper"]).mean()),
                "frost": _alerts(group[group["target"] == "tmin"], frost=True),
                "heat": _alerts(group[group["target"] == "tmax"], frost=False),
            }
        )
    return {
        "first_date": str(rows["date"].min().date()),
        "last_date": str(rows["date"].max().date()),
        "cities": sorted(rows["city"].unique()),
        "predictions": len(rows),
        "alert_chance": ALERT_CHANCE,
        "by_lead": by_lead,
        "next_day_average_miss_f_by_city": {
            str(city): {name: _round((g[name] - g["actual"]).abs().mean()) for name in METHODS}
            for city, g in rows[rows["lead"] == LEADS[0]].groupby("city")
        },
    }


def _alerts(group: pd.DataFrame, frost: bool) -> dict[str, Any]:
    def event(values: "pd.Series[float]") -> "pd.Series[bool]":
        return values <= FREEZING_F if frost else values >= HOT_F

    happened = event(group["actual"])
    result: dict[str, Any] = {"events": int(happened.sum())}
    for label, alert in (
        ("outlook", group["chance"] >= ALERT_CHANCE),
        ("normal", group["normal_chance"] >= ALERT_CHANCE),
        ("last", event(group["last"])),
    ):
        hits = int((alert & happened).sum())
        result[label] = {
            "caught": _round(hits / max(int(happened.sum()), 1)),
            "false_alarm_share": _round(1 - hits / max(int(alert.sum()), 1)),
        }
    result["brier"] = {
        "outlook": _round(((group["chance"] - happened) ** 2).mean(), 4),
        "normal": _round(((group["normal_chance"] - happened) ** 2).mean(), 4),
    }
    return result


def _round(value: float, digits: int = 3) -> float:
    return round(float(value), digits)
