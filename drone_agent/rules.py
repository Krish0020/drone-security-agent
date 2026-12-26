"""Alert rules. Plain Python, no AI, so the same input always gives the same alert."""
from datetime import datetime, timedelta

from . import config
from .models import Alert, DetectedObject, FrameAnalysis


def in_restricted_hours(moment: datetime) -> bool:
    # The range crosses midnight, so this is "or", not "and".
    return moment.time() >= config.RESTRICTED_START or moment.time() < config.RESTRICTED_END


def could_be_person(item: DetectedObject) -> bool:
    """A thief may look like an unclear shape or an unclear animal, so include those."""
    if item.kind in ("person", "unknown"):
        return True
    return item.kind == "animal" and item.confidence < config.LOW_CONFIDENCE


def count_visits(times: list[datetime]) -> int:
    """Sightings with a long enough gap between them count as separate visits."""
    visits = 0
    previous = None
    gap = timedelta(seconds=config.NEW_VISIT_GAP_SECONDS)
    for moment in sorted(times):
        if previous is None or moment - previous > gap:
            visits += 1
        previous = moment
    return visits


def check_frame(
    frame_id: int,
    moment: datetime,
    zone: str,
    analysis: FrameAnalysis,
    earlier_sightings: list[datetime],
) -> list[Alert]:
    """Return every alert for one frame.

    earlier_sightings: times people were seen in this zone inside the repeat window.
    """
    alerts = []
    suspects = [o for o in analysis.objects if could_be_person(o)]
    people = [o for o in analysis.objects if o.kind == "person"]
    fires = [o for o in analysis.objects if o.kind == "fire"]

    def add(rule: str, level: str, confidence: float, reason: str) -> None:
        alerts.append(Alert(
            rule=rule, level=level, zone=zone, frame_id=frame_id, time=moment,
            people=len(suspects), confidence=confidence,
            second_look=confidence < config.LOW_CONFIDENCE, reason=reason,
        ))

    if suspects:
        best = max(o.confidence for o in suspects)
        if zone in config.RESTRICTED_ZONES:
            add("RESTRICTED_ZONE", "HIGH", best, "Person or possible person in a restricted zone")
        elif zone in config.NIGHT_CONTROLLED_ZONES and in_restricted_hours(moment):
            add("RESTRICTED_HOURS", "HIGH", best, "Person or possible person here during restricted hours")

    if fires:
        add("FIRE", "HIGH", max(o.confidence for o in fires), "Fire or smoke")

    if len(people) > config.MAX_EXPECTED_PEOPLE:
        # With a limit of 2, the alert is only as sure as the 3rd most certain person.
        ranked = sorted((o.confidence for o in people), reverse=True)
        add("TOO_MANY_PEOPLE", "MEDIUM", ranked[config.MAX_EXPECTED_PEOPLE],
            f"{len(people)} people seen, {config.MAX_EXPECTED_PEOPLE} expected")

    if people and zone in config.GOODS_ZONES:
        visits = count_visits(earlier_sightings + [moment])
        if visits >= config.REPEAT_VISITS:
            add("REPEATED_MOVEMENT", "MEDIUM", max(o.confidence for o in people),
                f"{visits} separate visits near goods; same person not confirmed")

    return alerts
