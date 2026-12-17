from time import time
from uuid import uuid4

from .core.capacity import evaluate
from .core.routing import allowed, available, graph, reserve, route
from .core.simulation import EVENTS, assess, simulate
from .explanations import plan, rules
from .repository import Repository


class Problem(Exception):
    def __init__(self, message, status=409):
        self.message = message
        self.status = status


def active(repo):
    return [r for r in repo.records("reservation", limit=-1) if r["status"] == "active"]


def release(repo, r, status):
    r["status"] = status
    return repo.save("reservation", r["id"], r)


def refresh(repo: Repository, scenario=None, force=False, pathway=None):
    now = time()
    old = repo.get("state", "venue")
    if (
        old
        and not force
        and not scenario
        and not pathway
        and now - old["updated"] < 5
        and not any(r["expires"] <= now for r in active(repo))
    ):
        return old
    reset = scenario == "reset"
    if scenario in ("restore", "reset"):
        scenario = "normal"
    name = scenario or (old and old["scenario"]) or "normal"
    step = 0 if scenario or not old else old["step"] + 1
    g = simulate(None if reset else old, name, step, now=now)
    closed = set(old["closed"] if old and not reset else [])
    if pathway:
        key, opened = pathway
        edge = next((e for e in g["edges"] if e["id"] == key), None)
        if not edge:
            raise Problem("Pathway not found", 404)
        if opened and not edge["open"]:
            raise Problem("Return the closure scenario to normal first.")
        (closed.discard if opened else closed.add)(key)
    g["closed"] = sorted(closed)
    adj = graph(g)
    for e in g["edges"]:
        if e["id"] in closed:
            e["open"] = False
    for r in reversed(active(repo)):
        p = repo.get("profile", r["user"])
        if now >= r["expires"]:
            release(repo, r, "expired")
        elif (
            reset
            or not available(g["zones"][r["path"][-1]])
            or any(
                not allowed(g["zones"][v], p, now)
                or not any(
                    w == v
                    and e["open"]
                    and (e["accessible"] or not p["wheelchair"])
                    and e["occupancy"] + e["reserved"] < e["capacity"]
                    for e, w in adj[u]
                )
                for u, v in zip(r["path"], r["path"][1:])
            )
        ):
            release(repo, r, "cancelled")
        else:
            reserve(g, r)
    alerts = repo.records("alert", limit=-1)
    for z in g["zones"].values():
        z["risk"] = assess(g, z, now)
        z.update(rules.summarize(z))
        last = next((a for a in alerts if a["zone"] == z["id"]), None)
        live = last and last["status"] != "resolved"
        if reset or z["risk"] in ("NORMAL", "MODERATE"):
            if live:
                repo.save("alert", last["id"], dict(last, status="resolved"))
        elif live:
            last.update(severity=z["risk"], evidence=z, **rules.summarize(z))
            repo.save("alert", last["id"], last)
        elif not last or now - last["created"] > 30 or last["severity"] != z["risk"]:
            key = str(uuid4())
            repo.save(
                "alert",
                key,
                dict(
                    id=key,
                    zone=z["id"],
                    severity=z["risk"],
                    evidence=z,
                    created=now,
                    status="pending",
                    **rules.summarize(z),
                ),
            )
    if reset:
        repo.save("state", "evaluation", {})
    if name == "mass" and scenario:
        repo.save("state", "evaluation", dict(rows=evaluate(g, 150), count=150))
    repo.save("history", str(now), dict(time=now, zones=g["zones"]))
    repo.prune()
    return save_state(repo, g)


def save_state(repo, g):
    g["version"] = time_ns_ms()
    return repo.save("state", "venue", g)


def time_ns_ms():
    return int(time() * 1000000)


def book(repo, uid, start, end, path):
    g = refresh(repo)
    if any(r["user"] == uid for r in active(repo)):
        raise Problem("Finish or cancel your current walk first.")
    r = route(g, start, end, repo.get("profile", uid))
    if not r["available"] or not r["edges"] or r["path"] != path:
        raise Problem("Conditions changed. Review the updated route.")
    reserve(g, r)
    save_state(repo, g)
    key = str(uuid4())
    return repo.save(
        "reservation",
        key,
        dict(
            id=key, user=uid, status="active", created=time(), expires=time() + 900, **r
        ),
    )


def options(g, start, p, category="quiet"):
    items = []
    for z in g["zones"].values():
        if z["category"] != category:
            continue
        r = plan(g, start, z["id"], p)
        if not available(z) or (p["wheelchair"] and not z["accessible"]):
            r["available"] = False
        items.append(dict(zone=z, places=available(z), route=r))
    return sorted(
        items,
        key=lambda x: (
            not x["route"]["available"],
            x["route"].get("cost", 999) + x["zone"]["noise"] * p["noise"] / 200,
        ),
    )


def itinerary(g, start, p, selected):
    items = []
    for ev in EVENTS:
        dest = ev["zone"]
        r = route(g, start, dest, p)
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
                source="rule_based",
            )
        )
        if dest in selected and r["available"]:
            start = dest
    return items
