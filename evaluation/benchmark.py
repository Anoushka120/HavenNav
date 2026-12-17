import csv
import json
from pathlib import Path

from backend.benchmark import run_benchmark


def main():
    out = Path(__file__).parent / "results"
    out.mkdir(exist_ok=True)
    summary, rows, controls = run_benchmark()
    with (out / "controls.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(controls[0]))
        writer.writeheader()
        for r in controls:
            writer.writerow(dict(r, paths=json.dumps(r["paths"])))
    (out / "trials.json").write_text(json.dumps(rows, indent=2))
    with (out / "trials.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for r in rows:
            writer.writerow(dict(r, paths=json.dumps(r["paths"])))
    result = json.dumps(summary, indent=2)
    (out / "summary.json").write_text(result)
    print(result)


if __name__ == "__main__":
    main()
