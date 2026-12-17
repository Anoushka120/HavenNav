"""Local bearer adapter. Only this module and local seeding use local identity records."""

from time import time
from typing import ContextManager, Protocol

from .contracts import LocalAccounts, Principal, Problem


class LocalStore(Protocol):
    def atomic(self) -> ContextManager[LocalAccounts]: ...


from .models import Login
from .security import digest, login


class LocalVerifier:
    def __init__(self, repo):
        self.repo = repo

    def verify(self, token: str) -> Principal:
        key = digest(token)
        data = self.repo.get("session", key)
        if (
            not data
            or data["expires"] <= time()
            or data.get("role") not in ("attendee", "organizer")
        ):
            raise Problem("Sign in again to continue.", 401)
        return Principal(data["user"], data["role"], key, data["expires"])

    def revoke(self, user: Principal):
        self.repo.patch("session", user.session, {"expires": 0}, {"user": user.user})


def authenticate(store: LocalStore, body: Login, peer: str):
    """Keep failed attempts even though no session is issued."""
    key = digest(body.role + "|" + peer)
    with store.atomic() as repo:
        now = time()
        attempt = repo.get("attempt", key)
        if not attempt or attempt["expires"] <= now:
            attempt = {"count": 0, "expires": now + 60}
        if attempt["count"] >= (8 if body.role == "organizer" else 60):
            raise Problem("Too many sign-in attempts. Try again in one minute.", 429)
        repo.save("attempt", key, dict(attempt, count=attempt["count"] + 1))
        session = login(repo, body.role, body.password)
    if not session:
        raise Problem("Check your organizer password.", 401)
    return session
