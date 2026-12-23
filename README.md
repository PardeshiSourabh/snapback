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

## The idea in one picture

Weather that is unusual today is usually less unusual tomorrow. If today's high is 10°F above
normal, this is how much of that extra warmth is typically left on each following day:

![Bars falling from 10°F above normal today to 6.4 after one day, 2.2 after three and 0.7 after seven](docs/fade.png)

About two thirds is left after one day, a fifth after three, and almost nothing after a week.
Cold spells are treated the same way in reverse.

## How it works

```mermaid
flowchart LR
    A["Daily highs and lows<br/>from NOAA"] --> B["What is normal<br/>for this date?"]
    B --> C["How unusual were<br/>the last 3 days?"]
    C --> D["How much of that<br/>will be left?"]
    D --> E["Likely range and<br/>chance of frost or heat"]
    F["How far off it was<br/>in past years"] --> E
```

1. **Learn what is normal.** Fifteen years of official readings show the usual temperature for
   each day of the year.
2. **See what is unusual now.** Compare the last three days with normal.
3. **Let it fade.** Carry forward only the share that past weather says will be left.
4. **Be honest about doubt.** Look at how far off the tool has been at the same time of year, and
   use that to give a range and a chance.

### A real example

On 19 November 2025, Charlotte reached 79°F, 16°F above normal. This is the outlook the tool
would have given that day, using only earlier readings, and what happened next:

![The outlook falls back towards normal over ten days while real temperatures swing around it](docs/example.png)

The outlook (blue) heads back to normal (orange). The real highs (black) bounce around it and
stay in the shaded range on 7 of the 10 days. The tool missed the warm jump on 22 November and
the cold snap at the end, because past temperatures alone cannot show those coming. We picked
this example because its accuracy was typical for a warm spell, not because it was the best.

## How well it works

We replayed 2021 to 2025 as if each day were live, letting the tool see only earlier readings.
That gave about 292,000 predictions to check against what really happened.

### How far off is it?

![Average miss in degrees by days since the last reading](docs/accuracy.png)

- **Next day:** off by 4.0°F on average. Assuming "same as today" is off by 4.4°F, and assuming
  "normal for the time of year" is off by 5.7°F.
- **After about a week:** no better than simply knowing the season.
- **Energy demand:** off by 3.2 degree days the next day, against 3.5 and 4.7 for the same two
  assumptions.

### Can you trust the percentages?

If the tool says "40% chance" on many days, the event should happen on about 40% of them. The
closer the lines are to the dashed one, the more the percentages mean what they say:

![Stated chance against how often it happened, for freezing nights and hot days, both close to the diagonal](docs/reliability.png)

They stay close. Freezes happen slightly more often than stated, and hot days slightly less, by
up to 8 percentage points.

The likely range held the real temperature 79% to 80% of the time, against a target of 80%.

### Would it have warned you?

Counting a chance of 30% or more as a warning, one day ahead:

| | Warned in advance | Warnings that were false alarms |
|---|---|---|
| Freezing nights | 88% | 1 in 4 |
| Days at 90°F or hotter | 92% | About 3 in 10 |

A lower cut-off catches more events but raises more false alarms. Choose yours by what a missed
event would cost you.

## What is ARIMA, and why not use it?

ARIMA is a classic way to forecast anything measured over time, such as sales, traffic or
temperature. The name stands for its three parts:

| Part | In plain words | Everyday example |
|---|---|---|
| **AR**: autoregressive | Tomorrow looks a bit like the last few days | It has been warm, so tomorrow will probably be warm |
| **I**: integrated | Predict the change, not the level | "Two degrees up from today" instead of "72°F" |
| **MA**: moving average | Learn from your latest misses | You guessed too low yesterday, so nudge today's guess up |

You choose how much of each part to use, written as three numbers in that order.
ARIMA(1,0,1) means one day of memory, no "change" step, and one recent miss.

**Snapback is a close relative.** It uses the first part, the memory of recent days. It leaves out
the second, because temperature has a normal level to return to. A model of changes alone would
let a warm spell carry on instead of fading.

We tested ARIMA on the same data and the same days:

| Average miss | Snapback | ARIMA(1,0,1) |
|---|---|---|
| 1 day ahead | **3.98°F** | 4.11°F |
| 3 days ahead | **5.48°F** | 5.53°F |
| 7 days ahead | 5.72°F | 5.72°F |

It is close. Snapback is ahead the next day in all ten cities because it reads highs and lows
together, while ARIMA follows one at a time. From about a week out, the two are level.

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
| `backtest.py`, `explain.py`, `chart.py` | Score past years and draw the charts above |
| `arima.py` | The ARIMA(1,0,1) rival, run on the same departures from normal |
| `cli.py`, `stations.py` | Command line and city list |

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
snapback backtest
```

The backtest rewrites `docs/backtest.json` and the four charts in `docs/`, the source of every
accuracy figure in this README. To add a city, add its NOAA station ID to `stations.py`.

</details>

## Words used here

| Term | Meaning |
|---|---|
| **Normal** | The usual temperature for that place and date, based on the last 15 years |
| **Likely range** | Where the real temperature should land about 8 times out of 10 |
| **Average miss** | How many degrees off the prediction was, on average, too high or too low |
| **False alarm** | A warning for something that then did not happen |
| **Degree day** | How far a day's average temperature is from 65°F, a gauge of heating or cooling need |
| **Backtest** | Replaying the past to see how the tool would have done |

## Credits

Data: [NOAA Global Historical Climatology Network Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily).

This project grew out of a 2020 UNC Charlotte course project on weather anomalies by Sourabh
Pardeshi, Mihir Vadeyar, Swapnil Bokil, Sahil Deshmukh and Shubham Gandhi.

## Licence

The code is available under the [MIT licence](LICENSE).
