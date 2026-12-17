from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .core.simulation import BASE, EVENTS, SCENARIOS

Zone = Literal[tuple(BASE["zones"])]
Level = Annotated[int, Field(ge=0, le=5)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Login(Input):
    role: Literal["attendee", "organizer"] = "attendee"
    password: str = Field("", max_length=200)


class Profile(Input):
    noise: Level = 3
    light: Level = 2
    crowd: Level = 3
    pace: float = Field(1.2, ge=0.4, le=2)
    strict: bool = True
    wheelchair: bool = False
    quiet: bool = True
    predictable: bool = False
    communication: Literal["Speech", "Text", "Visual cards"] = "Speech"
    recovery: str = Field("", max_length=150)
    motion: bool = False
    contrast: bool = False


class Trip(Input):
    start: Zone
    end: Zone


class Booking(Trip):
    request_id: str | None = Field(None, pattern="^[a-zA-Z0-9_-]{8,80}$")
    version: int | None = Field(None, ge=1, lt=2**53)
    path: list[Zone] = Field(min_length=2, max_length=12)


class Request(Input):
    request_id: str | None = Field(None, pattern="^[a-zA-Z0-9_-]{8,80}$")
    zone: Zone
    category: Literal[
        "Too loud",
        "Too crowded",
        "Too bright",
        "Need quiet space",
        "Need staff assistance",
        "Help me exit",
        "I need time to recover",
        "I prefer non-verbal communication",
    ]
    message: str = Field("", max_length=240)
    consent: bool


class Status(Input):
    status: Literal["acknowledged", "resolved"]


class Scenario(Input):
    scenario: Literal[tuple(SCENARIOS)]


class Pathway(Input):
    open: bool


class Demand(Input):
    count: int = Field(ge=1, le=1000)


class Journey(Input):
    selected: list[Literal[tuple(e["zone"] for e in EVENTS)]] = Field(
        max_length=len(EVENTS)
    )
