import numpy as np
import pandas as pd
import pytest


@pytest.fixture(scope="session")
def daily() -> pd.DataFrame:
    """Eighteen years of simulated weather: a yearly cycle plus day-to-day persistence."""
    rng = np.random.default_rng(7)
    dates = pd.date_range("2005-01-01", "2022-12-31", name="date")
    departure = np.zeros(len(dates))
    for i in range(1, len(dates)):
        departure[i] = 0.7 * departure[i - 1] + rng.normal(0, 5)
    mean = 55 - 25 * np.cos(2 * np.pi * dates.day_of_year / 365.25) + departure
    spread = rng.uniform(8, 12, len(dates))
    frame = pd.DataFrame({"tmax": mean + spread, "tmin": mean - spread}, index=dates)
    return frame.assign(tmean=mean)
