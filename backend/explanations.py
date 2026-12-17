"""Only immutable, verified decision facts cross the explanation boundary."""

from dataclasses import dataclass
from typing import Protocol

from .core.routing import available, route


@dataclass(frozen=True)
class Reading:
    name: str
    risk: str
    ratio: float
    noise: int
    speed: float

    @classmethod
    def of(cls, z):
        return cls(*(z[k] for k in ("name", "risk", "ratio", "noise", "speed")))


@dataclass(frozen=True)
class WalkFacts:
    available: bool
    names: tuple[str, ...]
    avoided: tuple[Reading, ...]
    places: int


class ExplanationProvider(Protocol):
    source: str

    def explain_route(self, facts: WalkFacts) -> str: ...
    def summarize(self, facts: Reading) -> str: ...


def describe(z):
    return f"{z.name} ({z.ratio:.0%} occupied, {z.noise} dB, {z.risk.lower()})"


class Rules:
    source = "rule_based"

    def explain_route(self, facts):
        if not facts.available:
            return "No suitable route under current restrictions. Please check with event staff."
        if len(facts.names) == 1:
            return "You are already here."
        via = " → ".join(facts.names[1:-1])
        msg = ("Go via " + via if via else "Walk directly to " + facts.names[-1]) + ". "
        if facts.avoided:
            msg += "This avoids " + ", ".join(map(describe, facts.avoided)) + ". "
        return (
            msg
            + f"The route balances your preferences and current path capacity. {facts.places} destination places remain."
        )

    def summarize(self, z):
        return f"{z.name} · {z.risk.lower()} · {z.ratio:.0%} occupancy, {z.speed} m/s. Staff should review local conditions and access."


rules = Rules()


def explain(provider: ExplanationProvider, facts: WalkFacts | Reading):
    def render(p):
        message = (
            p.explain_route(facts)
            if isinstance(facts, WalkFacts)
            else p.summarize(facts)
        )
        if not isinstance(message, str) or not message.strip() or len(message) > 2000:
            raise ValueError("Invalid explanation")
        return dict(explanation=message, source=p.source)

    try:
        return render(provider)
    except (TimeoutError, ConnectionError, ValueError):
        return render(rules)


def plan(g, start, end, p, provider: ExplanationProvider = rules, now=None):
    r = route(g, start, end, p, now=now)
    baseline = route(g, start, end, p, "shortest", now=now)
    alternatives = {}
    for edge in r.get("edges", []):
        alt = route(g, start, end, p, ban=edge, now=now)
        if alt["available"]:
            alternatives[tuple(alt["path"])] = alt
    avoided = tuple(
        Reading.of(g["zones"][k]) for k in baseline["path"] if k not in r["path"]
    )
    facts = WalkFacts(
        r["available"], tuple(r.get("names", ())), avoided, available(g["zones"][end])
    )
    return dict(
        **r,
        baseline=baseline,
        alternatives=list(alternatives.values()),
        avoided=list(map(describe, avoided)),
        **explain(provider, facts),
    )
