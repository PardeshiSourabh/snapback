import json

import pytest

from snapback import cli


@pytest.fixture(autouse=True)
def offline(monkeypatch, daily):
    monkeypatch.setattr(cli, "_load_city", lambda city, cache_dir: daily)


def test_json_output(capsys):
    arguments = ["forecast", "charlotte", "--start", "2023-01-01", "--days", "2", "--json"]
    assert cli.main(arguments) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["last_reading"] == "2022-12-31"
    assert [d["date"] for d in payload["days"]] == ["2023-01-01", "2023-01-02"]


def test_table_output(capsys):
    assert cli.main(["forecast", "charlotte", "--start", "2023-01-01", "--days", "2"]) == 0
    assert "Sun 2023-01-01" in capsys.readouterr().out


def test_errors_are_one_line_with_nonzero_exit(capsys):
    assert cli.main(["forecast", "charlotte", "--start", "2024-01-01"]) == 1
    assert capsys.readouterr().err.startswith("error: Last reading is")
