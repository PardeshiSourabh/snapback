"""Frost, heat and energy-demand outlooks for US cities."""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import date
from functools import partial
from pathlib import Path

import pandas as pd

from .data import DataError, add_readings, default_cache_dir, fetch, load
from .outlook import HOT_F, DayOutlook, build_outlook
from .stations import STATIONS

EXAMPLE_CITY = "charlotte"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="snapback", description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=default_cache_dir())
    commands = parser.add_subparsers(dest="command", required=True)

    forecast = commands.add_parser("forecast", help="outlook for one city")
    forecast.add_argument("city", choices=sorted(STATIONS))
    forecast.add_argument("--days", type=int, default=7)
    forecast.add_argument("--start", type=date.fromisoformat, default=None, help="YYYY-MM-DD")
    forecast.add_argument("--readings", type=Path, help="CSV of newer readings: date,tmax,tmin")
    forecast.add_argument("--hot", type=float, default=HOT_F, help="hot-day threshold in F")
    forecast.add_argument("--json", action="store_true", help="machine-readable output")

    backtest = commands.add_parser("backtest", help="score the method on past years")
    backtest.add_argument("--first-year", type=int, default=2021)
    backtest.add_argument("--last-year", type=int, default=2025)
    backtest.add_argument("--output", type=Path, default=Path("docs"))
    return parser


def _load_city(city: str, cache_dir: Path) -> pd.DataFrame:
    return load(fetch(STATIONS[city], cache_dir))


def _forecast(args: argparse.Namespace) -> None:
    daily = _load_city(args.city, args.cache_dir)
    if args.readings:
        daily = add_readings(daily, args.readings)
    days = build_outlook(daily, args.start or date.today(), args.days, args.hot)
    last = daily.index.max().date()
    if args.json:
        payload = {
            "city": args.city,
            "last_reading": last,
            "hot_threshold_f": args.hot,
            "days": [asdict(d) for d in days],
        }
        print(json.dumps(payload, default=str, indent=2))
    else:
        print(_table(args.city, last, args.hot, days))


def _table(city: str, last: date, hot_f: float, days: list[DayOutlook]) -> str:
    lines = [
        f"{city}: last reading {last}",
        f"{'date':<16}{'high (likely range)':<22}{'low (likely range)':<22}"
        f"{'frost':>6}{f'{hot_f:.0f}F+':>7}{'heating':>9}{'cooling':>9}",
    ]
    for d in days:
        high = f"{d.high_f:.0f}F ({d.high_range_f[0]:.0f} to {d.high_range_f[1]:.0f})"
        low = f"{d.low_f:.0f}F ({d.low_range_f[0]:.0f} to {d.low_range_f[1]:.0f})"
        lines.append(
            f"{d.date:%a %Y-%m-%d}  {high:<22}{low:<22}{d.frost_chance:>6.0%}{d.heat_chance:>7.0%}"
            f"{d.heating_degree_days:>9.1f}{d.cooling_degree_days:>9.1f}"
        )
    return "\n".join(lines)


def _replay_city(
    city: str, cache_dir: Path, years: range
) -> tuple[pd.DataFrame, pd.DataFrame, list[float]]:
    from .backtest import replay, replay_energy
    from .explain import carried_over

    daily = _load_city(city, cache_dir)
    return replay(city, daily, years), replay_energy(city, daily, years), carried_over(daily, years)


def _backtest(args: argparse.Namespace) -> None:
    years = range(args.first_year, args.last_year + 1)
    if not years:
        raise DataError("--first-year must not be after --last-year")
    try:
        from .backtest import summarise
        from .chart import draw_all
        from .explain import example, reliability
    except ImportError as error:
        raise DataError(
            "The backtest needs extra packages: run pip install '.[backtest]'"
        ) from error

    with ProcessPoolExecutor() as pool:
        results = list(
            pool.map(partial(_replay_city, cache_dir=args.cache_dir, years=years), STATIONS)
        )
    rows = pd.concat([r[0] for r in results], ignore_index=True)
    summary = summarise(rows, pd.concat([r[1] for r in results], ignore_index=True))
    fades = pd.DataFrame([r[2] for r in results])
    summary["carried_over"] = [round(float(share), 3) for share in fades.mean()]
    summary["reliability"] = reliability(rows)
    example_history = _load_city(EXAMPLE_CITY, args.cache_dir)
    summary["example"] = example(EXAMPLE_CITY, example_history, years[-1])
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "backtest.json").write_text(json.dumps(summary, indent=2) + "\n")

    draw_all(summary, args.output)
    print(json.dumps(summary, indent=2))


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "forecast":
            _forecast(args)
        else:
            _backtest(args)
    except DataError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
