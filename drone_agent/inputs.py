"""Load the telemetry CSV and the text frames, and match them by time."""
import csv
import json
from pathlib import Path

from .config import TELEMETRY_TOLERANCE_SECONDS
from .models import Telemetry, TextFrame


def load_telemetry(path: Path) -> list[Telemetry]:
    rows = []
    with open(path, newline="", encoding="utf-8") as file:
        for line_number, row in enumerate(csv.DictReader(file), start=2):
            try:
                rows.append(Telemetry(**row))
            except ValueError as error:
                raise ValueError(f"{path} line {line_number}: {error}") from error
    return rows


def load_text_frames(path: Path) -> list[TextFrame]:
    """One JSON object per line: frame_id, time, text."""
    with open(path, encoding="utf-8") as file:
        frames = [TextFrame(**json.loads(line)) for line in file if line.strip()]
    return sorted(frames, key=lambda frame: frame.time)


def match_telemetry(frame: TextFrame, rows: list[Telemetry]) -> Telemetry | None:
    """Return the nearest telemetry row, or None if nothing is close enough."""
    if not rows:
        return None
    nearest = min(rows, key=lambda row: abs((row.time - frame.time).total_seconds()))
    gap = abs((nearest.time - frame.time).total_seconds())
    return nearest if gap <= TELEMETRY_TOLERANCE_SECONDS else None
