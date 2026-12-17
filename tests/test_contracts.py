import secrets
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import FrozenInstanceError
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from backend import local_api
from backend.application import refresh
from backend.contracts import Conflict, Principal, Problem, VenueChange
from backend.core.routing import DEFAULT
from backend.explanations import Reading, WalkFacts
from backend.models import Booking, Profile, Request, Scenario, Status, Trip
from backend.repository import SQLiteStore
from backend.services import Services


# Any new adapter should implement this fixture and run the same boundary tests.
@pytest.fixture
def store(tmp_path):
    db = SQLiteStore(tmp_path / "contracts.db")
    with db.atomic() as repo:
        for uid in ["alex", "sam"]:
            repo.create("profile", uid, dict(DEFAULT, user=uid))
        refresh(repo, now=1000)
    return db


def person(repo, name="alex", at=1000):
    return Services(repo, Principal(name, "attendee"), clock=lambda: at)


def staff(repo):
    return Services(repo, Principal("staff", "organizer"), clock=lambda: 1000)


trip = Trip(start="gate", end="market")


def booking(svc):
    preview = svc.directions(trip)
    return Booking(
        **trip.model_dump(),
        version=preview["version"],
        path=preview["path"],
        request_id="sample-001",
    )


def test_snapshot_cas(store):
    with store.atomic() as repo:
        g = repo.snapshot()
        fresh = deepcopy(g)
        fresh["version"] += 1
        repo.apply_venue(VenueChange(g["version"], fresh))
        with pytest.raises(Conflict):
            repo.apply_venue(VenueChange(g["version"], fresh))
        assert repo.snapshot() == fresh
        assert len(repo.telemetry(1)) == 1


def test_conflicting_acceptance(store):
    with store.atomic() as repo:
        req = booking(person(repo))
    with store.atomic() as repo:
        staff(repo).scenario(Scenario(scenario="surge"))
    with pytest.raises(Conflict), store.atomic() as repo:
        person(repo).accept(req)
    with store.atomic() as repo:
        assert list(repo.active_holds()) == []


def test_retry_concurrently(store):
    with store.atomic() as repo:
        req = booking(person(repo))
    gate = Barrier(2)

    def commit(_):
        gate.wait(timeout=10)
        with store.atomic() as repo:
            return person(repo).accept(req)["id"]

    with ThreadPoolExecutor(2) as pool:
        assert len(set(pool.map(commit, range(2)))) == 1
    with store.atomic() as repo:
        assert len(list(repo.active_holds())) == 1
        assert repo.snapshot()["zones"]["market"]["reserved"] == 1
        with pytest.raises(Problem):
            person(repo).accept(req.model_copy(update={"end": "a"}))


@pytest.mark.parametrize("status", ["completed", "cancelled"])
def test_release_retry(store, status):
    with store.atomic() as repo:
        cmd = person(repo)
        req = booking(cmd)
        key = cmd.accept(req)["id"]
        with pytest.raises(Problem) as e:
            person(repo, "sam").finish(key, status)
        assert e.value.status == 404
        first = cmd.finish(key, status)
        assert first == cmd.finish(key, status) == cmd.accept(req)
        assert repo.snapshot()["zones"]["market"]["reserved"] == 0
        assert not any(e["reserved"] for e in repo.snapshot()["edges"])


def test_expiry_boundary(store):
    with store.atomic() as repo:
        client = person(repo)
        client.accept(booking(client))
        assert person(repo, at=1899).mine()[0]["status"] == "active"
        assert person(repo, at=1900).mine()[0]["status"] == "expired"
        assert not list(repo.active_holds())


def test_partial_failure(store):
    with pytest.raises(RuntimeError), store.atomic() as repo:
        client = person(repo)
        client.accept(booking(client))
        raise RuntimeError("abort before commit")
    with store.atomic() as repo:
        assert not list(repo.active_holds())
        assert not repo.page("receipt").items
        assert repo.snapshot()["zones"]["market"]["reserved"] == 0


