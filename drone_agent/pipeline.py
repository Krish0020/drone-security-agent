"""Joins the steps: frame + telemetry -> vision -> index -> rules -> alerts."""
from datetime import datetime

from . import config
from .index import Index
from .inputs import match_telemetry
from .logbook import write_log
from .models import FrameAnalysis, Telemetry, TextFrame
from .rules import check_frame, count_visits


def vehicle_visits(analysis: FrameAnalysis, moment: datetime,
                   index: Index) -> dict[tuple[str, str], int]:
    """Count today's visits for each vehicle. Without a colour we cannot compare, so skip it."""
    seen = {(o.colour, o.label) for o in analysis.objects if o.kind == "vehicle" and o.colour}
    return {
        (colour, label): count_visits(index.vehicle_times(colour, label, moment) + [moment],
                                      config.VEHICLE_VISIT_GAP_SECONDS)
        for colour, label in sorted(seen)
    }


def process(frames: list[TextFrame], telemetry: list[Telemetry], vision, index: Index,
            remember: bool = True) -> None:
    """remember=False makes the agent judge every frame on its own.

    That is the setting Experiment B compares against. With it off the agent cannot
    see that a person keeps coming back, or that this truck is here for the third
    time, so loitering and repeated movement can never fire.
    """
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
        earlier = index.person_times(position.zone, frame.time) if position and remember else []
        log = None
        if analysis and position:
            visits = vehicle_visits(analysis, frame.time, index) if remember else {}
            log = write_log(frame.time, position.zone, analysis, visits)
        index.add_frame(frame, position, analysis, log, "; ".join(errors) or None)

        if analysis and position:
            for alert in check_frame(frame.frame_id, frame.time, position.zone, analysis, earlier):
                index.save_alert(alert)
