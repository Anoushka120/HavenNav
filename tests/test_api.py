import secrets
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from backend import local_api as api
from backend.application import Problem, book, refresh
from backend.repository import transaction
from backend.security import seed


@pytest.fixture
def clients(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB", str(tmp_path / "test.db"))
    password = secrets.token_hex(12)
    with transaction(api.DB) as repo:
        seed(repo, password)

    def connect(body):
        c = TestClient(api.app)
        c.headers["Authorization"] = (
            "Bearer " + c.post("/auth/login", json=body).json()["token"]
        )
        return c

    return connect({}), connect({}), connect(dict(role="organizer", password=password))


trip = dict(start="gate", end="market")


def test_private(clients):
    a, b, o = clients
    assert a.patch("/profiles/me", json={"noise": 5}).json()["noise"] == 5
    assert b.get("/profiles/me").json()["noise"] == 3
    assert (
        b.patch(
            "/profiles/me", json=dict(user=a.get("/auth/me").json()["user"])
        ).status_code
        == 422
    )
    assert b.get("/organizer/checkins").status_code == 403
    assert b.post("/organizer/simulation/reset").status_code == 403
    assert TestClient(api.app).get("/organizer/alerts").status_code == 401
    assert (
        o.post("/organizer/scenarios", json={"scenario": "invalid"}).status_code == 422
    )
    assert a.post("/route", json={"start": "bad"}).status_code == 422
    assert a.post("/auth/logout").is_success
    assert a.get("/profiles/me").status_code == 401


def test_help(clients):
    a, b, o = clients
    body = dict(zone="gate", category="Need quiet space")
    assert a.post("/checkin", json=body).status_code == 422
    r = a.post("/checkin", json=dict(body, consent=True)).json()
    assert r["suggestion"]["route"]["available"]
    assert not b.get("/checkins/me").json()
    path = "/organizer/checkins/" + r["id"]
    assert b.patch(path, json=dict(status="resolved")).status_code == 403
    for s in ["acknowledged", "resolved"]:
        assert o.patch(path, json=dict(status=s)).is_success
        assert a.get("/checkins/me").json()[0]["status"] == s


def test_scenarios(clients):
    a, b, o = clients
    for _ in range(2):
        o.post("/organizer/scenarios", json=dict(scenario="surge"))
    assert len(o.get("/organizer/alerts").json()) == 1
    assert a.post("/route", json=trip).json()["path"][1] == "cocoa"
    assert o.patch("/organizer/pathways/gate-cocoa", json={"open": False}).is_success
    assert a.post("/route", json=trip).json()["path"][1] != "cocoa"
    o.post("/organizer/scenarios", json=dict(scenario="a"))
    assert a.get("/quiet-spaces").json()[0]["zone"]["id"] == "b"


@pytest.mark.parametrize("status", ["cancelled", "completed", "expired"])
def test_reservation(clients, status):
    a, b, o = clients
    path = a.post("/route", json=trip).json()["path"]
    r = a.post("/reservations", json=dict(trip, path=path)).json()
    assert a.post("/reservations", json=dict(trip, path=path)).status_code == 409
    assert a.get("/venue").json()["zones"]["market"]["reserved"] == 1
    url = "/reservations/" + r["id"]
    assert b.delete(url).status_code == 404
    if status == "expired":
        with transaction(api.DB) as repo:
            repo.save("reservation", r["id"], dict(r, expires=0))
    elif status == "completed":
        a.post(url + "/complete")
    else:
        a.delete(url)
    assert a.get("/reservations/me").json()[0]["status"] == status
    assert a.get("/venue").json()["zones"]["market"]["reserved"] == 0


def test_race(clients):
    a, b, o = clients
    ids = [c.get("/auth/me").json()["user"] for c in [a, b]]
    with transaction(api.DB) as repo:
        g = refresh(repo)
        g["zones"]["market"]["capacity"] = g["zones"]["market"]["count"] + 1
        repo.save("state", "venue", g)

    def try_book(uid):
        try:
            with transaction(api.DB) as repo:
                book(repo, uid, "gate", "market", ["gate", "stage", "market"])
            return True
        except Problem:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(try_book, ids)) == 1


def test_reset(clients):
    a, b, o = clients
    o.post("/organizer/scenarios", json={"scenario": "mass"})
    assert (
        o.get("/organizer/analytics").json()["evaluation"]["rows"][2]["violations"] == 0
    )
    o.post("/organizer/simulation/reset")
    assert not o.get("/organizer/analytics").json()["evaluation"]
    assert not any(r["status"] != "resolved" for r in o.get("/organizer/alerts").json())
    assert (
        a.post(
            "/checkin", json=dict(category="Too loud", zone="gate", consent=False)
        ).status_code
        == 422
    )


def test_revalidate(clients):
    a, b, o = clients
    booking = a.post("/reservations", json=dict(trip, path=["gate", "stage", "market"]))
    assert booking.is_success
    o.patch("/organizer/pathways/stage-market", json={"open": False})
    assert a.get("/reservations/me").json()[0]["status"] == "cancelled"
    assert a.get("/venue").json()["zones"]["market"]["reserved"] == 0
