import http.client
import io
import os
import urllib.error

import pandas as pd
import pytest

from snapback import data
from snapback.data import DataError, add_readings, fetch, load

HEADER = "ID,DATE,ELEMENT,DATA_VALUE,M_FLAG,Q_FLAG,S_FLAG,OBS_TIME\n"


def station_file(tmp_path, *rows):
    path = tmp_path / "station.csv"
    path.write_text(HEADER + "".join(f"X,{row},2400\n" for row in rows))
    return path


def test_load_converts_units_and_keeps_missing_days_as_gaps(tmp_path):
    path = station_file(
        tmp_path,
        "20240101,TMAX,100,,,W",
        "20240101,TMIN,0,,,W",
        "20240103,TMAX,200,,,W",
        "20240103,TMIN,100,,,W",
    )
    daily = load(path)
    assert list(daily.loc["2024-01-01"]) == [50, 32, 41]
    assert len(daily) == 3
    assert daily.loc["2024-01-02"].isna().all()


def test_load_drops_flagged_and_impossible_readings(tmp_path):
    path = station_file(
        tmp_path,
        "20240101,TMAX,100,,,W",
        "20240101,TMIN,0,,,W",
        "20240102,TMAX,900,,X,W",
        "20240102,TMIN,0,,,W",
        "20240103,TMAX,0,,,W",
        "20240103,TMIN,100,,,W",
        "20240104,TMAX,100,,,W",
        "20240104,TMIN,50,,,W",
    )
    daily = load(path)
    assert pd.isna(daily.loc["2024-01-02", "tmax"])
    assert daily.loc["2024-01-03"].isna().all()


def test_load_ends_on_last_complete_day(tmp_path):
    path = station_file(
        tmp_path, "20240101,TMAX,100,,,W", "20240101,TMIN,0,,,W", "20240102,TMAX,100,,,W"
    )
    assert load(path).index.max() == pd.Timestamp("2024-01-01")


def test_load_rejects_file_without_temperatures(tmp_path):
    with pytest.raises(DataError, match="No usable"):
        load(station_file(tmp_path, "20240101,PRCP,10,,,W"))


def test_local_readings_extend_and_override(tmp_path, daily):
    path = tmp_path / "local.csv"
    path.write_text("date,tmax,tmin\n2022-12-31,40,20\n2023-01-01,50,30\n")
    merged = add_readings(daily, path)
    assert merged.loc["2022-12-31", "tmax"] == 40
    assert merged.loc["2023-01-01", "tmean"] == 40
    assert merged.loc["2022-12-30", "tmax"] == daily.loc["2022-12-30", "tmax"]


@pytest.mark.parametrize(
    "text",
    [
        "day,tmax,tmin\n2023-01-01,50,30\n",
        "date,tmax,tmin\n2023-01-01,30,50\n",
        "date,tmax,tmin\nsoon,50,30\n",
        "date,tmax,tmin\n2023-01-01,warm,30\n",
        "date,tmax,tmin\n2023-01-01,50,30\n2023-01-01,51,30\n",
    ],
)
def test_bad_local_readings_are_rejected(tmp_path, daily, text):
    path = tmp_path / "local.csv"
    path.write_text(text)
    with pytest.raises(DataError):
        add_readings(daily, path)


def test_fetch_retries_then_uses_cache_until_it_is_old(tmp_path, monkeypatch):
    calls = []

    def urlopen(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise urllib.error.URLError("temporary")
        return io.BytesIO(b"body")

    monkeypatch.setattr(data.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(data.time, "sleep", lambda _: None)
    path = fetch("X", tmp_path)
    assert path.read_bytes() == b"body"
    fetch("X", tmp_path)
    assert len(calls) == 2
    os.utime(path, (0, 0))
    fetch("X", tmp_path)
    assert len(calls) == 3
    assert [p.name for p in tmp_path.iterdir()] == ["X.csv"]


@pytest.mark.parametrize(
    "failure", [urllib.error.URLError("offline"), http.client.IncompleteRead(b"offline")]
)
def test_fetch_reports_failure(tmp_path, monkeypatch, failure):
    def urlopen(url, timeout):
        raise failure

    monkeypatch.setattr(data.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(data.time, "sleep", lambda _: None)
    with pytest.raises(DataError, match="Could not download"):
        fetch("X", tmp_path)
