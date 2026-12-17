import csv
import json
from pathlib import Path
from random import Random
from statistics import mean

from backend.core.capacity import evaluate
from backend.core.routing import STRATEGIES
from backend.core.simulation import simulate


def main():
    rng = Random(2026)
    rows = []
    out = Path(__file__).parent / "results"
    out.mkdir(exist_ok=True)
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
        for row in evaluate(g, count, i, end=end):
            rows.append(dict(trial=i, scenario=scenario, count=count, end=end, **row))
    (out / "trials.json").write_text(json.dumps(rows, indent=2))
    with (out / "trials.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for r in rows:
            writer.writerow(dict(r, paths=json.dumps(r["paths"])))
    summary = []
    for strategy in STRATEGIES:
        group = [r for r in rows if r["strategy"] == strategy]
        summary.append(
            dict(
                strategy=strategy,
                **{
                    key: round(mean(r[key] for r in group if r[key] is not None), 4)
                    for key in (
                        "allocated",
                        "unallocated",
                        "violations",
                        "invalid",
                        "peak",
                        "latency_ms",
                        "reroute_ms",
                        "distance",
                        "sensory",
                        "crowd",
                    )
                },
            )
        )
    result = json.dumps(dict(scenarios=100, rows=summary), indent=2)
    (out / "summary.json").write_text(result)
    print(result)


if __name__ == "__main__":
    main()
