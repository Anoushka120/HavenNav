from collections import defaultdict
from heapq import heappop, heappush
from time import time

from .simulation import BASE, MAX_AGE

DEFAULT = dict(
    noise=3,
    crowd=3,
    light=2,
    strict=True,
    wheelchair=False,
    pace=1.2,
    quiet=True,
    predictable=False,
    communication="Speech",
    recovery="",
    motion=False,
    contrast=False,
)
STRATEGIES = ("shortest", "static", "dynamic")


def available(z):
    return max(0, z["capacity"] - z["count"] - z["reserved"])


def allowed(z, p, now):
    return (
        z["open"]
        and (z["accessible"] or not p["wheelchair"])
        and (not z["flash"] or not p["strict"])
        and bool(z.get("updated"))
        and now - z["updated"] <= MAX_AGE
    )


def exposure(z, p, projected=True):
    crowd = (z["count"] + (z.get("reserved", 0) if projected else 0)) / z["capacity"]
    noise = max(0, (z["noise"] - 35) / 70)
    sensory = (
        p["noise"] * noise
        + p["light"] * z["light"] / 100
        + p["crowd"] * crowd
        + 2 * z["flash"] / 100
    ) / 17
    return sensory, crowd


def graph(g):
    adj = defaultdict(list)
    for e in g["edges"]:
        adj[e["from"]].append((e, e["to"]))
        if not e["oneway"]:
            adj[e["to"]].append((e, e["from"]))
    return adj


def route(g, start, end, p=DEFAULT, strategy="dynamic", ban=None, now=None):
    now = time() if now is None else now
    zones = g["zones"]
    dynamic = strategy == "dynamic"
    fresh = all(
        z.get("updated") and now - z["updated"] <= MAX_AGE for z in zones.values()
    )
    fail = dict(available=False, path=[], fresh=bool(fresh), strategy=strategy)
    if (
        not fresh
        or not zones[start]["open"]
        or not allowed(zones[end], p, now)
        or (start != end and not available(zones[end]))
    ):
        return fail
    adj = graph(g)
    queue = [(0, start)]
    costs = {start: 0}
    parent = {}
    while queue:
        cost, u = heappop(queue)
        if cost > costs[u]:
            continue
        if u == end:
            break
        for edge, v in adj[u]:
            if (
                not edge["open"]
                or edge["id"] == ban
                or (p["wheelchair"] and not edge["accessible"])
            ):
                continue
            load = (edge["occupancy"] + edge["reserved"]) / edge["capacity"]
            if load >= 1 or not allowed(zones[v], p, now) or not available(zones[v]):
                continue
            z = zones[v] if dynamic else BASE["zones"][v]
            s, c = exposure(z, p)
            weight = edge["distance"] / 100
            if strategy != "shortest":
                weight += (
                    (0.45 + edge["distance"] / 200)
                    * 1.2
                    / p["pace"]
                    * (2.1 * s + 0.12 * p["quiet"] * z["noise"] / 100)
                )
                if dynamic:
                    weight += (
                        2 * load**4
                        + 4 * max(0, c - 0.6)
                        + p["predictable"] * max(0, z["growth"])
                    )
            if cost + weight < costs.get(v, float("inf")):
                costs[v] = cost + weight
                parent[v] = (u, edge)
                heappush(queue, (cost + weight, v))
    else:
        return fail
    path = [end]
    edges = []
    distance = sensory = crowd = 0
    while path[-1] != start:
        u, e = parent[path[-1]]
        s, c = exposure(zones[path[-1]], p, projected=False)
        distance += e["distance"]
        sensory += s * e["distance"]
        crowd += c * e["distance"]
        edges.append(e["id"])
        path.append(u)
    path.reverse()
    return dict(
        available=True,
        path=path,
        names=[zones[v]["name"] for v in path],
        edges=edges[::-1],
        distance=distance,
        minutes=round(distance / p["pace"] / 60, 1),
        sensory=round(sensory * 100 / max(1, distance), 2),
        crowd=round(crowd * 100 / max(1, distance), 2),
        fresh=bool(fresh),
        strategy=strategy,
        cost=round(costs[end], 4),
    )


def reserve(g, r):
    for e in g["edges"]:
        if e["id"] in r["edges"]:
            e["reserved"] += 1
    if r["edges"]:
        g["zones"][r["path"][-1]]["reserved"] += 1
