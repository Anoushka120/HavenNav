from copy import deepcopy
from random import Random
from time import perf_counter

from .routing import DEFAULT, STRATEGIES, allowed, available, graph, reserve, route


def evaluate(g, count, seed=42, start="gate", end="market", *, feedback=None):
    """feedback=None reproduces the original product comparison.
    True/False gives all methods the same policy for prior reservations.
    """
    if count < 1 or start == end:
        raise ValueError("Use positive demand and distinct endpoints")
    rng = Random(seed)
    profiles = [
        dict(
            DEFAULT,
            noise=rng.randrange(6),
            crowd=rng.randrange(6),
            light=rng.randrange(6),
            wheelchair=rng.random() < 0.3,
            strict=rng.random() < 0.7,
        )
        for _ in range(count)
    ]
    adj = graph(g)
    rows = []
    for strategy in STRATEGIES:
        actual = deepcopy(g)
        demand = deepcopy(g)
        accepted = invalid = rejected = 0
        sums = dict(distance=0, sensory=0, crowd=0)
        paths = {}
        elapsed = 0
        for p in profiles:
            informed = strategy == "dynamic" if feedback is None else feedback
            snapshot = actual if informed else g
            started = perf_counter()
            r = route(snapshot, start, end, p, strategy, now=g["updated"])
            elapsed += (perf_counter() - started) * 1000
            if not r["available"]:
                continue
            if any(
                not any(
                    e["open"] and w == v and (e["accessible"] or not p["wheelchair"])
                    for e, w in adj[u]
                )
                or not allowed(g["zones"][v], p, g["updated"])
                for u, v in zip(r["path"], r["path"][1:])
            ):
                invalid += 1
                continue
            reserve(demand, r)
            if not available(actual["zones"][end]) or any(
                e["occupancy"] + e["reserved"] >= e["capacity"]
                for e in actual["edges"]
                if e["id"] in r["edges"]
            ):
                rejected += 1
                continue
            reserve(actual, r)
            accepted += 1
            key = " → ".join(r["names"])
            paths[key] = paths.get(key, 0) + 1
            for k in sums:
                sums[k] += r[k]
        t = perf_counter()
        route(actual, start, end, profiles[0], strategy, now=g["updated"])
        reroute = (perf_counter() - t) * 1000
        peak = max(
            100 * (e["reserved"] + e["occupancy"]) / e["capacity"]
            for e in demand["edges"]
        )
        admitted_peak = max(
            100 * (e["occupancy"] + e["reserved"]) / e["capacity"]
            for e in actual["edges"]
        )
        violations = sum(
            e["occupancy"] + e["reserved"] > e["capacity"] for e in actual["edges"]
        ) + sum(
            z["count"] + z["reserved"] > z["capacity"] for z in actual["zones"].values()
        )
        rows.append(
            dict(
                strategy=strategy,
                allocated=accepted,
                unallocated=count - accepted,
                rejected=rejected,
                violations=violations,
                admitted_peak=round(admitted_peak, 2),
                no_route=count - accepted - invalid - rejected,
                invalid=invalid,
                peak=round(peak, 2),
                latency_ms=round(elapsed / count, 4),
                reroute_ms=round(reroute, 4),
                paths=paths,
                **{
                    k: round(v / accepted, 2) if accepted else None
                    for k, v in sums.items()
                },
            )
        )
    return rows
