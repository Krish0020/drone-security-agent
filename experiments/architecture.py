"""Draws the architecture diagram for the report.

python -m experiments.architecture
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from .patrol_sim import HERE

INK, MUTED = "#0b0b0b", "#5a5a5a"
BLUE, GREEN, ORANGE, GREY = "#257de0", "#00b894", "#f47230", "#e8e8e8"

# name, (x, y), width, colour, subtitle
BOXES = [
    ("Drone patrol", (0.5, 7.4), 2.6, GREY, "telemetry.csv + frames"),
    ("Frame + telemetry", (0.5, 6.0), 2.6, GREY, "matched within 2 s"),
    ("Vision step", (0.5, 4.4), 2.6, BLUE, "Gemini, or a word list"),
    ("Validation", (0.5, 3.0), 2.6, BLUE, "pydantic decides"),
    ("Rules", (4.2, 3.0), 2.6, GREEN, "plain Python, no AI"),
    ("Index (SQLite)", (4.2, 5.2), 2.6, ORANGE, "every frame, searchable"),
    ("Alerts", (7.9, 3.0), 2.6, GREEN, "HIGH / MEDIUM + advice"),
    ("Dashboard", (7.9, 5.2), 2.6, ORANGE, "replay, search, confirm"),
    ("Human decides", (7.9, 1.2), 2.6, "#fbb315", "confirm or dismiss"),
]

ARROWS = [
    ((1.8, 7.4), (1.8, 6.75)),      # patrol -> frame
    ((1.8, 6.0), (1.8, 5.15)),      # frame -> vision
    ((1.8, 4.4), (1.8, 3.75)),      # vision -> validation
    ((3.1, 3.4), (4.2, 3.4)),       # validation -> rules
    ((4.9, 3.75), (4.9, 5.2)),      # rules -> index
    ((7.0, 3.4), (7.9, 3.4)),       # rules -> alerts
    ((9.2, 3.75), (9.2, 5.2)),      # alerts -> dashboard
    ((6.8, 5.6), (7.9, 5.6)),       # index -> dashboard
    ((9.2, 3.0), (9.2, 1.95)),      # alerts -> human
]


def box(axes, name, xy, width, colour, subtitle):
    x, y = xy
    axes.add_patch(FancyBboxPatch((x, y), width, 0.75, boxstyle="round,pad=0.04,rounding_size=0.08",
                                  facecolor=colour, edgecolor="none"))
    light = colour in (GREY, "#fbb315")
    axes.text(x + width / 2, y + 0.46, name, ha="center", fontsize=11.5, weight="bold",
              color=INK if light else "white")
    axes.text(x + width / 2, y + 0.18, subtitle, ha="center", fontsize=9,
              color=MUTED if light else "white")


def main() -> None:
    figure, axes = plt.subplots(figsize=(11, 7))
    for args in BOXES:
        box(axes, *args)
    for start, end in ARROWS:
        axes.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14,
                                       color=MUTED, linewidth=1.6, shrinkA=0, shrinkB=2))

    axes.text(5.15, 4.42, "writes every frame,\nand reads the past:\nearlier people and vehicles",
              ha="left", fontsize=9, style="italic", color=MUTED)
    axes.text(0.5, 2.2, "If the vision step fails on a frame, that frame is stored\n"
                         "with the reason and shown as \"not checked\".\n"
                         "The patrol carries on.", fontsize=9.5, color=MUTED)
    axes.text(0.5, 1.35, "Nothing is automatic past this point.\n"
                         "No siren, no phone call, no police.", fontsize=9.5, color=MUTED)
    axes.text(0.5, 8.5, "Drone Security Analyst - how one frame travels", fontsize=15, weight="bold")
    axes.text(0.5, 8.15, "Blue: the only part that uses AI.  Green: plain rules.  "
                         "Orange: storage and screen.", fontsize=10, color=MUTED)

    axes.set(xlim=(0, 11), ylim=(0.6, 9))
    axes.axis("off")
    path = HERE / "results" / "architecture.png"
    figure.savefig(path, dpi=120, bbox_inches="tight", facecolor="white")
    print(f"Saved {path.name}")


if __name__ == "__main__":
    main()
