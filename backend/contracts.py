"""Ports shared by the application and adapters. See docs/contracts.md."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Callable, ContextManager, Literal, Protocol

Record = dict[str, object]
Role = Literal["attendee", "organizer"]


class Problem(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.message = message
        self.status = status


class Conflict(Problem):
    def __init__(self):
        super().__init__("Conditions changed. Refresh and review the updated route.")


@dataclass(frozen=True)
class Principal:
    user: str
    role: Role
    session: str = field(default="", repr=False)
    expires: float | None = None

    def require(self, role: Role) -> str:
        if self.role != role or not self.user:
            raise Problem("Access denied.", 403)
        return self.user


class Verifier(Protocol):
    def verify(self, token: str) -> Principal: ...


@dataclass(frozen=True)
class Page:
    items: list[Record]
    next_cursor: int | None


@dataclass(frozen=True)
class Transition:
    id: str
    user: str
    status: Literal["expired", "cancelled", "completed"]


@dataclass(frozen=True)
class VenueChange:
    expected: int | None
    snapshot: Record
    releases: tuple[Transition, ...] = ()
    booking: Record | None = None


class Repository(Protocol):
    """Operations belong to one explicit atomic scope. Conflicts abort the scope."""

    def snapshot(self) -> Record | None: ...
    def telemetry(self, count: int) -> list[Record]: ...
    def apply_venue(self, change: VenueChange) -> int: ...
    def active_holds(self, user: str | None = None) -> Iterator[Record]: ...
    def reservation(self, key: str) -> Record | None: ...
    def latest_alert(self, zone: str) -> Record | None: ...
    def create_alert(self, item: Record) -> Record: ...
    def patch(
        self, kind: str, key: str, changes: Record, expected: Record
    ) -> Record: ...
    def page(
        self,
        kind: str,
        *,
        owner: str | None = None,
        limit: int = 50,
        before: int | None = None,
    ) -> Page: ...
    def get(self, kind: str, key: str, default=None) -> Record | None: ...
    def create(self, kind: str, key: str, item: Record) -> Record: ...
    def profile(self, user: str) -> Record: ...
    def update_profile(self, user: str, changes: Record) -> Record: ...
    def assistance(self, item: Record) -> Record: ...
    def set_plan(self, user: str, selected: list[str]) -> Record: ...
    def evaluation(self, trial: Record) -> None: ...
    def record_sample(self, at: float, zones: Record) -> None: ...
    def counts(self) -> dict[str, int]: ...
    def prune(self, now: float) -> None: ...


class LocalAccounts(Repository, Protocol):
    def save(self, kind: str, key: str, record: Record) -> Record: ...


class Store(Protocol):
    def atomic(self) -> ContextManager[Repository]: ...


BenchmarkReader = Callable[[], Record | None]
