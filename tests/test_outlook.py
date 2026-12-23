from datetime import date

import numpy as np
import pandas as pd
import pytest
from statsmodels.tsa.statespace.sarimax import SARIMAX

from snapback.arima import ORDER, arima_departures
from snapback.backtest import LEADS, replay, replay_energy, summarise
from snapback.data import DataError
from snapback.model import OutlookModel
from snapback.outlook import build_outlook


@pytest.fixture(scope="module")
def rows(daily):
    return replay("test", daily, range(2021, 2023))


def test_future_readings_never_influence_a_prediction(daily):
    model = OutlookModel(daily[daily.index < "2022-01-01"], (3,))
    target = pd.DatetimeIndex(["2022-06-10"])
    changed = daily.copy()
    changed.loc["2022-06-08":] += 40
    before = model.predict(daily, target, "tmax", 3)
    assert model.predict(changed, target, "tmax", 3) == before
    changed.loc["2022-06-07"] += 40
    assert model.predict(changed, target, "tmax", 3) != before


def test_replay_trains_only_on_earlier_years(daily, rows):
    changed = daily.copy()
    changed.loc["2022-01-01":] += 40
    again = replay("test", changed, range(2021, 2022))
    first_year = rows[rows["date"].dt.year == 2021].reset_index(drop=True)
    pd.testing.assert_frame_equal(again, first_year)


def test_summary_recovers_known_behaviour(daily, rows):
    summary = summarise(rows, replay_energy("test", daily, range(2021, 2023)))
    by_lead = {row["lead_days"]: row for row in summary["by_lead"]}
    assert tuple(by_lead) == LEADS
    next_day = by_lead[1]["average_miss_f"]
    assert next_day["outlook"] < next_day["last"]
    assert next_day["outlook"] < 0.85 * next_day["normal"]
    energy = by_lead[1]["average_miss_degree_days"]
    assert energy["outlook"] < min(energy["last"], energy["normal"])
    # With no memory left after three weeks, the outlook settles on the seasonal normal.
    far = by_lead[21]["average_miss_f"]
    assert far["outlook"] == pytest.approx(far["normal"], rel=0.03)
    assert all(0.75 < row["range_80_coverage"] < 0.85 for row in by_lead.values())


def test_outlook_values_are_consistent(daily):
    days = build_outlook(daily, date(2023, 1, 1), 7)
    assert [d.date.day for d in days] == list(range(1, 8))
    for d in days:
        assert d.low_f < d.high_f
        assert d.high_range_f[0] < d.high_f < d.high_range_f[1]
        assert 0 <= d.frost_chance <= 1
        assert d.heat_chance == 0
        assert d.heating_degree_days > 0


def test_outlook_never_starts_before_the_last_reading(daily):
    assert build_outlook(daily, date(2020, 1, 1), 1)[0].date == date(2023, 1, 1)


def test_stale_readings_are_refused(daily):
    with pytest.raises(DataError, match="Last reading is 2022-12-31"):
        build_outlook(daily, date(2023, 3, 1), 7)


def test_incomplete_recent_readings_are_refused(daily):
    gap = daily.copy()
    gap.loc["2022-12-30"] = np.nan
    with pytest.raises(DataError, match="incomplete"):
        build_outlook(gap, date(2023, 1, 1), 1)


def test_short_history_is_refused(daily):
    with pytest.raises(DataError, match="usable days"):
        build_outlook(daily.tail(200), date(2023, 1, 1), 1)


def test_arima_matches_statsmodels_and_never_sees_the_future(daily):
    departure = daily["tmax"] - daily["tmax"].mean()
    train_end = pd.Timestamp("2021-12-31")
    ours = arima_departures(departure, train_end, (1, 7))

    train = departure[(departure.index > "2006-12-31") & (departure.index <= train_end)]
    theirs = SARIMAX(train.to_numpy(), order=ORDER).fit(disp=False).forecast(7)
    assert ours[1]["2022-01-01"] == pytest.approx(theirs[0], abs=1e-6)
    assert ours[7]["2022-01-07"] == pytest.approx(theirs[6], abs=1e-6)

    changed = departure.copy()
    changed["2022-06-04":] += 40
    again = arima_departures(changed, train_end, (7,))
    assert again[7]["2022-06-10"] == ours[7]["2022-06-10"]
    assert again[7]["2022-06-11"] != ours[7]["2022-06-11"]
