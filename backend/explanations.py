from typing import Protocol

from .core.routing import available, route


class ExplanationProvider(Protocol):
    def explain_route(self, g, r, baseline) -> dict: ...


class Rules:
    def explain_route(self, g, r, baseline):
        avoided = []
        for k in baseline["path"]:
            if k not in r["path"]:
                z = g["zones"][k]
                avoided.append(
                    f"{z['name']} ({z['ratio']:.0%} occupied, {z['noise']} dB, {z['risk'].lower()})"
                )
        if not r["available"]:
            msg = "No suitable route under current restrictions. Please check with event staff."
        elif not r["edges"]:
            msg = "You are already here."
        else:
            via = " → ".join(r["names"][1:-1])
            msg = (
                "Go via " + via if via else "Walk directly to " + r["names"][-1]
            ) + ". "
            if avoided:
                msg += "This avoids " + ", ".join(avoided) + ". "
            msg += f"The route balances your preferences and current path capacity. {available(g['zones'][r['path'][-1]])} destination places remain."
        return dict(explanation=msg, source="rule_based", avoided=avoided)

    def summarize(self, z):
        return dict(
            source="rule_based",
            explanation=f"{z['name']} · {z['risk'].lower()} · {z['ratio']:.0%} occupancy, {z['speed']} m/s. Staff should review local conditions and access.",
        )


rules = Rules()


def plan(g, start, end, p, provider: ExplanationProvider = rules):
    r = route(g, start, end, p)
    baseline = route(g, start, end, p, "shortest")
    alternatives = {}
    for edge in r.get("edges", []):
        alt = route(g, start, end, p, ban=edge)
        if alt["available"]:
            alternatives[tuple(alt["path"])] = alt
    return dict(
        **r,
        baseline=baseline,
        alternatives=list(alternatives.values()),
        **provider.explain_route(g, r, baseline),
    )
