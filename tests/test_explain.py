import pandas as pd
import pytest

from snapback.data import DataError
from snapback.explain import carried_over, example, reliability


def test_carried_over_recovers_the_simulated_fade(daily):
    smooth = daily.assign(tmax=daily["tmean"] + 10, tmin=daily["tmean"] - 10)
    shares = carried_over(smooth, range(2020, 2023))
    # The simulated weather keeps 0.7 of its departure each day.
    assert shares[0] == pytest.approx(0.7, abs=0.05)
    assert shares[1] == pytest.approx(0.49, abs=0.07)


def test_reliability_counts_events_and_skips_thin_groups():
    frost = pd.DataFrame(
        {"target": "tmin", "lead": 1, "chance": 0.25, "actual": [30.0] * 50 + [40.0] * 150}
    )
    thin = frost.head(10).assign(chance=0.95)
    heat = frost.assign(target="tmax", actual=[90.0] * 100 + [80.0] * 100)
    result = reliability(pd.concat([frost, thin, heat], ignore_index=True))
    assert result["frost"] == [{"chance": 0.25, "happened": 0.25, "days": 200}]
    assert result["heat"] == [{"chance": 0.25, "happened": 0.5, "days": 200}]


def test_example_shows_a_warm_spell_and_ten_days_after(daily):
    shown = example("test", daily, 2022)
    assert shown["dates"][7] == shown["issued"]
    assert shown["actual_high_f"][7] - shown["normal_high_f"][7] >= 10
    assert len(shown["dates"]) == 18
    assert len(shown["outlook_high_f"]) == len(shown["lower_f"]) == len(shown["upper_f"]) == 10
    issued = pd.Timestamp(shown["issued"])
    assert shown["actual_high_f"][8] == round(daily["tmax"][issued + pd.Timedelta(days=1)], 1)


def test_example_needs_a_warm_spell(daily):
    calm = daily.assign(tmax=60.0, tmin=40.0, tmean=50.0)
    with pytest.raises(DataError, match="No warm spell"):
        example("test", calm, 2022)
