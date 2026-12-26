"""Alert rules. Plain Python, no AI, so the same input always gives the same alert."""
from datetime import datetime, timedelta

from . import config
from .models import Alert, DetectedObject, FrameAnalysis


# What a human should do about each alert.
RECOMMENDATIONS = {
    "RESTRICTED_ZONE": "Keep the drone on this spot and send a guard to the zone.",
    "RESTRICTED_HOURS": "Keep the drone on this spot and send a guard to the zone.",
    "FIRE": "Check for fire now, clear people from the area and call the fire service if confirmed.",
    "TOO_MANY_PEOPLE": "Ask the guards on duty who the extra person is.",
    "LOITERING": "Radio the gate guard. If it is not the guard, send someone to the gate.",
    "SUSPICIOUS_ACTIVITY": "Fly closer to see the person, and warn the nearest guard.",
    "REPEATED_MOVEMENT": "Compare the visits, then check that the goods are untouched.",
}


def recommend(rule: str, second_look: bool) -> str:
    advice = RECOMMENDATIONS[rule]
    return f"First check the frame again or send the drone back. Then: {advice}" if second_look else advice


def in_restricted_hours(moment: datetime) -> bool:
    # The range crosses midnight, so this is "or", not "and".
    return moment.time() >= config.RESTRICTED_START or moment.time() < config.RESTRICTED_END


def could_be_person(item: DetectedObject) -> bool:
    """A thief may look like an unclear shape or an unclear animal, so include those."""
    if item.kind in ("person", "unknown"):
        return True
    return item.kind == "animal" and item.confidence < config.LOW_CONFIDENCE


def expected_people(zone: str, moment: datetime) -> int:
    if in_restricted_hours(moment):
        return config.NIGHT_EXPECTED_PEOPLE.get(zone, config.MAX_EXPECTED_PEOPLE)
    return config.MAX_EXPECTED_PEOPLE


def seconds_in_view(times: list[datetime]) -> float:
    """How long the latest visit has lasted. A long gap means an earlier visit ended."""
    ordered = sorted(times, reverse=True)
    start = ordered[0]
    for moment in ordered[1:]:
        if (start - moment).total_seconds() > config.NEW_VISIT_GAP_SECONDS:
            break
        start = moment
    return (ordered[0] - start).total_seconds()


def count_visits(times: list[datetime], gap_seconds: int = config.NEW_VISIT_GAP_SECONDS) -> int:
    """Sightings with a long enough gap between them count as separate visits."""
    visits = 0
    previous = None
    gap = timedelta(seconds=gap_seconds)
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

    # A hiding or climbing person matters even if the number of people is normal.
    # In controlled zones the HIGH alert above already covers it.
    sneaking = [o for o in people if o.activity in config.SUSPICIOUS_ACTIVITIES]
    if sneaking and not any(a.rule.startswith("RESTRICTED") for a in alerts):
        clearest = max(sneaking, key=lambda o: o.confidence)
        add("SUSPICIOUS_ACTIVITY", "MEDIUM", clearest.confidence, f"Person {clearest.activity}")

    if people and zone in config.LOITER_ZONES and in_restricted_hours(moment):
        if seconds_in_view(earlier_sightings + [moment]) >= config.LOITER_SECONDS:
            add("LOITERING", "MEDIUM", max(o.confidence for o in people),
                f"Person loitering for at least {config.LOITER_SECONDS} seconds")

    limit = expected_people(zone, moment)
    if len(people) > limit:
        # With a limit of 2, the alert is only as sure as the 3rd most certain person.
        ranked = sorted((o.confidence for o in people), reverse=True)
        add("TOO_MANY_PEOPLE", "MEDIUM", ranked[limit],
            f"{len(people)} people seen, at most {limit} expected")

    if people and zone in config.GOODS_ZONES:
        visits = count_visits(earlier_sightings + [moment])
        if visits >= config.REPEAT_VISITS:
            add("REPEATED_MOVEMENT", "MEDIUM", max(o.confidence for o in people),
                f"{visits} separate visits near goods; same person not confirmed")

    return alerts
