"""SQLite index: every frame, every object and every alert."""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from . import config
from .models import Alert, FrameAnalysis, Telemetry, TextFrame

SCHEMA = """
CREATE TABLE IF NOT EXISTS frames (
    frame_id INTEGER PRIMARY KEY,
    time TEXT NOT NULL,
    zone TEXT, x REAL, y REAL, altitude REAL, battery REAL,
    text TEXT,
    log TEXT,               -- readable sentence with context
    error TEXT              -- why a frame could not be checked, if it failed
);
CREATE TABLE IF NOT EXISTS objects (
    id INTEGER PRIMARY KEY,
    frame_id INTEGER NOT NULL REFERENCES frames(frame_id),
    kind TEXT NOT NULL, label TEXT NOT NULL,
    colour TEXT, activity TEXT, confidence REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY,
    rule TEXT NOT NULL, level TEXT NOT NULL, zone TEXT NOT NULL,
    first_frame INTEGER NOT NULL, last_frame INTEGER NOT NULL,
    first_time TEXT NOT NULL, last_time TEXT NOT NULL,
    people INTEGER NOT NULL, confidence REAL NOT NULL,
    second_look INTEGER NOT NULL, reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'   -- open, confirmed or dismissed
);
CREATE TABLE IF NOT EXISTS notes (
    key TEXT PRIMARY KEY,   -- for example "summary"
    value TEXT NOT NULL     -- saved so the deployed app needs no API key
);
"""


class Index:
    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    def clear(self) -> None:
        """Drop and recreate the tables, so an old file also gets new columns."""
        with self.db:
            for table in ("alerts", "objects", "frames", "notes"):
                self.db.execute(f"DROP TABLE {table}")
        self.db.executescript(SCHEMA)

    def add_frame(self, frame: TextFrame, telemetry: Telemetry | None,
                  analysis: FrameAnalysis | None, log: str | None,
                  error: str | None) -> None:
        t = telemetry
        with self.db:  # saves everything, or nothing if something fails
            self.db.execute(
                "INSERT INTO frames VALUES (?,?,?,?,?,?,?,?,?,?)",
                (frame.frame_id, frame.time.isoformat(), t and t.zone, t and t.x, t and t.y,
                 t and t.altitude, t and t.battery, frame.text, log, error),
            )
            for o in analysis.objects if analysis else []:
                self.db.execute(
                    "INSERT INTO objects (frame_id, kind, label, colour, activity, confidence)"
                    " VALUES (?,?,?,?,?,?)",
                    (frame.frame_id, o.kind, o.label, o.colour, o.activity, o.confidence),
                )

    def set_note(self, key: str, value: str) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO notes VALUES (?,?)", (key, value))

    def note(self, key: str) -> str | None:
        row = self.db.execute("SELECT value FROM notes WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    def person_times(self, zone: str, before: datetime) -> list[datetime]:
        """When people were seen in this zone during the repeat window."""
        start = before - timedelta(seconds=config.REPEAT_WINDOW_SECONDS)
        rows = self.db.execute(
            "SELECT DISTINCT f.time FROM frames f JOIN objects o USING (frame_id)"
            " WHERE o.kind = 'person' AND f.zone = ? AND f.time >= ? AND f.time < ?",
            (zone, start.isoformat(), before.isoformat()),
        )
        return [datetime.fromisoformat(row["time"]) for row in rows]

    def vehicle_times(self, colour: str, label: str, before: datetime) -> list[datetime]:
        """When a vehicle of this colour and type was seen earlier on the same day, anywhere."""
        rows = self.db.execute(
            "SELECT DISTINCT f.time FROM frames f JOIN objects o USING (frame_id)"
            " WHERE o.kind = 'vehicle' AND o.colour = ? AND o.label = ?"
            " AND f.time >= ? AND f.time < ?",
            (colour, label, before.date().isoformat(), before.isoformat()),
        )
        return [datetime.fromisoformat(row["time"]) for row in rows]

    def save_alert(self, alert: Alert) -> bool:
        """Save an alert. Return False if it only updated a recent open one."""
        since = alert.time - timedelta(seconds=config.MERGE_SECONDS)
        old = self.db.execute(
            "SELECT * FROM alerts WHERE rule = ? AND zone = ? AND status = 'open'"
            " AND last_time >= ? ORDER BY last_time DESC, id DESC LIMIT 1",
            (alert.rule, alert.zone, since.isoformat()),
        ).fetchone()

        # More people than before is new information, so it gets its own alert.
        if old and alert.people <= old["people"]:
            confidence = max(old["confidence"], alert.confidence)
            with self.db:
                self.db.execute(
                    "UPDATE alerts SET last_frame=?, last_time=?, confidence=?, second_look=?"
                    " WHERE id=?",
                    (alert.frame_id, alert.time.isoformat(), confidence,
                     confidence < config.LOW_CONFIDENCE, old["id"]),
                )
            return False

        with self.db:
            self.db.execute(
                "INSERT INTO alerts (rule, level, zone, first_frame, last_frame, first_time,"
                " last_time, people, confidence, second_look, reason)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (alert.rule, alert.level, alert.zone, alert.frame_id, alert.frame_id,
                 alert.time.isoformat(), alert.time.isoformat(), alert.people,
                 alert.confidence, alert.second_look, alert.reason),
            )
        return True

    def alerts(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM alerts ORDER BY first_time, id").fetchall()

    def frames(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM frames ORDER BY time").fetchall()

    def objects(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM objects ORDER BY id").fetchall()

    def failed_frames(self) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM frames WHERE error IS NOT NULL ORDER BY time").fetchall()

    def review_alert(self, alert_id: int, status: str) -> None:
        """A human confirms or dismisses an alert. Code never does this by itself."""
        if status not in ("confirmed", "dismissed"):
            raise ValueError("status must be 'confirmed' or 'dismissed'")
        with self.db:
            changed = self.db.execute(
                "UPDATE alerts SET status = ? WHERE id = ?", (status, alert_id)).rowcount
        if not changed:
            raise ValueError(f"no alert with id {alert_id}")

    def search(self, obj: str | None = None, zone: str | None = None,
               start: str | None = None, end: str | None = None) -> list[sqlite3.Row]:
        """Find frames. start and end are clock times such as '22:00'."""
        where, values = [], []
        if obj:
            where.append("EXISTS (SELECT 1 FROM objects o WHERE o.frame_id = f.frame_id"
                         " AND (o.kind IN (?, ?) OR o.label IN (?, ?)))")
            word = obj.lower()
            single = "person" if word == "people" else word.removesuffix("s")
            values += [word, single] * 2
        if zone:
            where.append("f.zone = ?")
            values.append(zone)
        clock = "substr(f.time, 12, 5)"
        if start and end and start > end:  # crosses midnight, e.g. 22:00 to 02:00
            where.append(f"({clock} >= ? OR {clock} <= ?)")
            values += [start, end]
        else:
            if start:
                where.append(f"{clock} >= ?")
                values.append(start)
            if end:
                where.append(f"{clock} <= ?")
                values.append(end)
        sql = "SELECT f.* FROM frames f"
        if where:
            sql += " WHERE " + " AND ".join(where)
        return self.db.execute(sql + " ORDER BY f.time", values).fetchall()
