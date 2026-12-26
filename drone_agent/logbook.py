"""Turns one checked frame into a readable log sentence, using earlier frames as context."""
from collections import Counter
from datetime import datetime

from . import config
from .models import DetectedObject, FrameAnalysis


def describe(item: DetectedObject, count: int) -> str:
    label = item.label
    if count > 1:
        label = f"{count} " + ("people" if label == "person" else label + "s")
    words = ["possible"] if item.confidence < config.LOW_CONFIDENCE else []
    words += [item.colour] if item.colour else []
    words.append(label)
    words += [f"({item.activity})"] if item.activity else []
    return " ".join(words)


def write_log(moment: datetime, zone: str, analysis: FrameAnalysis,
              vehicle_visits: dict[tuple[str, str], int]) -> str:
    """vehicle_visits: (colour, label) -> which visit this is today."""
    place = zone.replace("_", " ")
    clock = moment.strftime("%H:%M")
    if not analysis.objects:
        return f"Nothing found at {place}, {clock}."

    # Identical objects are written once with a count.
    counted = Counter(item.model_dump_json() for item in analysis.objects)
    names = [describe(DetectedObject.model_validate_json(key), n) for key, n in counted.items()]
    sentence = f"{', '.join(names)} spotted at {place}, {clock}."
    for (colour, label), visit in vehicle_visits.items():
        if visit > 1:
            sentence += (f" A {colour} {label} was also seen earlier: visit {visit} today"
                         " (same colour and type, not confirmed as the same vehicle).")
    return sentence[0].upper() + sentence[1:]
