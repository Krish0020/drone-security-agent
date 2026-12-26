"""Draws what a patrol route can and cannot see.

It does not show the thief paths, so a route can be designed without copying the answers.

python -m experiments.blind_spot_map fixed
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

from drone_agent.config import SITE_SIZE, ZONE_BOXES

from .patrol_sim import HERE, can_see, load, patrol

BLUES = LinearSegmentedColormap.from_list("seen", ["#ffffff", "#2a78d6"])
GOODS = [(73, 37.5), (48, 12)]


def draw(name: str) -> None:
    site, route = load("site.json"), load("routes.json")[name]
    loop = patrol(route)
    width, height = SITE_SIZE
    share = [[100 * sum(can_see(d, (x + 0.5, y + 0.5), site) for d in loop) / len(loop)
              for x in range(width)] for y in range(height)]

    figure, axes = plt.subplots(figsize=(12, 9.2))
    image = axes.imshow(share, origin="lower", extent=(0, width, 0, height), cmap=BLUES,
                        vmin=0, vmax=max(map(max, share)))
    never = [[1 if value == 0 else float("nan") for value in row] for row in share]
    axes.contourf([x + 0.5 for x in range(width)], [y + 0.5 for y in range(height)], never,
                  levels=[0.5, 1.5], colors=["#ececec"], hatches=["///"])
    for area in site["dark_areas"]:
        x1, y1, x2, y2 = area["box"]
        axes.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False,
                                 edgecolor="#4a3aa7", linestyle="--", linewidth=1.8))
    for obstacle in site["obstacles"]:
        x1, y1, x2, y2 = obstacle["box"]
        axes.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, facecolor="#52514e"))
        if obstacle["name"] == "warehouse":
            axes.text((x1 + x2) / 2, (y1 + y2) / 2, "Warehouse", color="white", ha="center")
    for zone, (x1, y1, x2, y2) in ZONE_BOXES.items():
        axes.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False, edgecolor="#8a8a8a"))
        axes.text(x1 + 0.8, y2 + 0.8, zone.replace("_", " ").capitalize(), fontsize=10,
                  bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})

    points = [p[:2] for p in route] + [route[0][:2]]
    axes.plot(*zip(*points), color="#eb6834", linewidth=2)
    for number, (x, y, _) in enumerate(route, start=1):
        axes.text(x, y, str(number), ha="center", va="center", fontsize=10, color="white",
                  zorder=6, bbox={"boxstyle": "circle", "facecolor": "#b5451a", "edgecolor": "white"})
    axes.scatter(*zip(*GOODS), marker="*", s=900, color="#fbb315", edgecolor="#0b0b0b", zorder=3)

    axes.set(xlim=(0, width), ylim=(0, height), xticks=range(0, width + 1, 10),
             yticks=range(0, height + 1, 10), xlabel="x (metres)", ylabel="y (metres)")
    axes.set_title(f"What the {name.replace('_', '-')} route sees (2D simulation)", loc="left", fontsize=14)
    axes.grid(color="#0b0b0b", alpha=0.12)
    figure.colorbar(image, label="% of the patrol this spot is in view", shrink=0.8)
    figure.text(0.08, 0.11, "Orange: drone route.  Striped grey: never seen.  Dashed purple: dark area."
                            "  Dark blocks: walls and containers.  Star: valuable goods.", fontsize=10)
    path = HERE / "results" / f"map_{name}.png"
    figure.savefig(path, dpi=110, bbox_inches="tight")
    cells = sum(value == 0 for row in share for value in row)
    print(f"Saved {path.name}. Never seen: {100 * cells / (width * height):.0f}% of the site")


if __name__ == "__main__":
    draw(sys.argv[1] if len(sys.argv) > 1 else "fixed")
