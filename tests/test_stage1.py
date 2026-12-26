from datetime import datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from drone_agent.index import Index
from drone_agent.inputs import load_telemetry, load_text_frames, match_telemetry
from drone_agent.models import DetectedObject, FrameAnalysis, Telemetry, TextFrame
from drone_agent.pipeline import process
from drone_agent.rules import check_frame, in_restricted_hours
from drone_agent.vision import KeywordVision

DATA = Path(__file__).resolve().parent.parent / "data"
DAY = datetime(2026, 12, 26, 12, 0)
NIGHT = datetime(2026, 12, 26, 23, 0)


def seen(kind="person", confidence=0.9, count=1):
    item = DetectedObject(kind=kind, label=kind, confidence=confidence)
    return FrameAnalysis(objects=[item] * count)


def rules_hit(moment, zone, analysis, earlier=()):
    return [a.rule for a in check_frame(1, moment, zone, analysis, list(earlier))]


@pytest.fixture
def index():
    database = Index(":memory:")
    yield database
    database.close()


def run_patrol(index, steps, zone="restricted_yard"):
    """steps: list of (seconds after NIGHT, text)."""
    frames = [TextFrame(frame_id=i, time=NIGHT + timedelta(seconds=s), text=text)
              for i, (s, text) in enumerate(steps, start=1)]
    telemetry = [Telemetry(time=f.time, zone=zone, x=0, y=0, altitude=10, battery=50)
                 for f in frames]
    process(frames, telemetry, KeywordVision(), index)


# --- rules ---

@pytest.mark.parametrize("clock, expected", [
    ("21:59", False), ("22:00", True), ("00:00", True), ("05:59", True), ("06:00", False),
])
def test_restricted_hours_cross_midnight(clock, expected):
    assert in_restricted_hours(datetime.fromisoformat(f"2026-12-26T{clock}")) is expected


def test_person_in_restricted_zone_is_high_even_in_daytime():
    [alert] = check_frame(1, DAY, "restricted_yard", seen(), [])
    assert (alert.rule, alert.level) == ("RESTRICTED_ZONE", "HIGH")


def test_loading_bay_alerts_only_at_night():
    assert rules_hit(DAY, "loading_bay", seen()) == []
    assert rules_hit(NIGHT, "loading_bay", seen()) == ["RESTRICTED_HOURS"]


def test_two_guards_are_fine_but_three_people_are_not():
    assert rules_hit(NIGHT, "guard_zone", seen(count=2)) == []
    assert rules_hit(NIGHT, "guard_zone", seen(count=3)) == ["TOO_MANY_PEOPLE"]


def test_unclear_person_is_never_dropped():
    [alert] = check_frame(1, NIGHT, "restricted_yard", seen(confidence=0.1), [])
    assert alert.level == "HIGH" and alert.second_look


def test_clear_animal_is_ignored_but_unclear_animal_is_not():
    assert rules_hit(NIGHT, "restricted_yard", seen("animal", 0.9)) == []
    assert rules_hit(NIGHT, "restricted_yard", seen("animal", 0.4)) == ["RESTRICTED_ZONE"]


def test_fire_is_high():
    [alert] = check_frame(1, DAY, "main_gate", seen("fire"), [])
    assert (alert.rule, alert.level) == ("FIRE", "HIGH")


def test_three_separate_visits_alert_but_standing_still_does_not():
    separate = [DAY - timedelta(seconds=s) for s in (180, 90)]
    standing = [DAY - timedelta(seconds=s) for s in (3, 2, 1)]
    assert rules_hit(DAY, "loading_bay", seen(), separate) == ["REPEATED_MOVEMENT"]
    assert rules_hit(DAY, "loading_bay", seen(), standing) == []


# --- alert merging ---

def test_same_intruder_gives_one_alert_and_clear_view_removes_second_look(index):
    run_patrol(index, [(0, "A person in shadow"), (10, "A person walking")])
    [alert] = index.alerts()
    assert (alert["first_frame"], alert["last_frame"]) == (1, 2)
    assert not alert["second_look"]


