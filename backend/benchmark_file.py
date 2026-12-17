"""Local artifact reader. Other adapters can supply a different callable."""

import json
from pathlib import Path


def read_summary():
    path = Path(__file__).parents[1] / "evaluation/results/summary.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf8"))
    # Accept exported summaries from before the policy migration.
    if "policy" not in data:
        data["legacy"] = data["rows"]
        data["rows"] = [row for row in data["controls"] if row["feedback"]]
    return data
