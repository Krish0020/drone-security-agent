"""The shapes of our data. Pydantic rejects anything that does not fit."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .config import ZONES


class Telemetry(BaseModel):
    time: datetime
    zone: str
    x: float
    y: float
    altitude: float = Field(ge=0)
    battery: float = Field(ge=0, le=100)

    @field_validator("zone")
    @classmethod
    def zone_must_exist(cls, value: str) -> str:
        if value not in ZONES:
            raise ValueError(f"unknown zone '{value}'")
        return value


class TextFrame(BaseModel):
    frame_id: int
    time: datetime
    text: str


class DetectedObject(BaseModel):
    kind: Literal["person", "animal", "vehicle", "fire", "unknown", "other"]
    label: str
    colour: str | None = None
    activity: str | None = None
    confidence: float = Field(ge=0, le=1)


class FrameAnalysis(BaseModel):
    """What the vision step must return for every frame."""

    objects: list[DetectedObject]


class Alert(BaseModel):
    rule: str
    level: Literal["HIGH", "MEDIUM"]
    zone: str
    frame_id: int
    time: datetime
    people: int
    confidence: float
    second_look: bool
    reason: str
