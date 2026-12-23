"""ARIMA rival for the backtest, run on the same departures from the seasonal normal."""

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .model import TRAIN_YEARS, Array

# Lowest average BIC across all cities on 2015-2020, before the first scored year.
ORDER = (1, 0, 1)


def arima_departures(
    departure: "pd.Series[float]", train_end: pd.Timestamp, leads: tuple[int, ...]
) -> dict[int, "pd.Series[float]"]:
    """Forecast departures from normal at each lead, indexed by the date being forecast.

    Coefficients come only from the ``TRAIN_YEARS`` up to ``train_end``. Each forecast then uses
    readings up to ``lead`` days before its date.
    """
    start = train_end - pd.DateOffset(years=TRAIN_YEARS)
    series = departure[departure.index > start]
    train = series[series.index <= train_end].to_numpy(np.float64)
    fitted = SARIMAX(train, order=ORDER).fit(disp=False)
    state = fitted.apply(series.to_numpy(np.float64), refit=False).filter_results

    # Column t holds the state expected for day t given readings up to day t - 1.
    expected: Array = state.predicted_state[:, 1:]
    design, transition = state.design[:, :, 0], state.transition[:, :, 0]
    return {
        lead: pd.Series(
            (design @ np.linalg.matrix_power(transition, lead - 1) @ expected)[0],
            index=pd.DatetimeIndex(series.index) + pd.Timedelta(days=lead),
        )
        for lead in leads
    }
