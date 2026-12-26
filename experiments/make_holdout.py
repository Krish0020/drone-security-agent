"""Builds held-out thief paths from the site map alone.

No route is read here, so these paths cannot favour any route. The thief walks the
cheapest way from a point on the fence to the nearest goods, preferring dark ground.

python -m experiments.make_holdout
"""
import heapq
import json
import math

from .patrol_sim import HERE, load

WIDTH, HEIGHT = 100, 80
GOODS = [(48, 12), (73, 37.5)]
STARTS = 12          # points spread evenly around the fence
DARK_COST = 0.5      # a thief would rather walk in the dark

STEPS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)]


def cells_of(boxes) -> set:
    cells = set()
    for x1, y1, x2, y2 in boxes:
        for x in range(int(x1), math.ceil(x2)):
            for y in range(int(y1), math.ceil(y2)):
                cells.add((x, y))
    return cells


def start_points() -> list:
    """Evenly spaced points around the fence."""
    edge = 2 * (WIDTH + HEIGHT)
    points = []
    for i in range(STARTS):
        along = edge * i / STARTS
        if along < WIDTH:
            points.append((along, 0))
        elif along < WIDTH + HEIGHT:
            points.append((WIDTH - 1, along - WIDTH))
        elif along < 2 * WIDTH + HEIGHT:
            points.append((2 * WIDTH + HEIGHT - along, HEIGHT - 1))
        else:
            points.append((0, edge - along))
    return points


def cheapest_path(start: tuple, goal: tuple, blocked: set, dark: set) -> list:
    """Dijkstra on 1 metre cells. Diagonals may not cut a corner."""
    start, goal = (int(start[0]), int(start[1])), (int(goal[0]), int(goal[1]))
    queue, cost, came = [(0.0, start)], {start: 0.0}, {}
    while queue:
        spent, cell = heapq.heappop(queue)
        if cell == goal:
            break
        if spent > cost.get(cell, float("inf")):
            continue
        for dx, dy in STEPS:
            step = (cell[0] + dx, cell[1] + dy)
            if not (0 <= step[0] < WIDTH and 0 <= step[1] < HEIGHT) or step in blocked:
                continue
            if dx and dy and ((cell[0] + dx, cell[1]) in blocked or (cell[0], cell[1] + dy) in blocked):
                continue
            price = spent + math.hypot(dx, dy) * (DARK_COST if step in dark else 1.0)
            if price < cost.get(step, float("inf")):
                cost[step], came[step] = price, cell
                heapq.heappush(queue, (price, step))
    if goal not in came and goal != start:
        raise SystemExit(f"no way from {start} to {goal}")

    path, cell = [goal], goal
    while cell != start:
        cell = came[cell]
        path.append(cell)
    return [(x + 0.5, y + 0.5) for x, y in reversed(path)]


def corners(path: list) -> list:
    """Keep only the points where the thief turns."""
    kept = [path[0]]
    for before, here, after in zip(path, path[1:], path[2:]):
        if (here[0] - before[0], here[1] - before[1]) != (after[0] - here[0], after[1] - here[1]):
            kept.append(here)
    return kept + [path[-1]]


def main() -> None:
    site = load("site.json")
    blocked = cells_of([o["box"] for o in site["obstacles"]])
    dark = cells_of([a["box"] for a in site["dark_areas"]])

    scenarios = []
    for start in start_points():
        goal = min(GOODS, key=lambda g: math.dist(start, g))
        path = corners(cheapest_path(start, goal, blocked, dark))
        scenarios.append({
            "name": f"held-out: in at ({start[0]:.0f}, {start[1]:.0f})",
            "path": [[round(x, 1), round(y, 1), 0] for x, y in path],
        })
    out = HERE / "scenarios_holdout.json"
    out.write_text(json.dumps(scenarios, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(scenarios)} held-out paths to {out.name}")


if __name__ == "__main__":
    main()
