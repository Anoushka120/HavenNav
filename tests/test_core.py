import pytest

from backend.core.capacity import evaluate
from backend.core.routing import DEFAULT, route
from backend.core.simulation import SCENARIOS, assess, simulate
from backend.explanations import plan


@pytest.mark.parametrize("name", SCENARIOS)
def test_bounds(name):
    g = simulate(scenario=name, step=2, now=1000)
    assert g == simulate(scenario=name, step=2, now=1000)
    assert len(g["zones"]) == 12
    for e in g["edges"]:
        assert (
            e["from"] in g["zones"]
            and e["to"] in g["zones"]
            and 0 <= e["occupancy"] <= e["capacity"]
        )
    for z in g["zones"].values():
        assert 0 <= z["ratio"] <= 1 and z["speed"] > 0


def test_demo():
    g = simulate()
    p = dict(DEFAULT, noise=5, crowd=5)
    assert plan(g, "gate", "market", p)["path"] == ["gate", "stage", "market"]
    r = plan(simulate(g, "surge"), "gate", "market", p)
    assert (
        r["path"] == ["gate", "cocoa", "market"]
        and r["baseline"]["distance"] == 165
        and "94 dB" in r["explanation"]
    )
    assert plan(simulate(scenario="closure"), "gate", "market", p)["path"][1] == "stage"


def test_preferences():
    g = simulate(scenario="music")
    assert (
        route(g, "gate", "market", dict(DEFAULT, noise=0))["path"]
        != route(g, "gate", "market", dict(DEFAULT, noise=5, crowd=5))["path"]
    )


def test_access():
    g = simulate()
    assert not route(g, "gate", "lights")["available"]
    assert route(g, "gate", "lights", dict(DEFAULT, strict=False))["available"]
    assert route(g, "stage", "ice", dict(DEFAULT, wheelchair=True))["distance"] > 92
    assert not route(g, "north", "market")["available"]
    for e in g["edges"]:
        e["occupancy"] = e["capacity"]
    assert not route(g, "gate", "market")["available"]


def test_risk():
    g = simulate()
    z = g["zones"]["stage"]
    assert z["risk"] == "NORMAL"
    z["speed"] = 0.2
    assert assess(g, z, g["updated"]) == "MODERATE"
    z["growth"] = 0.3
    assert assess(g, z, g["updated"]) == "CONGESTED"
    for e in g["edges"]:
        e["open"] = False
    assert assess(g, z, g["updated"]) == "CRITICAL"
    z["updated"] = None
    assert assess(g, z, g["updated"]) == "UNKNOWN"
    assert simulate(scenario="surge")["zones"]["stage"]["risk"] == "CRITICAL"


@pytest.mark.parametrize("s,d", [("a", "a"), ("b", "b"), ("stale", "market")])
def test_unavailable(s, d):
    assert not route(simulate(scenario=s), "gate", d)["available"]


def test_mass():
    r = evaluate(simulate(scenario="mass"), 300)[-1]
    assert (
        r["violations"] == 0
        and r["peak"] <= 100
        and 0 < r["allocated"] < 300
        and len(r["paths"]) > 1
    )
