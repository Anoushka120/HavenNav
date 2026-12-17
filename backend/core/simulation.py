import json
from copy import deepcopy
from pathlib import Path
from random import Random
from time import time


def data(name):
    return json.loads(
        (Path(__file__).parents[1] / "data" / f"{name}.json").read_text(encoding="utf8")
    )


BASE = data("venue_graph")
SCENARIOS = data("scenarios")
EVENTS = data("event_schedule")
LIMITS = (0.60, 0.80, 0.90)
MAX_AGE = 30


def connections(g, node):
    for e in g["edges"]:
        if e["from"] == node:
            yield e, e["to"]
        elif e["to"] == node and not e["oneway"]:
            yield e, e["from"]


def assess(g, z, now, limits=LIMITS):
    if not z["open"]:
        return "CLOSED"
    if not z.get("updated") or now - z["updated"] > MAX_AGE:
        return "UNKNOWN"
    links = [
        (e["occupancy"] + e["reserved"]) / e["capacity"]
        for e, d in connections(g, z["id"])
        if e["open"]
        and g["zones"][d]["open"]
        and e["occupancy"] + e["reserved"] < e["capacity"]
        and g["zones"][d]["count"] + g["zones"][d]["reserved"]
        < g["zones"][d]["capacity"]
    ]
    blocked = not links and z["category"] != "exit"
    exits = any(
        t["open"]
        and t["category"] == "exit"
        and t["count"] + t["reserved"] < t["capacity"]
        and any(
            e["open"]
            and (t["id"] == e["to"] or (not e["oneway"] and t["id"] == e["from"]))
            and e["occupancy"] + e["reserved"] < e["capacity"]
            for e in g["edges"]
        )
        for t in g["zones"].values()
    )
    pressure = sum(
        [
            z["density"] >= 1.25,
            z["growth"] > 0.12,
            z["speed"] < 0.65,
            z["persistent"] >= 3,
            bool(links and min(links) >= 0.85),
            not exits,
        ]
    )
    level = sum(z["ratio"] >= v for v in limits)
    if pressure:
        level = max(level, 1)
    if pressure >= 2 or z["growth"] > 0.25:
        level = max(level, 2)
    if blocked or (level >= 2 and pressure >= 3):
        level = 3
    if z.get("risk") == "CONGESTED" and z["ratio"] >= 0.77:
        level = max(level, 2)
    return ["NORMAL", "MODERATE", "CONGESTED", "CRITICAL"][level]


def simulate(previous=None, scenario="normal", step=0, seed=42, now=None):
    now = time() if now is None else now
    g = deepcopy(BASE)
    rng = Random(seed + step)
    g.update(scenario=scenario, step=step, updated=now)
    for e in g["edges"]:
        e["occupancy"] = int(e["capacity"] * (rng.uniform(0.12, 0.32) if step else 0.2))
        if scenario == "closure" and "cocoa" in e["id"]:
            e["open"] = False
        if scenario in ("south", "multi") and e["to"] == "south":
            e["occupancy"] = e["capacity"] - 1
    for k, z in g["zones"].items():
        old = previous["zones"][k] if previous else {}
        cap = z["capacity"]
        if step:
            z["count"] += round(cap * rng.uniform(-0.035, 0.035))
            z["noise"] += rng.randint(-2, 2)
            z["light"] += rng.randint(-4, 4)
            z["speed"] = round(rng.uniform(1, 1.4), 2)
        if k == "stage" and scenario in ("surge", "mass", "multi"):
            z.update(count=round(0.92 * cap), noise=94, speed=0.35)
        if k in ("food", "south") and scenario in (k, "multi"):
            z.update(count=round(0.96 * cap), noise=80, speed=0.28)
        if k == scenario and k in ("a", "b"):
            z["count"] = cap
        if k == "stage" and scenario == "music":
            z["noise"] = 105
        if k == "stage" and scenario == "flash":
            z.update(flash=95, light=100)
        ratio = z["count"] / cap
        z.update(
            ratio=ratio,
            density=round(z["count"] / z["area"], 2),
            growth=round(ratio - old.get("ratio", ratio), 3),
            persistent=old.get("persistent", 0) + 1 if ratio >= 0.8 else 0,
            updated=now - (120 if scenario == "stale" else 0),
            reserved=0,
            risk=old.get("risk"),
        )
    for z in g["zones"].values():
        z["risk"] = assess(g, z, now)
    return g