def test_second_intruder_gets_a_new_alert(index):
    run_patrol(index, [(0, "A person walking"), (10, "Two people walking")])
    assert [a["people"] for a in index.alerts()] == [1, 2]


def test_old_alert_is_not_reused_after_a_long_gap(index):
    run_patrol(index, [(0, "A person walking"), (61, "A person walking")])
    assert len(index.alerts()) == 2


# --- inputs and validation ---

def test_bad_vision_output_is_rejected():
    with pytest.raises(ValidationError):
        DetectedObject(kind="person", label="person", confidence=1.5)
    with pytest.raises(ValidationError):
        DetectedObject(kind="ghost", label="ghost", confidence=0.5)


def test_bad_telemetry_names_the_line(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("time,zone,x,y,altitude,battery\n2026-12-26T11:00:00,moon,1,1,10,50\n")
    with pytest.raises(ValueError, match="line 2"):
        load_telemetry(path)


def test_telemetry_must_be_close_in_time():
    row = Telemetry(time=DAY, zone="main_gate", x=0, y=0, altitude=10, battery=50)
    near = TextFrame(frame_id=1, time=DAY + timedelta(seconds=2), text="")
    far = TextFrame(frame_id=2, time=DAY + timedelta(seconds=3), text="")
    assert match_telemetry(near, [row]) == row
    assert match_telemetry(far, [row]) is None


def test_failed_frames_are_kept_and_the_patrol_continues(index):
    class BreaksOnce(KeywordVision):
        def analyse(self, frame):
            if frame.frame_id == 1:
                raise RuntimeError("API down")
            return super().analyse(frame)

    frames = [TextFrame(frame_id=i, time=NIGHT + timedelta(seconds=i * 100), text="A person")
              for i in (1, 2, 3)]
    # No telemetry for frame 3.
    telemetry = [Telemetry(time=f.time, zone="restricted_yard", x=0, y=0, altitude=10, battery=50)
                 for f in frames[:2]]
    process(frames, telemetry, BreaksOnce(), index)
    assert [f["frame_id"] for f in index.failed_frames()] == [1, 3]
    assert [a["first_frame"] for a in index.alerts()] == [2]


# --- index and human review ---

def test_search_by_object_zone_and_time(index):
    process(load_text_frames(DATA / "frames.jsonl"), load_telemetry(DATA / "telemetry.csv"),
            KeywordVision(), index)

    def ids(**query):
        return [row["frame_id"] for row in index.search(**query)]

    assert ids(obj="truck") == [1, 2]
    assert ids(obj="person", zone="back_fence") == [12, 13]
    assert ids(start="23:00", end="00:02") == [10, 11, 12, 13]
    assert ids(obj="elephant") == []


def test_only_a_human_review_changes_status(index):
    run_patrol(index, [(0, "A person walking")])
    [alert] = index.alerts()
    assert alert["status"] == "open"
    index.review_alert(alert["id"], "confirmed")
    assert index.alerts()[0]["status"] == "confirmed"
    with pytest.raises(ValueError):
        index.review_alert(999, "confirmed")


def test_sample_patrol_gives_the_alerts_we_planned(index):
    process(load_text_frames(DATA / "frames.jsonl"), load_telemetry(DATA / "telemetry.csv"),
            KeywordVision(), index)
    found = [(a["rule"], a["first_frame"], a["last_frame"], bool(a["second_look"]))
             for a in index.alerts()]
    assert found == [
        ("TOO_MANY_PEOPLE", 4, 4, False),
        ("REPEATED_MOVEMENT", 7, 7, False),
        ("RESTRICTED_HOURS", 11, 13, False),   # thief climbs the fence
        ("RESTRICTED_ZONE", 14, 15, False),    # thief in the yard
        ("TOO_MANY_PEOPLE", 16, 16, True),     # thief behind two guards
        ("FIRE", 17, 17, False),
    ]
