# Snapback

**How likely is a freeze, a hot day, or heavy heating and cooling over the next few days?**

Snapback answers that for ten US cities. It looks at what is normal for the time of
year, checks how unusual the last few days have been, and gives the chance of each outcome
instead of a single guess.

The name is the idea: after a cold snap or a warm spell, temperatures snap back to normal.
Snapback has learned how quickly.

*Started in 2020 as a UNC Charlotte course project on weather anomalies. Rebuilt in 2026 as the
tool you see here.*

## Who it helps

| If you... | It tells you... | So you can... |
|---|---|---|
| Grow plants or look after pipes | The chance of a freezing night | Cover crops or protect pipes in time |
| Run outdoor crews or events | The chance of a day at 90°F or hotter | Plan shade, water and shift times |
| Manage a building's energy use | How much heating or cooling each day is likely to need | Budget fuel and staffing |

## What you get

```text
charlotte: last reading 2026-12-11
date            high (likely range)   low (likely range)     frost   90F+  heating  cooling
Wed 2026-12-23  54F (41 to 65)        34F (21 to 47)           45%     0%     21.1      0.0
```

In plain words: expect a high near 54°F and a low near 34°F, with a 45% chance of a freezing
night. The likely range should contain the real temperature about 8 times out of 10.

Heating and cooling are measured in *degree days*, the energy industry's standard gauge: the
bigger the number, the more heating or cooling a building needs that day.

## How it works

1. **Learn what is normal.** Fifteen years of official readings show the usual temperature for
   each day of the year.
2. **See what is unusual now.** A warm spell today often means a warmer than normal tomorrow,
   but the effect fades within days. The tool has learned how fast.
3. **Be honest about doubt.** It looks at how far off it has been at the same time of year, and
   uses that to give a range and a chance.

## How well it works

We replayed 2021 to 2025 as if each day were live, letting the tool see only earlier readings.
That gave about 292,000 predictions to check against what really happened.

![Average miss in degrees by days since the last reading](docs/accuracy.png)

- **Next day:** off by 4.0°F on average. Assuming "same as today" is off by 4.4°F, and assuming
  "normal for the time of year" is off by 5.7°F.
- **Against ARIMA**, a standard forecasting method: 3.98°F against 4.11°F the next day, and ahead
  in all ten cities. Snapback's edge comes from reading highs and lows together. From about a
  week out, the two are level.
- **Freezing nights:** warned the day before for 88% of them. One warning in four was a false
  alarm.
- **Hot days (90°F+):** warned the day before for 92% of them. About three warnings in ten were
  false alarms.
- **Energy demand:** off by 3.2 degree days the next day, against 3.5 and 4.7 for the same two
  assumptions.
- **Likely range:** held the real temperature 79% to 80% of the time, against a target of 80%.

A warning here means the tool gave a chance of 30% or more.

## What to keep in mind

- **Fresh readings matter.** The advantage is largest for the next one to three days. After
  about a week, the tool simply tells you what is normal for the time of year.
- **NOAA's public files can run a week or two behind.** Add your own recent readings (below)
  for a true next-day outlook.
- **It is a planning aid, not a safety service.** It uses past temperatures only and cannot see
  an approaching storm. For warnings, follow the [National Weather Service](https://www.weather.gov).

## Try it

You need Python 3.11 or newer.

```bash
git clone https://github.com/PardeshiSourabh/snapback.git
cd snapback
pip install .
snapback forecast charlotte
```

Cities: atlanta, charlotte, chicago, denver, detroit, houston, miami, new-york, phoenix, seattle.

| To... | Add... |
|---|---|
| Choose the dates | `--start 2026-12-24 --days 5` |
| Use your own recent readings | `--readings my_readings.csv` (columns `date,tmax,tmin`, in °F) |
| Change what counts as hot | `--hot 95` |
| Feed another system | `--json` |

<details>
<summary>For developers</summary>

| File in `src/snapback/` | Purpose |
|---|---|
| `data.py` | Downloads, caches and cleans NOAA station files |
| `model.py` | Seasonal curve, one regression per lead time, spread from held-back years |
| `outlook.py` | Turns the model into frost, heat and energy figures |
| `backtest.py`, `chart.py` | Score past years and draw the chart above |
| `arima.py` | The ARIMA(1,0,1) rival, run on the same departures from normal |
| `cli.py`, `stations.py` | Command line and city list |

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
snapback backtest
```

The backtest rewrites `docs/backtest.json` and `docs/accuracy.png`, the source of every
accuracy figure in this README. To add a city, add its NOAA station ID to `stations.py`.

</details>

## Credits

Data: [NOAA Global Historical Climatology Network Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily).

This project grew out of a 2020 UNC Charlotte course project on weather anomalies by Sourabh
Pardeshi, Mihir Vadeyar, Swapnil Bokil, Sahil Deshmukh and Shubham Gandhi.

## Licence

The code is available under the [MIT licence](LICENSE).
