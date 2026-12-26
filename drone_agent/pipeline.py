"""Joins the steps: frame + telemetry -> vision -> index -> rules -> alerts."""
from .index import Index
from .inputs import match_telemetry
from .models import Telemetry, TextFrame
from .rules import check_frame


def process(frames: list[TextFrame], telemetry: list[Telemetry], vision, index: Index) -> None:
    for frame in frames:
        position = match_telemetry(frame, telemetry)
        analysis = None
        errors = []

        try:
            analysis = vision.analyse(frame)
        except Exception as error:  # one bad frame must not stop the patrol
            errors.append(f"vision failed: {error}")
        if position is None:
            errors.append("no telemetry close to this time, zone unknown")

        # Read the past before saving this frame, so it does not count itself.
        earlier = index.person_times(position.zone, frame.time) if position else []
        index.add_frame(frame, position, analysis, "; ".join(errors) or None)

        if analysis and position:
            for alert in check_frame(frame.frame_id, frame.time, position.zone, analysis, earlier):
                index.save_alert(alert)
