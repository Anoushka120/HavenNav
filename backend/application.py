"""Venue commands. Each command runs inside a Store.atomic unit of work."""

from copy import deepcopy
from time import time
from uuid import uuid4

from .contracts import Conflict, Problem, Repository, Transition, VenueChange
from .core.capacity import evaluate
from .core.routing import allowed, available, graph, reserve, route
from .core.simulation import EVENTS, SCENARIOS, assess, simulate
from .explanations import Reading, explain, plan, rules


def revalidate(repo, g, now, reset=False, finish=None):
    """Rebuild the projection once, oldest first. Release invalid paths in full."""
    adj = graph(g)
    changes = []
    for hold in repo.active_holds():
        uid = hold["user"]
        status = None
        if hold["expires"] <= now:
            status = "expired"
        elif reset:
            status = "cancelled"
        elif finish and hold["id"] == finish.id:
            if uid != finish.user:
                raise Problem("Reservation not found", 404)
            status = finish.status
        else:
            p = repo.profile(uid)
            if any(
                not allowed(g["zones"][v], p, now)
                or not available(g["zones"][v])
                or not any(
                    w == v
                    and edge["id"] == key
                    and edge["open"]
                    and (edge["accessible"] or not p["wheelchair"])
                    and edge["occupancy"] + edge["reserved"] < edge["capacity"]
                    for edge, w in adj[u]
                )
                for u, v, key in zip(hold["path"], hold["path"][1:], hold["edges"])
            ):
                status = "cancelled"
        if status:
            changes.append(Transition(hold["id"], uid, status))
        else:
            reserve(g, hold)
    return tuple(changes)


def assess_alerts(repo, g, now, provider, reset):
    for z in g["zones"].values():
        z["risk"] = assess(g, z, now)
        summary = explain(provider, Reading.of(z))
        z.update(summary)
        last = repo.latest_alert(z["id"])
        live = last and last["status"] != "resolved"
        if reset or z["risk"] in ("NORMAL", "MODERATE"):
            if live:
                repo.patch(
                    "alert",
                    last["id"],
                    dict(status="resolved", resolved_at=now),
                    {"status": last["status"]},
                )
        elif live:
            repo.patch(
                "alert",
                last["id"],
                dict(severity=z["risk"], evidence=z, **summary),
                {"status": last["status"]},
            )
        elif (
            not last
            or last.get("epoch", 0) != g["epoch"]
            or now - last.get("resolved_at", last["created"]) > 30
            or last["severity"] != z["risk"]
        ):
            repo.create_alert(
                dict(
                    id=str(uuid4()),
                    zone=z["id"],
                    epoch=g["epoch"],
                    severity=z["risk"],
                    evidence=z,
                    created=now,
                    status="pending",
                    **summary,
                )
            )


def refresh(
    repo: Repository,
    scenario=None,
    force=False,
    pathway=None,
    recheck=False,
    now=None,
    *,
    provider=rules,
    booking=None,
    finish=None,
):
    now = time() if now is None else now
    old = repo.snapshot()
    if scenario is not None and scenario not in SCENARIOS:
        raise Problem("Invalid scenario", 422)
    sample = not old or scenario or force or now - old["updated"] >= 5
    if not (sample or recheck or pathway or booking or finish) and not any(
        r["expires"] <= now for r in repo.active_holds()
    ):
        return old
    reset = scenario == "reset"
    name = (
        "normal"
        if scenario in ("restore", "reset")
        else scenario or (old and old["scenario"]) or "normal"
    )
    if sample:
        g = simulate(
            None if reset else old,
            name,
            0 if scenario or not old else old["step"] + 1,
            now=now,
        )
    else:
        g = deepcopy(old)
        for z in g["zones"].values():
            z["reserved"] = 0
        for e in g["edges"]:
            e["reserved"] = 0
    g["epoch"] = (old or {}).get("epoch", 0) + int(reset)
    closed = set(old["closed"] if old and not reset else [])
    if pathway:
        key, opened = pathway
        edge = next((e for e in g["edges"] if e["id"] == key), None)
        if not edge:
            raise Problem("Pathway not found", 404)
        if opened and name == "closure" and "cocoa" in key:
            raise Problem("Return the closure scenario to normal first.")
        edge["open"] = opened
        (closed.discard if opened else closed.add)(key)
    g["closed"] = sorted(closed)
    for e in g["edges"]:
        if e["id"] in closed:
            e["open"] = False
    changes = revalidate(repo, g, now, reset, finish)
    if booking:
        reserve(g, booking)
    expected = old["version"] if old else None
    g["version"] = (expected or 0) + 1
    assess_alerts(repo, g, now, provider, reset)
    repo.apply_venue(VenueChange(expected, g, changes, booking))
    if reset:
        repo.evaluation({})
    if name == "mass" and scenario:
        repo.evaluation(trial(g, 150))
    if sample:
        repo.record_sample(now, g["zones"])
        repo.prune(now)
    return g


def trial(g, count):
    if not 1 <= count <= 1000:
        raise Problem("Invalid demand", 422)
    return dict(
        rows=evaluate(g, count, feedback=True),
        count=count,
        feedback=True,
        version=g["version"],
    )


def book(repo, uid, start, end, path, *, version=None, provider=rules, now=None):
    now = time() if now is None else now
    g = refresh(repo, now=now, provider=provider)
    if version is not None and version != g["version"]:
        raise Conflict()
    if next(repo.active_holds(uid), None):
        raise Problem("Finish or cancel your current walk first.")
    r = route(g, start, end, repo.profile(uid), now=now)
    if not r["available"] or not r["edges"] or r["path"] != path:
        raise Conflict()
    booking = dict(
        id=str(uuid4()), user=uid, status="active", created=now, expires=now + 900, **r
    )
    refresh(repo, now=now, provider=provider, booking=booking)
    return booking


def preview(repo, uid, start, end, *, provider=rules, now=None):
    g = refresh(repo, provider=provider, now=now)
    for hold in repo.active_holds(uid):
        if hold["path"][0] == start and hold["path"][-1] == end:
            g = deepcopy(g)
            for edge in g["edges"]:
                if edge["id"] in hold["edges"]:
                    edge["reserved"] -= 1
            g["zones"][end]["reserved"] -= 1
            break
    return dict(
        plan(g, start, end, repo.profile(uid), provider, now), version=g["version"]
    )


def options(g, start, p, category="quiet", *, provider=rules, now=None):
    items = []
    for z in g["zones"].values():
        if z["category"] != category:
            continue
        r = plan(g, start, z["id"], p, provider, now)
        if not available(z):
            r["available"] = False
        items.append(dict(zone=z, places=available(z), route=r))
    return sorted(
        items,
        key=lambda x: (
            not x["route"]["available"],
            x["route"].get("cost", 999) + x["zone"]["noise"] * p["noise"] / 200,
        ),
    )


def itinerary(g, start, p, selected, now=None):
    items = []
    for ev in EVENTS:
        dest = ev["zone"]
        r = route(g, start, dest, p, now=now)
        z = g["zones"][dest]
        warning = (
            "No suitable walk. Consider a quiet break."
            if not r["available"]
            else z["explanation"]
            if z["risk"] not in ("NORMAL", "MODERATE")
            else ""
        )
        items.append(
            dict(
                ev,
                selected=dest in selected,
                minutes=r.get("minutes"),
                warning=warning,
                source=z["source"] if warning and r["available"] else "rule_based",
            )
        )
        if dest in selected and r["available"]:
            start = dest
    return items
