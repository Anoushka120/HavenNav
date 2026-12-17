import json
import os
from pathlib import Path
from time import time
from typing import Annotated, Literal
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from .application import Problem, book, itinerary, options, refresh, release
from .core.capacity import evaluate
from .core.routing import DEFAULT
from .core.simulation import BASE, EVENTS, SCENARIOS
from .explanations import plan
from .repository import transaction
from .security import digest, login

load_dotenv()
for k, v in dict(
    APP_ENV="local", STORAGE_PROVIDER="sqlite", EXPLANATION_PROVIDER="rule_based"
).items():
    if os.getenv(k, v) != v:
        raise RuntimeError(f"Unsupported {k}")
DB = os.getenv("DATABASE_URL", "sqlite:///./haven_nav.db").removeprefix("sqlite:///")
app = FastAPI(title="HavenNav • simulated carnival")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173"
    ).split(","),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
Zone = Literal[tuple(BASE["zones"])]
Level = Annotated[int, Field(ge=0, le=5)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Login(Input):
    role: Literal["attendee", "organizer"] = "attendee"
    password: str = Field("", max_length=200)


class Profile(Input):
    noise: Level = 3
    light: Level = 2
    crowd: Level = 3
    pace: float = Field(1.2, ge=0.4, le=2)
    strict: bool = True
    wheelchair: bool = False
    quiet: bool = True
    predictable: bool = False
    communication: Literal["Speech", "Text", "Visual cards"] = "Speech"
    recovery: str = Field("", max_length=150)
    motion: bool = False
    contrast: bool = False


class Trip(Input):
    start: Zone
    end: Zone


class Booking(Trip):
    path: list[Zone] = Field(min_length=2, max_length=12)


class Request(Input):
    zone: Zone
    category: Literal[
        "Too loud",
        "Too crowded",
        "Too bright",
        "Need quiet space",
        "Need staff assistance",
        "Help me exit",
        "I need time to recover",
        "I prefer non-verbal communication",
    ]
    message: str = Field("", max_length=240)
    consent: bool


class Status(Input):
    status: Literal["acknowledged", "resolved"]


class Scenario(Input):
    scenario: Literal[tuple(SCENARIOS)]


class Pathway(Input):
    open: bool


class Demand(Input):
    count: int = Field(ge=1, le=1000)


class Journey(Input):
    selected: list[Literal[tuple(e["zone"] for e in EVENTS)]] = Field(
        max_length=len(EVENTS)
    )


class Output(BaseModel):
    model_config = ConfigDict(extra="allow")


class Venue(Output):
    zones: dict
    edges: list
    version: int


class Route(Output):
    available: bool
    path: list[str]
    explanation: str
    source: str


class Ticket(Output):
    id: str
    status: str


class Identity(Output):
    role: str
    user: str


@app.exception_handler(Problem)
async def problem(req, exc):
    return JSONResponse({"detail": exc.message}, status_code=exc.status)


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return JSONResponse(
        {"detail": "Invalid " + str(exc.errors()[0]["loc"][-1])}, status_code=422
    )


def storage():
    with transaction(DB) as repo:
        yield repo


Repo = Annotated[object, Depends(storage)]


def identity(
    repo: Repo,
    credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False)),
):
    key = digest(credentials.credentials) if credentials else ""
    session = repo.get("session", key)
    if not session or session["expires"] <= time():
        raise HTTPException(401, "Sign in again to continue.")
    return dict(session, key=key)


Auth = Annotated[dict, Depends(identity)]


def attendee(auth: Auth):
    if auth["role"] != "attendee":
        raise HTTPException(403, "Attendee access required.")
    return auth["user"]


User = Annotated[str, Depends(attendee)]


def organizer(auth: Auth):
    if auth["role"] != "organizer":
        raise HTTPException(403, "Organizer access required.")


from fastapi import APIRouter

org = APIRouter(prefix="/organizer", dependencies=[Depends(organizer)])


@app.get("/health")
def health():
    return {"status": "ok", "simulated": True}


@app.get("/venue")
def venue(repo: Repo) -> Venue:
    return refresh(repo)


@app.get("/zones")
def zones(repo: Repo):
    return list(refresh(repo)["zones"].values())


@app.get("/schedule")
def schedule():
    return EVENTS


@app.post("/auth/login")
def signin(body: Login, repo: Repo) -> Identity:
    result = login(repo, body.role, body.password)
    if not result:
        raise HTTPException(401, "Check your organizer password.")
    return result


@app.get("/auth/me")
def me(auth: Auth) -> Identity:
    return {k: v for k, v in auth.items() if k != "key"}


@app.post("/auth/logout")
def logout(auth: Auth, repo: Repo):
    repo.save("session", auth["key"], {"expires": 0})
    return {"signed_out": True}


@app.get("/profiles/me")
def profile(uid: User, repo: Repo) -> Profile:
    return {k: v for k, v in repo.get("profile", uid).items() if k in DEFAULT}


