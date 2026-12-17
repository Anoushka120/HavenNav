from random import Random
from statistics import mean

from .core.capacity import evaluate
from .core.routing import STRATEGIES
from .core.simulation import simulate


def cases():
    rng = Random(2026)
    for i in range(100):
        scenario = rng.choice(
            [
                "normal",
                "surge",
                "food",
                "music",
                "flash",
                "closure",
                "south",
                "multi",
                "a",
                "b",
            ]
        )
        g = simulate(scenario=scenario, step=i + 1, seed=2026, now=10000)
        for edge in g["edges"]:
            if rng.random() < 0.055:
                edge["open"] = False
        count = rng.randint(25, 220)
        end = rng.choice(["a", "b"]) if i % 5 == 0 else "market"
        yield i, scenario, g, count, end


METRICS = (
    "allocated",
    "unallocated",
    "rejected",
    "admitted_peak",
    "no_route",
    "violations",
    "invalid",
    "peak",
    "latency_ms",
    "reroute_ms",
    "distance",
    "sensory",
    "crowd",
)


def summarize(records):
    rows = []
    for strategy in STRATEGIES:
        group = [r for r in records if r["strategy"] == strategy]
        row = {"strategy": strategy}
        for key in METRICS:
            values = [r[key] for r in group if r[key] is not None]
            row[key] = round(mean(values), 4) if values else None
        rows.append(row)
    return rows


def run_benchmark():
    rows = []
    controls = []
    for i, scenario, g, count, end in cases():
        for shared in (True, False):
            for result in evaluate(g, count, i, end=end, feedback=shared):
                controls.append(dict(trial=i, feedback=shared, **result))
        for row in evaluate(g, count, i, end=end):
            rows.append(dict(trial=i, scenario=scenario, count=count, end=end, **row))

    matched = []
    for feedback in (True, False):
        group = [r for r in controls if r["feedback"] == feedback]
        matched.extend(dict(row, feedback=feedback) for row in summarize(group))
    result = dict(
        scenarios=len(rows) // len(STRATEGIES),
        policy="equal_feedback",
        rows=matched[:3],
        legacy=summarize(rows),
        controls=matched,
    )
    return result, rows, controls
