"""Questions about the patrol, answered only from the index.

The rule here is that the agent may not use anything it did not read out of
SQLite. Two things enforce it, and the second one is the important one:

1. The prompt says to answer only from the lines given, or say "I don't know".
2. After the answer comes back, every frame number in it is checked against the
   frames that were actually sent. If the model cites a frame it was never
   given, the answer is thrown away and becomes "I don't know".

A prompt is a request. The check is what makes it true.
"""
import os
import re

from . import config
from .gemini_vision import DEFAULT_MODEL, ask_text, build_client


def default_model() -> str:
    """The model GeminiVision would use, so the same .env override applies here."""
    return os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL
from .index import Index

MAX_FRAMES = 60          # how many frames fit in one question
DONT_KNOW = "I don't know. The patrol record does not answer that."

QUESTION_PROMPT = """You are a security analyst. Below is the complete record of
what a drone saw on its patrol. Each line is one frame.

{facts}

Question: {question}

Rules for your answer:
- Use ONLY the lines above. Do not use anything you know from elsewhere.
- Cite the frames you used, written as "frame 7".
- If the lines above do not answer the question, reply with exactly: {dont_know}
- Two or three sentences at most. No preamble."""

SUMMARY_PROMPT = """Below is the complete record of a drone's security patrol.

{facts}

Write ONE sentence summarising the whole patrol for the site owner. Say what was
seen and whether anything needs attention. Use only the lines above. No preamble,
no frame numbers, one sentence only."""


def frame_line(row) -> str:
    """One frame as one readable line, built from the index and nothing else."""
    body = row["log"] or row["text"] or ""
    if row["error"]:
        body = f"NOT CHECKED ({row['error']})"
    return f"frame {row['frame_id']}, {row['time'][11:16]}, {row['zone'] or 'zone unknown'}: {body}"


def relevant_frames(question: str, index: Index) -> list:
    """Narrow the record by zone and object when the question names one.

    With 24 frames this barely matters. It is here because it is what keeps the
    cost flat when the patrol is four hours long instead of four minutes.
    """
    words = set(re.findall(r"[a-z]+", question.lower()))
    zones = [z for z in config.ZONES if set(z.split("_")) & words]
    labels = sorted({o["label"] for o in index.objects()} & words)

    if not zones and not labels:
        rows = index.frames()
    else:
        rows = []
        for zone in zones or [None]:
            for label in labels or [None]:
                rows += index.search(label, zone, None, None)

    seen, unique = set(), []
    for row in sorted(rows, key=lambda r: r["frame_id"]):
        if row["frame_id"] not in seen:
            seen.add(row["frame_id"])
            unique.append(row)
    return unique[:MAX_FRAMES]


def cited_frames(text: str) -> set[int]:
    return {int(n) for n in re.findall(r"frames?\s+(\d+)", text, re.IGNORECASE)}


def answer(question: str, index: Index, client=None, model: str | None = None,
           sleep=None) -> tuple[str, list[int]]:
    """Returns the answer and the frame numbers it is built on."""
    if not question.strip():
        return DONT_KNOW, []

    rows = relevant_frames(question, index)
    if not rows:
        return DONT_KNOW, []        # nothing to read, so do not pay for a call

    allowed = {row["frame_id"] for row in rows}
    facts = "\n".join(frame_line(row) for row in rows)
    prompt = QUESTION_PROMPT.format(facts=facts, question=question.strip(),
                                    dont_know=DONT_KNOW)

    client = client or build_client()
    kwargs = {"sleep": sleep} if sleep else {}
    reply = ask_text(client, model or default_model(), prompt, **kwargs).strip()

    used = cited_frames(reply)
    invented = used - allowed
    if invented:
        # The model pointed at frames it was never shown, so the answer is not
        # grounded and we do not pass it on.
        return DONT_KNOW, []
    return reply, sorted(used)


def summarise(index: Index, client=None, model: str | None = None, sleep=None) -> str:
    rows = index.frames()
    if not rows:
        return "Nothing was recorded on this patrol."
    facts = "\n".join(frame_line(row) for row in rows[:MAX_FRAMES])
    client = client or build_client()
    kwargs = {"sleep": sleep} if sleep else {}
    sentence = ask_text(client, model or default_model(),
                        SUMMARY_PROMPT.format(facts=facts), **kwargs).strip()
    return " ".join(sentence.split())