def test_disallow_unbalanced_ledger(store):
    with store.atomic() as repo:
        graph = repo.snapshot()
        graph["edges"][0]["reserved"] = 1
        graph["version"] += 1
        with pytest.raises(Conflict):
            repo.apply_venue(VenueChange(1, graph))
        assert not repo.snapshot()["edges"][0]["reserved"]


def test_alert_insert_and_conditional_patch(store):
    with store.atomic() as repo:
        staff(repo).scenario(Scenario(scenario="surge"))
        item = repo.latest_alert("stage")
        assert repo.create_alert(item) == item
        assert repo.counts()["active"] == 1
        staff(repo).respond("alert", item["id"], Status(status="acknowledged"))
        with pytest.raises(Conflict):
            repo.patch(
                "alert", item["id"], {"status": "resolved"}, {"status": "pending"}
            )


def test_roles_and_consent_without_http(store):
    with store.atomic() as repo:
        a = person(repo)
        o = staff(repo)
        for call in [
            lambda: a.tick(),
            lambda: a.analytics(),
            lambda: a.queue("audit"),
            lambda: o.profile(),
            lambda: o.directions(trip),
            lambda: a.checkin(Request(consent=False, zone="a", category="Too loud")),
        ]:
            with pytest.raises(Problem):
                call()
        assert not o.queue("checkin").items
        assert not o.queue("audit").items


def test_service_pagination_and_audit(store):
    with store.atomic() as repo:
        req = Request(
            zone="gate",
            category="Too loud",
            consent=True,
            message="private",
            request_id="check-123",
        )
        a = person(repo)
        o = staff(repo)
        first = a.checkin(req)
        assert first == a.checkin(req)
        assert first != person(repo, "sam").checkin(req)
        assert len(a.requests().items) == 1
        current = o.queue("checkin", 1)
        assert current.next_cursor
        o.respond("checkin", first["id"], Status(status="acknowledged"))
        assert o.queue("checkin", 1, current.next_cursor).items[0]["id"] == first["id"]
        assert "private" not in str(o.queue("audit").items)
        for n in [-1, 0, 101]:
            with pytest.raises(Problem):
                o.queue("alert", n)


def test_explanation_isolation_and_fallback(store):
    class Offline:
        source = "unavailable"

        def explain_route(self, facts):
            assert isinstance(facts, WalkFacts)
            assert "private" not in str(facts)
            with pytest.raises(FrozenInstanceError):
                facts.names = ()
            raise TimeoutError

        def summarize(self, facts):
            assert isinstance(facts, Reading)
            raise ConnectionError

    with store.atomic() as repo:
        a = person(repo)
        a.provider = Offline()
        a.update(Profile(recovery="private"))
        assert a.directions(trip)["source"] == "rule_based"
        assert repo.snapshot()["zones"]["gate"]["source"] == "rule_based"
        staff(repo).scenario(Scenario(scenario="stale"))
        assert not a.directions(trip)["available"]


def test_rate_and_cache_headers(tmp_path, monkeypatch):
    monkeypatch.setattr(local_api, "DB", str(tmp_path / "login.db"))
    client = TestClient(local_api.app)
    for i in range(8):
        assert (
            client.post(
                "/auth/login",
                json={"role": "organizer", "password": secrets.token_urlsafe(8)},
            ).status_code
            == 401
        )
    assert client.post("/auth/login", json={"role": "organizer"}).status_code == 429
    ok = client.post("/auth/login", json={})
    assert ok.is_success and ok.headers["cache-control"] == "no-store"
    assert "session" not in ok.json()


def test_retention(store):
    with store.atomic() as repo:
        repo.create("user", "alex", {"created": 1, "role": "attendee"})
        repo.create("session", "old", {"expires": 10})
        repo.create("checkin", "live", dict(created=1, status="pending"))
        repo.create("checkin", "done", dict(created=1, status="resolved"))
        repo.prune(40 * 86400)
        assert not repo.get("user", "alex") and not repo.get("profile", "alex")
        assert not repo.get("session", "old") and not repo.get("checkin", "done")
        assert repo.get("checkin", "live")
