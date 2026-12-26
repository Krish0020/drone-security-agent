"""Tests for Experiment B, and for the finding it turned up."""
from datetime import datetime, timedelta

import pytest

from drone_agent import config
from drone_agent.index import Index
from drone_agent.models import Telemetry, TextFrame
from drone_agent.pipeline import process
from drone_agent.vision import KeywordVision
from experiments.experiment_b import MODES, build, score
from experiments.patrol_sim import load


def gate_frames(gap_seconds: int, span: int = 90):
    """A man standing at the gate at night, seen every gap_seconds."""
    start = datetime(2026, 12, 27, 23, 0)
    frames, telemetry = [], []
    for i in range(span // gap_seconds + 1):
        moment = start + timedelta(seconds=i * gap_seconds)
        frames.append(TextFrame(frame_id=i + 1, time=moment, text="A man standing at the gate."))
        telemetry.append(Telemetry(time=moment, zone="main_gate", x=12, y=6,
                                   altitude=15, battery=90))
    return frames, telemetry


def rules_fired(frames, telemetry, remember=True) -> set[str]:
    index = Index(":memory:")
    process(frames, telemetry, KeywordVision(), index, remember=remember)
    fired = {a["rule"] for a in index.alerts()}
    index.close()
    return fired


# --- the finding ---------------------------------------------------------------

@pytest.mark.parametrize("gap", [10, 20, 29, 30])
def test_loitering_fires_when_frames_are_close_enough(gap):
    assert "LOITERING" in rules_fired(*gate_frames(gap))


@pytest.mark.parametrize("gap", [31, 40, 50])
def test_loitering_can_never_fire_when_frames_are_further_apart_than_the_visit_gap(gap):
    """The finding from Experiment B, written down so it cannot regress silently.

    seconds_in_view treats a gap longer than NEW_VISIT_GAP_SECONDS as the end of a
    visit, so the clock restarts every frame and never reaches LOITER_SECONDS.
    A drone on a 48 second patrol loop passes the gate once per loop, so as the
    code stands it can never raise a loitering alert.
    """
    assert "LOITERING" not in rules_fired(*gate_frames(gap))


def test_the_threshold_is_the_visit_gap_and_nothing_else():
    good = config.NEW_VISIT_GAP_SECONDS
    assert "LOITERING" in rules_fired(*gate_frames(good))
    assert "LOITERING" not in rules_fired(*gate_frames(good + 1))


# --- memory on versus memory off ------------------------------------------------

def test_memory_is_what_catches_someone_coming_back():
    scenario = next(s for s in load("scenarios_b.json")
                    if s["name"] == "Someone keeps coming back to the goods")
    frames, telemetry = build(scenario)
    assert rules_fired(frames, telemetry, remember=False) == set()
    assert "REPEATED_MOVEMENT" in rules_fired(frames, telemetry, remember=True)


def test_memory_off_really_does_turn_the_memory_rules_off():
    """Whatever the scenario, judging each frame alone can never raise these two."""
    memoryless = set()
    for scenario in load("scenarios_b.json"):
        memoryless |= set(score(scenario, remember=False)["rules"])
    assert not memoryless & {"LOITERING", "REPEATED_MOVEMENT"}


def test_the_quiet_scenarios_stay_quiet_both_ways():
    """False alarms are the thing that makes guards stop reading alerts."""
    for name in ("Animal at night", "Normal daytime delivery"):
        scenario = next(s for s in load("scenarios_b.json") if s["name"] == name)
        for remember in MODES.values():
            assert score(scenario, remember)["false"] == 0


# --- the ground truth file itself ------------------------------------------------

@pytest.mark.parametrize("scenario", load("scenarios_b.json"), ids=lambda s: s["name"])
def test_every_scenario_is_labelled_and_the_labels_point_at_real_frames(scenario):
    ids = {f["frame_id"] for f in scenario["frames"]}
    assert set(scenario["expect_alert"]) <= ids
    assert scenario["story"] and scenario["why_these_frames"]
    assert len(ids) == len(scenario["frames"])     # no repeated frame numbers
