"""Independent local regressions, using isolated SQLite stores only."""

import secrets
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from time import time

import pytest
from fastapi.testclient import TestClient

from backend import local_api as api
from backend.core.capacity import evaluate
from backend.core.routing import DEFAULT, STRATEGIES, route
from backend.core.simulation import BASE, assess, simulate
from backend.repository import transaction
from backend.security import digest, seed


@pytest.fixture
def users(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB", str(tmp_path / "audit.db"))
    secret = secrets.token_urlsafe(22)
    with transaction(api.DB) as repo:
        seed(repo, secret)

    def login(payload):
        c = TestClient(api.app)
        result = c.post("/auth/login", json=payload).json()
        assert "hash" not in result and "salt" not in result
        c.headers["Authorization"] = "Bearer " + result["token"]
        return c

    return login({}), login({}), login({"role": "organizer", "password": secret})


def test_all_staff_routes_and_cors(users):
    attendee, _, staff = users
    guest = TestClient(api.app)
    for path, ops in api.app.openapi()["paths"].items():
        if not path.startswith("/organizer/"):
            continue
        for op in ops:
            for client, code in [(guest, 401), (attendee, 403)]:
                res = client.request(op, path.replace("{id}", "unknown"), json={})
                assert res.status_code == code, (op, path, res.text)
    for origin, ok in [
        ("http://127.0.0.1:5173", True),
        ("https://untrusted.invalid", False),
    ]:
        res = guest.options(
            "/profiles/me",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "PATCH",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert (
            res.is_success == ok
            and ("access-control-allow-origin" in res.headers) == ok
        )
    assert (
        guest.post(
            "/auth/login", json={"role": "organizer", "password": "incorrect"}
        ).status_code
        == 401
    )
    assert staff.patch("/profiles/me", json={"noise": 1}).status_code == 403
    assert "token" not in attendee.get("/auth/me").json()
    with transaction(api.DB) as db:
        key = digest(attendee.headers["Authorization"].split()[1])
        db.save("session", key, dict(db.get("session", key), expires=0))
    assert attendee.get("/profiles/me").status_code == 401


def test_private_records_and_input(users):
    a, b, o = users
    message = "Mila's seat; SELECT 1 --"
    assert a.post("/profiles", json={"recovery": message}).is_success
    assert b.get("/profiles/me").json()["recovery"] == ""
    assert a.get("/profiles/me").json()["recovery"] == message
    assert message not in o.get("/organizer/analytics").text
    for data in [{"noise": 6}, {"pace": 0}, {"strict": 1}, {"role": "organizer"}]:
        assert a.patch("/profiles/me", json=data).status_code == 422
    request = dict(zone="gate", category="Help me exit", message=message)
    for consent in [0, 1, False, "yes", None]:
        assert (
            a.post("/checkin", json=dict(request, consent=consent)).status_code == 422
        )
    r = a.post("/checkin", json=dict(request, consent=True)).json()
    assert r["suggestion"]["zone"]["category"] == "exit"
    assert b.get("/checkins/me").json() == []
    assert o.get("/organizer/checkins").json()[0]["message"] == message
    assert a.patch("/journey", json=dict(selected=["stage", "stage"])).json()[
        "selected"
    ] == ["stage"]
    assert not any(x["selected"] for x in b.get("/journey").json())
    assert a.patch("/journey", json=dict(selected=["unknown"])).status_code == 422
    assert (
        a.post(
            "/reservations",
            json=dict(start="gate", end="market", path=["gate", "market"]),
        ).status_code
        == 409
    )


def test_personal_changes_do_not_generate_telemetry(users):
    a, b, o = users
    before = o.post("/organizer/simulation/reset").json()
    a.patch("/profiles/me", json={"communication": "Text"})
    assert b.get("/venue").json()["step"] == before["step"]
    body = dict(start="gate", end="market", path=["gate", "stage", "market"])
    booking = a.post("/reservations", json=body).json()
    assert b.post("/reservations/" + booking["id"] + "/complete").status_code == 404
    a.delete("/reservations/" + booking["id"])
    assert b.get("/venue").json()["step"] == before["step"]


def test_reset_rearms_alerts(users):
    _, _, o = users
    for _ in range(2):
        o.post("/organizer/simulation/reset")
        o.post("/organizer/scenarios", json={"scenario": "surge"})
        open_alerts = [
            a for a in o.get("/organizer/alerts").json() if a["status"] != "resolved"
        ]
        assert len(open_alerts) == 1
        for status in ["acknowledged", "resolved"]:
            assert (
                o.patch(
                    "/organizer/alerts/" + open_alerts[0]["id"], json={"status": status}
                ).json()["status"]
                == status
            )


def test_full_transit_cancels_existing_hold(users):
    a, _, o = users
    # Isolate the route from cocoa to ice through quiet zone A.
    for key in ["cocoa-ice", "gate-cocoa", "cocoa-market"]:
        assert o.patch("/organizer/pathways/" + key, json={"open": False}).is_success
    trip = dict(start="cocoa", end="ice")
    path = a.post("/route", json=trip).json()["path"]
    assert path == ["cocoa", "a", "ice"]
    assert a.post("/reservations", json=dict(trip, path=path)).is_success
    o.post("/organizer/scenarios", json={"scenario": "a"})
    assert not a.post("/route", json=trip).json()["available"]
    assert a.get("/reservations/me").json()[0]["status"] == "cancelled"


def test_last_path_place_http(users):
    a, b, o = users
    o.post("/organizer/simulation/reset")
    with transaction(api.DB) as repo:
        g = repo.get("state", "venue")
        for e in g["edges"]:
            if e["id"] == "gate-stage":
                e["occupancy"] = e["capacity"] - 1
            elif "gate" in (e["from"], e["to"]):
                e["open"] = False
        repo.save("state", "venue", g)
    trip = dict(start="gate", end="stage")

    def reserve(client):
        return client.post(
            "/reservations", json=dict(trip, path=["gate", "stage"])
        ).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(reserve, [a, b])) == [201, 409]
    owner = next(c for c in [a, b] if c.get("/reservations/me").json())
    assert owner.post("/route", json=trip).json()["available"]
    assert sum(e["reserved"] for e in a.get("/venue").json()["edges"]) == 1
    assert (
        sum(
            e["reserved"] for e in o.post("/organizer/simulation/reset").json()["edges"]
        )
        == 0
    )


def test_alert_on_no_usable_egress():
    g = simulate()
    for e in g["edges"]:
        if "gate" in [e["from"], e["to"]]:
            e["reserved"] = e["capacity"] - e["occupancy"]
    assert assess(g, g["zones"]["gate"], time()) == "CRITICAL"


@pytest.mark.parametrize(
    "scenario", ["normal", "surge", "stale", "closure", "flash", "multi"]
)
def test_reference_search(scenario):
    # Bellman-Ford with independently evaluated segment costs.
    g = simulate(scenario=scenario, now=500)
    for wheel, strict in [(True, True), (False, False)]:
        p = dict(DEFAULT, wheelchair=wheel, strict=strict)
        for method in STRATEGIES:
            for start in g["zones"]:
                dist = {v: float("inf") for v in g["zones"]}
                dist[start] = 0
                for _ in range(len(dist) - 1):
                    for e in g["edges"]:
                        if not e["open"] or wheel and not e["accessible"]:
                            continue
                        for u, v in [(e["from"], e["to"]), (e["to"], e["from"])]:
                            if e["oneway"] and u == e["to"]:
                                continue
                            z = g["zones"][v]
                            if strict and z["flash"] or 500 - z["updated"] > 30:
                                continue
                            d = e["distance"]
                            w = d / 100
                            if method != "shortest":
                                t = BASE["zones"][v] if method == "static" else z
                                crowd = t["count"] / t["capacity"]
                                s = (
                                    3 * max(t["noise"] - 35, 0) / 70
                                    + 2 * t["light"] / 100
                                    + 3 * crowd
                                    + 2 * t["flash"] / 100
                                ) / 17
                                w += (0.45 + d / 200) * (2.1 * s + 0.0012 * t["noise"])
                                if method == "dynamic":
                                    w += 2 * (
                                        e["occupancy"] / e["capacity"]
                                    ) ** 4 + 4 * max(0, crowd - 0.6)
                            dist[v] = min(dist[v], dist[u] + w)
                for end, value in dist.items():
                    if start == end:
                        continue
                    result = route(g, start, end, p, method, now=500)
                    assert result["available"] == (value < float("inf"))
                    if result["available"]:
                        assert result["cost"] == pytest.approx(value, abs=0.000051)
                        assert len(set(result["path"])) == len(result["path"])
                        assert 0 <= result["sensory"] <= 100


def test_adversarial_demand():
    for mode in ["disconnected", "single", "destination", "stale"]:
        g = simulate(scenario="stale" if mode == "stale" else "normal")
        for e in g["edges"]:
            if mode == "disconnected":
                e["open"] = False
            if mode == "single":
                e["open"] = e["id"] in ["gate-stage", "stage-market"]
                e["reserved"] = e["capacity"] - e["occupancy"] - 1
        if mode == "destination":
            z = g["zones"]["market"]
            z["reserved"] = z["capacity"] - z["count"] - 1
        original = deepcopy(g)
        for row in evaluate(g, 40):
            assert row["allocated"] == int(mode in ("single", "destination"))
            assert row["allocated"] + row["unallocated"] == 40
        assert g == original


def test_preset_effects_and_logout(users):
    a, b, o = users

    def change(s):
        response = o.post("/organizer/scenarios", json={"scenario": s})
        assert response.is_success
        return response.json()

    assert change("normal")["zones"]["stage"]["ratio"] == 0.45
    assert change("music")["zones"]["stage"]["noise"] == 105
    assert change("flash")["zones"]["stage"]["flash"] > 0
    assert change("food")["zones"]["food"]["risk"] == "CRITICAL"
    for k in ("a", "b"):
        change(k)
        listing = a.get("/quiet-spaces").json()
        assert listing[1]["places"] == 0 and listing[0]["route"]["available"]
    assert all(not e["open"] for e in change("closure")["edges"] if "cocoa" in e["id"])
    assert change("south")["zones"]["south"]["speed"] < 0.5
    assert sum(v["risk"] == "CRITICAL" for v in change("multi")["zones"].values()) >= 3
    assert all(v["risk"] == "UNKNOWN" for v in change("stale")["zones"].values())
    change("mass")
    assert o.get("/organizer/analytics").json()["evaluation"]["count"] == 150
    o.patch("/organizer/pathways/gate-cocoa", json={"open": False})
    assert change("restore")["closed"] == ["gate-cocoa"]
    assert change("reset")["closed"] == []
    assert (
        a.post(
            "/reservations",
            json={
                "start": "gate",
                "end": "market",
                "path": ["gate", "stage", "market"],
            },
        ).status_code
        == 201
    )
    assert a.post("/auth/logout").is_success
    assert b.get("/venue").json()["zones"]["market"]["reserved"] == 0


def test_graph_and_metrics():
    g = simulate()
    assert len({e["id"] for e in g["edges"]}) == len(g["edges"]) == 23
    assert all(k == z["id"] for k, z in g["zones"].items())
    assert all(e["distance"] > 0 and e["capacity"] > 0 for e in g["edges"])
    for shared in [True, False, None]:
        for r in evaluate(g, 300, feedback=shared):
            assert r["no_route"] + r["rejected"] + r["invalid"] == r["unallocated"]
            assert r["violations"] == 0 and r["admitted_peak"] <= 100
            if shared:
                assert not r["rejected"]
    with pytest.raises(ValueError):
        evaluate(g, 0)


def test_boundary_and_static_constraints():
    g = simulate(now=1000)
    for strategy in STRATEGIES:
        assert route(g, "gate", "market", strategy=strategy, now=1030)["available"]
        assert not route(g, "gate", "market", strategy=strategy, now=1030.001)[
            "available"
        ]
        assert not route(g, "gate", "lights", strategy=strategy, now=1000)["available"]
        assert not route(g, "north", "gate", strategy=strategy, now=1000)["available"]
        assert route(g, "gate", "gate", strategy=strategy, now=1000)["distance"] == 0
    g["zones"]["stage"]["accessible"] = False
    for method in STRATEGIES:
        assert (
            "stage"
            not in route(
                g, "gate", "market", dict(DEFAULT, wheelchair=True), method, now=1000
            )["path"]
        )
