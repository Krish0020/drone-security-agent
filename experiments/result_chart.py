"""Draws the Experiment A result as one chart for the report.

python -m experiments.result_chart
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .patrol_sim import HERE

COLOURS = {"fixed": "#257de0", "blind_spot_v1": "#f47230", "blind_spot_v2": "#00b894"}
LABELS = {"fixed": "Fixed route", "blind_spot_v1": "My route v1", "blind_spot_v2": "My route v2"}
TESTS = {
    "designed_lead0": "Designed paths\nany sighting",
    "designed_lead15": "Designed paths\n15 s to react",
    "held_out_lead0": "Held-out paths\nany sighting",
    "held_out_lead15": "Held-out paths\n15 s to react",
}


def main() -> None:
    results = json.loads((HERE / "results" / "experiment_a.json").read_text(encoding="utf-8"))
    figure, axes = plt.subplots(figsize=(11, 6))
    width = 0.26

    for i, (route, scores) in enumerate(results.items()):
        shares = [100 * scores[t]["total_seen"] / scores[t]["total_runs"] for t in TESTS]
        spots = [x + (i - 1) * width for x in range(len(TESTS))]
        axes.bar(spots, shares, width * 0.92, label=LABELS[route], color=COLOURS[route])
        for spot, share in zip(spots, shares):
            axes.text(spot, share + 1.5, f"{share:.0f}%", ha="center", fontsize=10)

    axes.axvline(1.5, color="#8a8a8a", linewidth=1, linestyle="--")
    axes.text(0.5, 103, "Paths the routes were designed against", ha="center", color="#5a5a5a")
    axes.text(2.5, 103, "Paths no route has seen", ha="center", color="#5a5a5a")
    axes.set(xticks=range(len(TESTS)), ylim=(0, 112), ylabel="% of runs where the thief was seen")
    axes.set_xticklabels(TESTS.values())
    axes.set_title("Experiment A: the 96% does not survive an honest test",
                   loc="left", fontsize=15, pad=24)
    axes.legend(frameon=False, ncol=3, loc="upper left", bbox_to_anchor=(0, 1.07))
    axes.spines[["top", "right"]].set_visible(False)
    axes.grid(axis="y", color="#0b0b0b", alpha=0.12)
    axes.set_axisbelow(True)

    path = HERE / "results" / "experiment_a.png"
    figure.savefig(path, dpi=110, bbox_inches="tight", facecolor="white")
    print(f"Saved {path.name}")


if __name__ == "__main__":
    main()
