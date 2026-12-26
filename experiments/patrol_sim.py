"""Experiment A: does the patrol route change how often a thief is in camera view?

This is a 2D simulation with simple height checks. It does NOT use video or AI.
It answers "could the camera see the thief?", not "would the AI recognise the thief?".

python -m experiments.patrol_sim
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent

# The same for every route, so the comparison is fair.
DRONE_HEIGHT = 15        # metres
DRONE_SPEED = 4.0        # metres per second
VIEW_RADIUS = 15         # a 90 degree camera looking down sees as far sideways as it is high
DARK_VIEW_RADIUS = 7.5   # assumption: in the dark the camera is useful at half the distance

PERSON_HEIGHT = 1.0      # a bent-over person
PERSON_SPEED = 1.2       # careful walking

START_TIMES = range(0, 600, 10)  # the thief starts at 60 different moments of the patrol
FRAMES_NEEDED = 2                # seen in 2 one-second frames before reaching the goods

# Two ways of scoring a run:
#   lead 0  - any sighting counts, even as the thief arrives at the goods.
#   lead 15 - the sighting must be 15 s before he arrives, so a guard has time to react.
LEADS = (0, 15)

SCENARIO_FILES = {"designed": "scenarios.json", "held_out": "scenarios_holdout.json"}


def load(name: str):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def positions(path: list, speed: float) -> list[tuple[float, float]]:
    """One position per second along a path of [x, y, seconds to wait there]."""
    points, clock = [], 0.0  # points: (time, x, y)
    for i, (x, y, wait) in enumerate(path):
        if i:
            clock += math.dist(path[i - 1][:2], (x, y)) / speed
        points.append((clock, x, y))
        if wait:
            clock += wait
            points.append((clock, x, y))

    result, i = [], 0
    for second in range(math.ceil(clock) + 1):
        while i < len(points) - 2 and points[i + 1][0] < second:
            i += 1
        (t1, x1, y1), (t2, x2, y2) = points[i], points[i + 1]
        part = min(1.0, (second - t1) / (t2 - t1)) if t2 > t1 else 0.0
        result.append((x1 + (x2 - x1) * part, y1 + (y2 - y1) * part))
    return result


def patrol(route: list) -> list[tuple[float, float]]:
    """One full loop. The drone returns to its first point and starts again."""
    return positions(route + [[*route[0][:2], 0]], DRONE_SPEED)[:-1]


def inside(point, box) -> bool:
    return box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]


def crossing(a, b, box) -> tuple[float, float] | None:
    """Which part (0 to 1) of the line a-b is over the box, or None."""
    start, end = 0.0, 1.0
    for axis in (0, 1):
        low, high = box[axis], box[axis + 2]
        step = b[axis] - a[axis]
        if step == 0:
            if not low < a[axis] < high:
                return None
            continue
        t1, t2 = sorted(((low - a[axis]) / step, (high - a[axis]) / step))
        start, end = max(start, t1), min(end, t2)
    return (start, end) if start < end else None


def can_see(drone, person, site: dict) -> bool:
    dark = any(inside(person, area["box"]) for area in site["dark_areas"])
    if math.dist(drone, person) > (DARK_VIEW_RADIUS if dark else VIEW_RADIUS):
        return False
    for obstacle in site["obstacles"]:
        part = crossing(drone, person, obstacle["box"])
        if part:
            # The line of sight is lowest where it leaves the obstacle, nearest the person.
            height = DRONE_HEIGHT + (PERSON_HEIGHT - DRONE_HEIGHT) * part[1]
            if height < obstacle["height"]:
                return False
    return True


def seen(loop: list, thief: list, start: int, site: dict, lead: int = 0) -> bool:
    """lead: how many seconds before reaching the goods a sighting must happen."""
    frames = 0
    arrival = len(thief) - 1
    for second, person in enumerate(thief):
        if arrival - second < lead:
            return False
        if can_see(loop[(start + second) % len(loop)], person, site):
            frames += 1
            if frames == FRAMES_NEEDED:
                return True
    return False


def run_route(route: list, scenarios: list, site: dict, lead: int = 0) -> dict:
    loop = patrol(route)
    counts = {}
    for scenario in scenarios:
        thief = positions(scenario["path"], PERSON_SPEED)
        counts[scenario["name"]] = sum(seen(loop, thief, start, site, lead) for start in START_TIMES)
    return {"loop_seconds": len(loop), "runs_per_scenario": len(START_TIMES),
            "seen": counts, "total_seen": sum(counts.values()),
            "total_runs": len(START_TIMES) * len(scenarios)}


def main() -> None:
    site, routes = load("site.json"), load("routes.json")
    results = {}
    for which, filename in SCENARIO_FILES.items():
        scenarios = load(filename)
        for lead in LEADS:
            for name, route in routes.items():
                results.setdefault(name, {})[f"{which}_lead{lead}"] = run_route(
                    route, scenarios, site, lead)

    path = HERE / "results" / "experiment_a.json"
    path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    columns = [f"{w}_lead{l}" for w in SCENARIO_FILES for l in LEADS]
    print(f"\n{'route':<16}{'loop':>6}" + "".join(f"{c:>20}" for c in columns))
    for name, scores in results.items():
        line = f"{name:<16}{scores[columns[0]]['loop_seconds']:>5}s"
        for column in columns:
            score = scores[column]
            line += f"{score['total_seen']:>13}/{score['total_runs']:<6}"
        print(line)
    print(f"\nDetails per scenario: {path.name}")


if __name__ == "__main__":
    main()
