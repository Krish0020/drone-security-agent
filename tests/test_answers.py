"""Tests for question answering.

No network. A fake client stands in for Gemini, so these cost nothing and the
grounding check is tested directly rather than hoped for.
"""
from datetime import datetime

import pytest

from drone_agent.answers import (DONT_KNOW, answer, cited_frames, frame_line,
                                 relevant_frames, summarise)
from drone_agent.index import Index
from drone_agent.models import DetectedObject, FrameAnalysis, Telemetry, TextFrame


class FakeClient:
    """Returns a fixed reply and counts how many times it was asked."""

    def __init__(self, reply="I don't care"):
        self.reply, self.calls = reply, []
        self.interactions = self

    def create(self, **body):
        self.calls.append(body)
        return type("Interaction", (), {"output_text": self.reply})()


def add(index, frame_id, hour, minute, zone, text, objects=(), log=None, error=None):
    moment = datetime(2026, 12, 26, hour, minute)
    index.add_frame(
        TextFrame(frame_id=frame_id, time=moment, text=text),
        Telemetry(time=moment, zone=zone, x=1, y=1, altitude=12, battery=90) if zone else None,
        FrameAnalysis(objects=[DetectedObject(**o) for o in objects]),
        log if log is not None else text,
        error,
    )


@pytest.fixture
def index(tmp_path):
    db = Index(tmp_path / "index.db")
    db.clear()
    add(db, 1, 11, 0, "main_gate", "A blue truck parked at the gate.",
        [{"kind": "vehicle", "label": "truck", "colour": "blue", "confidence": 0.9}])
    add(db, 2, 11, 5, "loading_bay", "A man unloading boxes.",
        [{"kind": "person", "label": "man", "activity": "unloading", "confidence": 0.9}])
    add(db, 3, 23, 30, "restricted_yard", "A person crouching by the containers.",
        [{"kind": "person", "label": "person", "activity": "crouching", "confidence": 0.8}])
    yield db
    db.close()


def ask(index, question, reply):
    client = FakeClient(reply)
    text, frames = answer(question, index, client=client, model="m", sleep=lambda s: None)
    return text, frames, client


# --- the grounding check, which is the point of this module -------------------

def test_an_answer_that_cites_real_frames_is_kept(index):
    text, frames, _ = ask(index, "Was anyone in the restricted yard?",
                          "Yes, a person was crouching there at 23:30, see frame 3.")
    assert "crouching" in text
    assert frames == [3]


def test_an_answer_that_cites_a_frame_it_was_never_shown_is_thrown_away(index):
    # The model invented frame 99. Nothing in the record backs it up, so the
    # answer does not reach the guard, however confident it sounds.
    text, frames, _ = ask(index, "Was anyone in the restricted yard?",
                          "Yes, two men were seen loading a van in frame 99.")
    assert text == DONT_KNOW
    assert frames == []


def test_a_mix_of_real_and_invented_frames_is_still_thrown_away(index):
    text, _, _ = ask(index, "What happened?", "See frame 1 and frame 42.")
    assert text == DONT_KNOW


def test_the_model_may_say_it_does_not_know(index):
    text, frames, _ = ask(index, "What is the guard's name?", DONT_KNOW)
    assert text == DONT_KNOW
    assert frames == []


# --- not paying for calls that cannot be answered -----------------------------

def test_an_empty_question_never_reaches_the_model(index):
    client = FakeClient("anything")
    text, _ = answer("   ", index, client=client, model="m")
    assert text == DONT_KNOW
    assert client.calls == []


def test_a_question_with_no_matching_frames_never_reaches_the_model(index):
    client = FakeClient("anything")
    text, _ = answer("Were there any dogs at the back fence?", index, client=client, model="m")
    assert text == DONT_KNOW
    assert client.calls == []      # no frames matched, so no call was made


# --- what gets sent to the model ---------------------------------------------

def test_only_the_matching_frames_are_sent(index):
    _, _, client = ask(index, "What was in the loading bay?", "Nothing much, frame 2.")
    sent = client.calls[0]["input"]
    assert "frame 2" in sent
    assert "frame 3" not in sent        # a different zone was not sent at all


def test_a_question_naming_no_zone_or_object_sends_the_whole_patrol(index):
    assert [r["frame_id"] for r in relevant_frames("What happened today?", index)] == [1, 2, 3]


def test_the_record_narrows_by_object(index):
    assert [r["frame_id"] for r in relevant_frames("Where did the truck go?", index)] == [1]


def test_a_failed_frame_is_shown_as_not_checked(index):
    add(index, 4, 12, 0, "main_gate", "blurry", log=None, error="vision failed: timeout")
    line = frame_line(next(r for r in index.frames() if r["frame_id"] == 4))
    assert "NOT CHECKED" in line and "timeout" in line


@pytest.mark.parametrize("text, expected", [
    ("see frame 7", {7}), ("frames 3 and frame 12", {3, 12}),
    ("Frame 5.", {5}), ("no numbers here", set()),
])
def test_reading_frame_numbers_out_of_an_answer(text, expected):
    assert cited_frames(text) == expected


# --- the one sentence summary -------------------------------------------------

def test_the_summary_is_one_tidy_line(index):
    client = FakeClient("  A quiet patrol,\n  with one person\n  in the restricted yard.  ")
    assert summarise(index, client=client, model="m") == \
        "A quiet patrol, with one person in the restricted yard."


def test_an_empty_patrol_needs_no_model(tmp_path):
    db = Index(tmp_path / "empty.db")
    db.clear()
    client = FakeClient("anything")
    assert summarise(db, client=client, model="m") == "Nothing was recorded on this patrol."
    assert client.calls == []
    db.close()


def test_the_summary_is_saved_and_read_back(index):
    index.set_note("summary", "A quiet patrol.")
    assert index.note("summary") == "A quiet patrol."
    assert index.note("missing") is None