@app.post("/profiles")
@app.patch("/profiles/me")
def update(body: Profile, uid: User, repo: Repo) -> Profile:
    saved = profile(uid, repo) | body.model_dump(exclude_unset=True)
    repo.save("profile", uid, dict(saved, user=uid))
    refresh(repo, force=True)
    return saved


@app.post("/route")
def directions(body: Trip, uid: User, repo: Repo) -> Route:
    return plan(refresh(repo), body.start, body.end, profile(uid, repo))


@app.post("/reservations", status_code=201)
def accept(body: Booking, uid: User, repo: Repo) -> Ticket:
    return book(repo, uid, body.start, body.end, body.path)


@app.get("/reservations/me")
def mine(uid: User, repo: Repo):
    refresh(repo)
    return repo.records("reservation", uid, 1)


def finish(key, uid, repo, status):
    refresh(repo)
    r = repo.get("reservation", key)
    if not r or r["user"] != uid:
        raise Problem("Reservation not found", 404)
    if r["status"] != "active":
        raise Problem("This walk is no longer active.")
    release(repo, r, status)
    refresh(repo, force=True)
    return r


@app.delete("/reservations/{id}")
def cancel(id: str, uid: User, repo: Repo) -> Ticket:
    return finish(id, uid, repo, "cancelled")


@app.post("/reservations/{id}/complete")
def complete(id: str, uid: User, repo: Repo) -> Ticket:
    return finish(id, uid, repo, "completed")


@app.get("/quiet-spaces")
def quiet(uid: User, repo: Repo, start: Zone = "gate"):
    return options(refresh(repo), start, profile(uid, repo))


@app.get("/journey")
def journey(uid: User, repo: Repo, start: Zone = "gate"):
    return itinerary(
        refresh(repo),
        start,
        profile(uid, repo),
        repo.get("itinerary", uid, {}).get("selected", []),
    )


@app.patch("/journey")
def adjust(body: Journey, uid: User, repo: Repo):
    return repo.save(
        "itinerary", uid, dict(user=uid, selected=list(dict.fromkeys(body.selected)))
    )


@app.post("/checkin", status_code=201)
def checkin(body: Request, uid: User, repo: Repo) -> Ticket:
    if not body.consent:
        raise Problem("Consent required", 422)
    key = str(uuid4())
    suggestions = []
    if body.category in ("Need quiet space", "Help me exit"):
        suggestions = [
            o
            for o in options(
                refresh(repo),
                body.zone,
                profile(uid, repo),
                "quiet" if body.category == "Need quiet space" else "exit",
            )
            if o["route"]["available"]
        ]
    return repo.save(
        "checkin",
        key,
        dict(
            id=key,
            user=uid,
            created=time(),
            status="pending",
            **body.model_dump(),
            suggestion=suggestions[0] if suggestions else None,
        ),
    )


@app.get("/checkins/me")
def requests(uid: User, repo: Repo) -> list[Ticket]:
    return repo.records("checkin", uid)


@org.get("/alerts")
def alerts(repo: Repo) -> list[Ticket]:
    refresh(repo)
    return repo.records("alert", limit=-1)


@org.get("/checkins")
def pending(repo: Repo) -> list[Ticket]:
    return repo.records("checkin", limit=-1)


def handle(repo, kind, key, body):
    item = repo.get(kind, key)
    if not item:
        raise Problem("Record not found", 404)
    if item["status"] == "resolved":
        raise Problem("Already resolved")
    item[body.status + "_at"] = time()
    return repo.save(kind, key, dict(item, status=body.status))


@org.patch("/alerts/{id}")
def alert(id: str, body: Status, repo: Repo) -> Ticket:
    return handle(repo, "alert", id, body)


@org.patch("/checkins/{id}")
def respond(id: str, body: Status, repo: Repo) -> Ticket:
    return handle(repo, "checkin", id, body)


@org.post("/scenarios")
def scenario(body: Scenario, repo: Repo) -> Venue:
    return refresh(repo, body.scenario)


@org.post("/simulation/tick")
def tick(repo: Repo) -> Venue:
    return refresh(repo, force=True)


@org.post("/simulation/reset")
def reset(repo: Repo) -> Venue:
    return refresh(repo, "reset")


@org.patch("/pathways/{id}")
def restriction(id: str, body: Pathway, repo: Repo) -> Venue:
    return refresh(repo, pathway=(id, body.open))


@org.post("/evaluate")
def compare(body: Demand, repo: Repo):
    return repo.save(
        "state",
        "evaluation",
        dict(rows=evaluate(refresh(repo), body.count), count=body.count),
    )


@org.get("/analytics")
def analytics(repo: Repo):
    path = Path(__file__).parents[1] / "evaluation/results/summary.json"
    return dict(
        history=repo.records("history", limit=24)[::-1],
        scenarios=SCENARIOS,
        evaluation=repo.get("state", "evaluation") or None,
        benchmark=json.loads(path.read_text()) if path.exists() else None,
    )


app.include_router(org)
