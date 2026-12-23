"""Draw the accuracy chart shown in the README."""

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = (
    ("outlook", "This tool", "#257de0"),
    ("normal", "Normal for the time of year", "#f47230"),
    ("last", "Same as the last reading", "#00b894"),
)


def draw_accuracy(summary: dict[str, Any], path: Path) -> None:
    leads = [row["lead_days"] for row in summary["by_lead"]]
    figure, axes = plt.subplots(figsize=(9, 4.6), dpi=200, layout="constrained")
    for key, label, colour in SERIES:
        misses = [row["average_miss_f"][key] for row in summary["by_lead"]]
        axes.plot(
            leads, misses, color=colour, linewidth=2, marker="o", markersize=6,
            markeredgecolor="white", label=label, zorder=4 if key == "outlook" else 3,
        )  # fmt: skip
        axes.annotate(
            f"{misses[0]:.1f}", (leads[0], misses[0]), xytext=(-8, 0),
            textcoords="offset points", ha="right", va="center", color=INK, fontsize=9,
        )  # fmt: skip
        if key == "outlook":
            continue  # Ends on the seasonal normal, which already carries this label.
        axes.annotate(
            f"{misses[-1]:.1f}", (leads[-1], misses[-1]), xytext=(8, 0),
            textcoords="offset points", ha="left", va="center", color=INK, fontsize=9,
        )  # fmt: skip
    axes.set_ylim(bottom=0)
    axes.set_xlim(-0.5, leads[-1] + 1.5)
    axes.set_xticks(leads)
    axes.set_xlabel("Days since the last temperature reading", color=MUTED)
    axes.set_ylabel("Average miss (°F), lower is better", color=MUTED)
    axes.tick_params(colors=MUTED, length=0)
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.spines[:].set_visible(False)
    axes.legend(loc="lower right", frameon=False, labelcolor=INK)
    figure.savefig(path)
    plt.close(figure)
