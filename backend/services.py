"""Transport-independent commands. Invoke within one Store.atomic() scope."""

import json
from dataclasses import dataclass
from hashlib import sha256
from time import time
from typing import Callable
from uuid import uuid4

from .application import book, itinerary, options, preview, refresh, trial
from .contracts import BenchmarkReader, Principal, Problem, Repository, Transition
from .core.routing import DEFAULT
from .core.simulation import SCENARIOS
from .explanations import ExplanationProvider, rules
from .models import (
    Booking,
    Demand,
    Journey,
    Pathway,
    Profile,
    Request,
    Scenario,
    Status,
    Trip,
)


@dataclass
class Services:
    repo: Repository
    principal: Principal
    provider: ExplanationProvider = rules
    clock: Callable[[], float] = time
    benchmark: BenchmarkReader = lambda: None

    def _require(self, role):
        if (
            self.principal.expires is not None
            and self.principal.expires <= self.clock()
        ):
            raise Problem("Session expired", 401)
        return self.principal.require(role)

    def _venue(self, **kwargs):
        return refresh(self.repo, now=self.clock(), provider=self.provider, **kwargs)

    def _staff_log(self, action, target=""):
        key = str(uuid4())
        self.repo.create(
            "audit",
            key,
            dict(
                id=key,
                actor=self._require("organizer"),
                action=action,
                target=target,
                created=self.clock(),
            ),
        )

    def profile(self):
        p = self.repo.profile(self._require("attendee"))
        return {k: p[k] for k in DEFAULT}

    def update(self, body: Profile):
        uid = self._require("attendee")
        self.repo.update_profile(uid, body.model_dump(exclude_unset=True))
        self._venue(recheck=True)
        return self.profile()

    def directions(self, trip: Trip):
        return preview(
            self.repo,
            self._require("attendee"),
            trip.start,
            trip.end,
            provider=self.provider,
            now=self.clock(),
        )

    def _once(self, kind, body, operation):
        uid = self._require("attendee")
        if not body.request_id:
            return operation()
        key = sha256(json.dumps([uid, kind, body.request_id]).encode()).hexdigest()
        fingerprint = sha256(body.model_dump_json().encode()).hexdigest()
        receipt = self.repo.get("receipt", key)
        if receipt:
            if receipt["fingerprint"] != fingerprint:
                raise Problem("Request ID already used for another command.")
            if kind == "reservation":
                self._venue()
            result = self.repo.get(kind, receipt["result"])
            if not result or result["user"] != uid:
                raise Problem("Previous result unavailable.")
            return result
        result = operation()
        self.repo.create(
            "receipt",
            key,
            dict(
                fingerprint=fingerprint,
                result=result["id"],
                expires=self.clock() + 86400,
            ),
        )
        return result

    def accept(self, body: Booking):
        uid = self._require("attendee")
        return self._once(
            "reservation",
            body,
            lambda: book(
                self.repo,
                uid,
                body.start,
                body.end,
                body.path,
                version=body.version,
                provider=self.provider,
                now=self.clock(),
            ),
        )

    def mine(self):
        uid = self._require("attendee")
        self._venue()
        return self.repo.page("reservation", owner=uid, limit=1).items

    def finish(self, key, status):
        uid = self._require("attendee")
        if status not in ("cancelled", "completed"):
            raise Problem("Invalid walk status", 422)
        r = self.repo.reservation(key)
        if not r or r["user"] != uid:
            raise Problem("Reservation not found", 404)
        if r["status"] == status:
            return r
        if r["status"] != "active" or r["expires"] <= self.clock():
            raise Problem("This walk is no longer active.")
        self._venue(finish=Transition(key, uid, status))
        return self.repo.reservation(key)

    def abandon_walks(self):
        uid = self._require("attendee")
        for r in list(self.repo.active_holds(uid)):
            self._venue(finish=Transition(r["id"], uid, "cancelled"))

    def quiet(self, start):
        p = self.profile()
        return options(
            self._venue(), start, p, provider=self.provider, now=self.clock()
        )

    def journey(self, start):
        uid = self._require("attendee")
        selected = self.repo.get("itinerary", uid, {}).get("selected", [])
        return itinerary(self._venue(), start, self.profile(), selected, self.clock())

    def adjust(self, body: Journey):
        return self.repo.set_plan(
            self._require("attendee"), list(dict.fromkeys(body.selected))
        )

    def checkin(self, body: Request):
        uid = self._require("attendee")
        if body.consent is not True:
            raise Problem("Consent required", 422)

        def submit():
            kind = {"Need quiet space": "quiet", "Help me exit": "exit"}.get(
                body.category
            )
            suggestion = None
            if kind:
                choices = options(
                    self._venue(),
                    body.zone,
                    self.profile(),
                    kind,
                    provider=self.provider,
                    now=self.clock(),
                )
                suggestion = next((x for x in choices if x["route"]["available"]), None)
            return self.repo.assistance(
                dict(
                    id=str(uuid4()),
                    user=uid,
                    created=self.clock(),
                    status="pending",
                    **body.model_dump(exclude={"request_id"}),
                    suggestion=suggestion,
                )
            )

        return self._once("checkin", body, submit)

    def requests(self, limit=50, before=None):
        return self.repo.page(
            "checkin", owner=self._require("attendee"), limit=limit, before=before
        )

    def queue(self, kind, limit=50, before=None):
        self._require("organizer")
        if kind not in ("alert", "checkin", "audit"):
            raise Problem("Unknown queue", 404)
        if kind == "alert":
            self._venue()
        return self.repo.page(kind, limit=limit, before=before)

    def respond(self, kind, key, body: Status):
        self._require("organizer")
        if kind not in ("alert", "checkin"):
            raise Problem("Unknown queue", 404)
        item = self.repo.get(kind, key)
        if not item:
            raise Problem("Record not found", 404)
        if item["status"] == body.status:
            return item
        if item["status"] == "resolved":
            raise Problem("Already resolved")
        self._staff_log(kind + "." + body.status, key)
        return self.repo.patch(
            kind,
            key,
            {"status": body.status, body.status + "_at": self.clock()},
            {"status": item["status"]},
        )

    def scenario(self, body: Scenario):
        self._staff_log("scenario", body.scenario)
        return self._venue(scenario=body.scenario)

    def tick(self):
        self._staff_log("tick")
        return self._venue(force=True)

    def pathway(self, key, body: Pathway):
        self._staff_log("reopen" if body.open else "close", key)
        return self._venue(pathway=(key, body.open))

    def compare(self, body: Demand):
        self._staff_log("evaluate", str(body.count))
        result = trial(self._venue(), body.count)
        self.repo.evaluation(result)
        return result

    def analytics(self):
        self._require("organizer")
        result = self.repo.get("state", "evaluation")
        return dict(
            history=self.repo.telemetry(24),
            scenarios=SCENARIOS,
            counts=self.repo.counts(),
            evaluation=result if result and result.get("feedback") else None,
            benchmark=self.benchmark(),
        )
