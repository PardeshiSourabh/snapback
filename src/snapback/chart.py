"""Draw the README charts from the backtest summary."""

from datetime import date
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
SERIES = (
    ("outlook", "This tool", BLUE),
    ("normal", "Normal for the time of year", ORANGE),
    ("last", "Same as the last reading", AQUA),
)
LINE: dict[str, Any] = {
    "linewidth": 2,
    "marker": "o",
    "markersize": 6,
    "markeredgecolor": "white",
}


def draw_all(summary: dict[str, Any], folder: Path) -> None:
    _accuracy(summary, folder / "accuracy.png")
    _fade(summary["carried_over"], folder / "fade.png")
    _example(summary["example"], folder / "example.png")
    _reliability(summary["reliability"], folder / "reliability.png")


def _canvas(xlabel: str, ylabel: str, height: float = 4.6) -> tuple[Any, Any]:
    figure, axes = plt.subplots(figsize=(9, height), dpi=200, layout="constrained")
    axes.set_xlabel(xlabel, color=MUTED)
    axes.set_ylabel(ylabel, color=MUTED)
    axes.tick_params(colors=MUTED, length=0)
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.spines[:].set_visible(False)
    return figure, axes


def _save(figure: Any, path: Path) -> None:
    figure.savefig(path)
    plt.close(figure)


def _accuracy(summary: dict[str, Any], path: Path) -> None:
    figure, axes = _canvas(
        "Days since the last temperature reading", "Average miss (°F), lower is better"
    )
    leads = [row["lead_days"] for row in summary["by_lead"]]
    for key, label, colour in SERIES:
        misses = [row["average_miss_f"][key] for row in summary["by_lead"]]
        axes.plot(
            leads, misses, color=colour, label=label, zorder=4 if key == "outlook" else 3, **LINE
        )
        _label(axes, leads[0], misses[0], (-8, 0), "right")
        if key != "outlook":  # It ends on the seasonal normal, which already carries this label.
            _label(axes, leads[-1], misses[-1], (8, 0), "left")
    axes.set_ylim(bottom=0)
    axes.set_xlim(-0.5, leads[-1] + 1.5)
    axes.set_xticks(leads)
    axes.legend(loc="lower right", frameon=False, labelcolor=INK)
    _save(figure, path)


def _label(axes: Any, x: float, y: float, offset: tuple[int, int], align: str) -> None:
    axes.annotate(
        f"{y:.1f}", (x, y), xytext=offset, textcoords="offset points",
        ha=align, va="center", color=INK, fontsize=9,
    )  # fmt: skip


def _fade(shares: list[float], path: Path) -> None:
    figure, axes = _canvas("Days later", "Expected °F above normal", height=3.8)
    left = [10.0, *(10 * share for share in shares)]
    bars = axes.bar(range(len(left)), left, width=0.6, color=BLUE)
    axes.bar_label(bars, fmt="%.1f", padding=3, color=INK, fontsize=9)
    axes.set_xticks(range(len(left)), ["Today", *(str(d) for d in range(1, len(left)))])
    axes.set_ylim(0, 11)
    _save(figure, path)


def _example(data: dict[str, Any], path: Path) -> None:
    figure, axes = _canvas("", "Daily high (°F)")
    dates = [date.fromisoformat(d) for d in data["dates"]]
    ahead = len(data["outlook_high_f"])
    future = dates[-ahead:]
    axes.fill_between(
        future, data["lower_f"], data["upper_f"], color=BLUE, alpha=0.15, linewidth=0,
        label="Likely range (8 in 10)",
    )  # fmt: skip
    axes.plot(dates, data["normal_high_f"], color=ORANGE, linewidth=2, label="Normal")
    axes.plot(future, data["outlook_high_f"], color=BLUE, label="Outlook", zorder=3, **LINE)
    axes.plot(dates, data["actual_high_f"], color=INK, label="What happened", zorder=4, **LINE)
    issued = date.fromisoformat(data["issued"])
    axes.axvline(issued, color=MUTED, linewidth=1, linestyle=":")
    axes.annotate(
        "Outlook made here", (issued, 0.02), xycoords=("data", "axes fraction"), xytext=(-6, 0),
        textcoords="offset points", ha="right", color=MUTED, fontsize=9,
    )  # fmt: skip
    axes.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    axes.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    figure.legend(loc="outside upper left", ncols=4, frameon=False, labelcolor=INK)
    _save(figure, path)


def _reliability(data: dict[str, list[dict[str, float]]], path: Path) -> None:
    figure, axes = _canvas("Chance the tool gave", "How often it happened")
    axes.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle="--", label="Perfect match")
    for key, label, colour in (
        ("frost", "Freezing night", BLUE),
        ("heat", "Day at 90°F or hotter", ORANGE),
    ):
        axes.plot(
            [b["chance"] for b in data[key]], [b["happened"] for b in data[key]],
            color=colour, label=label, zorder=3, **LINE,
        )  # fmt: skip
    axes.xaxis.set_major_formatter(PercentFormatter(1))
    axes.yaxis.set_major_formatter(PercentFormatter(1))
    axes.set_xlim(-0.02, 1.02)
    axes.set_ylim(-0.02, 1.02)
    axes.legend(loc="upper left", frameon=False, labelcolor=INK)
    _save(figure, path)
