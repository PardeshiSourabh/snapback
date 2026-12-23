"""Download, cache and clean daily station records from NOAA GHCN-Daily."""

import http.client
import os
import tempfile
import time
import urllib.request
from pathlib import Path

import pandas as pd

BASE_URL = "https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station"
CACHE_MAX_AGE_SECONDS = 12 * 3600
FIRST_YEAR = 2000


class DataError(RuntimeError):
    """The records needed for an outlook are missing or unusable."""


def default_cache_dir() -> Path:
    root = os.environ.get("XDG_CACHE_HOME")
    return (Path(root) if root else Path.home() / ".cache") / "snapback"


def fetch(station_id: str, cache_dir: Path, attempts: int = 3) -> Path:
    """Return a local copy of the station file, downloading it when absent or old."""
    path = cache_dir / f"{station_id}.csv"
    if path.exists() and time.time() - path.stat().st_mtime < CACHE_MAX_AGE_SECONDS:
        return path

    cache_dir.mkdir(parents=True, exist_ok=True)
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(f"{BASE_URL}/{station_id}.csv", timeout=60) as response:
                body = response.read()
            break
        except (OSError, http.client.HTTPException) as error:
            if attempt == attempts - 1:
                raise DataError(f"Could not download station {station_id}: {error}") from error
            time.sleep(2**attempt)

    # Rename into place so an interrupted run never leaves a partial file in the cache.
    with tempfile.NamedTemporaryFile(dir=cache_dir, delete=False) as handle:
        handle.write(body)
    os.replace(handle.name, path)
    return path


def load(path: Path) -> pd.DataFrame:
    """Parse a station file into one row per calendar day with tmax and tmin in Fahrenheit.

    Readings that failed NOAA's quality checks are dropped. Missing days stay as gaps (NaN)
    so that "yesterday" always means the previous calendar day.
    """
    raw = pd.read_csv(
        path,
        usecols=["DATE", "ELEMENT", "DATA_VALUE", "Q_FLAG"],
        dtype={"DATE": str, "ELEMENT": str, "Q_FLAG": str},
    )
    raw = raw[
        raw["ELEMENT"].isin(["TMAX", "TMIN"])
        & raw["Q_FLAG"].isna()
        & (raw["DATE"] >= f"{FIRST_YEAR}0101")
    ]
    if raw.empty:
        raise DataError(f"No usable temperature readings in {path}")
    raw["DATE"] = pd.to_datetime(raw["DATE"], format="%Y%m%d")
    daily = raw.pivot(index="DATE", columns="ELEMENT", values="DATA_VALUE")
    daily = daily.reindex(columns=["TMAX", "TMIN"]) / 10 * 9 / 5 + 32
    return _clean(daily.rename(columns={"TMAX": "tmax", "TMIN": "tmin"}))


def add_readings(daily: pd.DataFrame, path: Path) -> pd.DataFrame:
    """Overlay local readings from a CSV with columns date, tmax, tmin (Fahrenheit)."""
    try:
        local = pd.read_csv(path, parse_dates=["date"]).set_index("date")[["tmax", "tmin"]]
        local = local.astype(float)
        if not isinstance(local.index, pd.DatetimeIndex) or local.index.hasnans:
            raise ValueError("unreadable date")
        if local.index.has_duplicates:
            raise ValueError("duplicate date")
    except (KeyError, ValueError, OSError) as error:
        raise DataError(f"{path} must have columns date, tmax, tmin: {error}") from error
    if (local["tmax"] < local["tmin"]).any():
        raise DataError(f"{path} has a day whose high is below its low")
    return _clean(local.combine_first(daily))


def _clean(daily: pd.DataFrame) -> pd.DataFrame:
    daily = daily.where(~(daily["tmax"] < daily["tmin"]))
    complete = daily.dropna(subset=["tmax", "tmin"]).index
    if complete.empty:
        raise DataError("No day has both a high and a low reading")
    daily = daily.reindex(pd.date_range(daily.index.min(), complete.max(), name="date"))
    daily["tmean"] = (daily["tmax"] + daily["tmin"]) / 2
    return daily
