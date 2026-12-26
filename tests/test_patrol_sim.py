import pytest

from experiments import patrol_sim as sim

OPEN = {"obstacles": [], "dark_areas": []}
WALL = {"obstacles": [{"box": [4, -5, 6, 5], "height": 10}], "dark_areas": []}
DARK = {"obstacles": [], "dark_areas": [{"box": [5, -5, 20, 5]}]}


def test_view_distance_and_darkness():
    assert sim.can_see((0, 0), (15, 0), OPEN)
    assert not sim.can_see((0, 0), (15.1, 0), OPEN)
    assert sim.can_see((0, 0), (7, 0), DARK)
    assert not sim.can_see((0, 0), (8, 0), DARK)


def test_wall_hides_only_the_area_close_behind_it():
    assert not sim.can_see((0, 0), (8, 0), WALL)   # in the shadow of the wall
    assert sim.can_see((0, 0), (3, 0), WALL)       # in front of the wall
    low = {"obstacles": [{"box": [4, -5, 6, 5], "height": 2}], "dark_areas": []}
    assert sim.can_see((0, 0), (8, 0), low)        # the drone looks over a low wall


def test_positions_move_at_the_right_speed_and_wait():
    assert sim.positions([[0, 0, 2], [4, 0, 0]], 2) == [(0, 0), (0, 0), (0, 0), (2, 0), (4, 0)]


def test_patrol_repeats_without_a_double_position():
    assert sim.patrol([[0, 0, 0], [8, 0, 0]]) == [(0, 0), (4, 0), (8, 0), (4, 0)]


def test_held_out_paths_end_at_the_goods():
    from experiments.make_holdout import GOODS
    for scenario in sim.load("scenarios_holdout.json"):
        end = scenario["path"][-1][:2]
        assert min(abs(end[0] - g[0]) + abs(end[1] - g[1]) for g in GOODS) <= 1


def test_seen_needs_two_frames():
    thief = [(0, 0)] * 3
    assert sim.seen([(0, 0), (50, 0), (50, 0)], thief, 0, OPEN) is False
    assert sim.seen([(0, 0), (50, 0)], thief, 0, OPEN) is True


def test_lead_time_ignores_a_sighting_that_comes_too_late():
    thief = [(0, 0)] * 21            # 20 seconds of walking, then the goods
    always = [(0, 0)]                # the drone sits right on top of him
    assert sim.seen(always, thief, 0, OPEN, lead=15) is True
    late = [(50, 0)] * 6 + [(0, 0)] * 15   # only in view for the last 15 seconds
    assert sim.seen(late, thief, 0, OPEN, lead=0) is True
    assert sim.seen(late, thief, 0, OPEN, lead=15) is False


@pytest.mark.parametrize("scenario",
                         sim.load("scenarios.json") + sim.load("scenarios_holdout.json"),
                         ids=lambda s: s["name"])
def test_thief_never_walks_through_a_wall(scenario):
    boxes = [o["box"] for o in sim.load("site.json")["obstacles"]]
    points = [p[:2] for p in scenario["path"]]
    for a, b in zip(points, points[1:]):
        assert not any(sim.crossing(a, b, box) for box in boxes)


@pytest.mark.parametrize("name, route", sim.load("routes.json").items())
def test_routes_stay_on_site(name, route):
    assert all(0 <= x <= 100 and 0 <= y <= 80 and wait >= 0 for x, y, wait in route)
