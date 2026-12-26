"""Tests for the Gemini vision step.

No test here touches the network. A fake client stands in for the SDK, so these
run with no API key and cost nothing.
"""
from datetime import datetime

import pytest

from drone_agent.gemini_vision import SCHEMA, GeminiVision, api_key, retry_after
from drone_agent.index import Index
from drone_agent.models import TextFrame
from drone_agent.pipeline import process

FRAME = TextFrame(frame_id=1, time=datetime(2026, 12, 26, 23, 5), text="A man crouching by the fence.")
GOOD = '{"objects": [{"kind": "person", "label": "man", "colour": null, ' \
       '"activity": "crouching", "confidence": 0.9}]}'


class FakeError(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}")
        self.code = code


class FakeClient:
    """Returns each answer in turn. An Exception in the list is raised instead."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []
        self.interactions = self

    def create(self, **body):
        self.calls.append(body)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return type("Interaction", (), {"output_text": answer})()


def vision(*answers):
    waits = []
    return GeminiVision(client=FakeClient(*answers), model="test-model",
                        sleep=waits.append), waits


def test_a_good_answer_becomes_a_frame_analysis():
    gemini, _ = vision(GOOD)
    analysis = gemini.analyse(FRAME)
    assert len(analysis.objects) == 1
    assert analysis.objects[0].kind == "person"
    assert analysis.objects[0].activity == "crouching"


def test_the_frame_and_the_schema_are_sent():
    gemini, _ = vision(GOOD)
    gemini.analyse(FRAME)
    body = gemini.client.calls[0]
    assert body["model"] == "test-model"
    assert "A man crouching by the fence." in body["input"]
    assert body["response_format"]["schema"] == SCHEMA
    assert body["response_format"]["mime_type"] == "application/json"


def test_an_answer_that_does_not_fit_the_schema_is_refused():
    # The model said something plausible but wrong. Pydantic decides, not the model.
    gemini, _ = vision('{"objects": [{"kind": "alien", "label": "x", "confidence": 0.9}]}')
    with pytest.raises(Exception):
        gemini.analyse(FRAME)


def test_text_that_is_not_json_is_refused():
    gemini, _ = vision("Sorry, I cannot help with that.")
    with pytest.raises(Exception):
        gemini.analyse(FRAME)


def test_a_rate_limit_is_retried_and_the_wait_doubles():
    gemini, waits = vision(FakeError(429), FakeError(429), GOOD)
    assert len(gemini.analyse(FRAME).objects) == 1
    assert len(gemini.client.calls) == 3
    assert waits == [2.0, 4.0]


def test_it_gives_up_after_the_last_try():
    gemini, waits = vision(*[FakeError(429)] * 4)
    with pytest.raises(FakeError):
        gemini.analyse(FRAME)
    assert len(gemini.client.calls) == 4   # not retried forever
    assert len(waits) == 3


def test_a_bad_request_is_not_retried():
    # Retrying a 400 would just waste the key's quota.
    gemini, waits = vision(FakeError(400), GOOD)
    with pytest.raises(FakeError):
        gemini.analyse(FRAME)
    assert len(gemini.client.calls) == 1
    assert waits == []


@pytest.mark.parametrize("code, retried", [(429, True), (503, True), (400, False), (404, False)])
def test_which_errors_are_worth_retrying(code, retried):
    assert retry_after(FakeError(code)) is retried


def test_a_missing_key_says_what_to_do(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        api_key()


def test_the_key_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "  abc  ")
    assert api_key() == "abc"


def test_one_failed_frame_does_not_stop_the_patrol(tmp_path):
    """A frame Gemini could not read is kept with its reason, not dropped."""
    frames = [FRAME, TextFrame(frame_id=2, time=datetime(2026, 12, 26, 23, 6),
                               text="A truck at the gate.")]
    gemini = GeminiVision(client=FakeClient(FakeError(400), GOOD), model="m", sleep=lambda s: None)
    index = Index(tmp_path / "index.db")
    index.clear()
    process(frames, [], gemini, index)

    errors = {f["frame_id"]: f["error"] for f in index.failed_frames()}
    assert "vision failed" in errors[1]              # Gemini refused this one
    assert "vision failed" not in errors.get(2, "")  # the next frame was read fine
    assert len(index.frames()) == 2                  # both frames are still in the index
    index.close()
