import os
from typing import Annotated

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, Query, Response
from fastapi import Request as HTTPRequest
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict

from .application import refresh
from .benchmark_file import read_summary
from .contracts import Principal, Problem, Repository, Verifier
from .core.simulation import EVENTS
from .identity import LocalVerifier, authenticate
from .models import (
    Booking,
    Demand,
    Journey,
    Login,
    Pathway,
    Profile,
    Request,
    Scenario,
    Status,
    Trip,
    Zone,
)
from .repository import SQLiteStore
from .services import Services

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
    expose_headers=["X-Next-Cursor"],
    allow_headers=["Authorization", "Content-Type"],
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


@app.middleware("http")
async def privacy(request: HTTPRequest, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def storage():
    with SQLiteStore(DB).atomic() as repo:
        yield repo


Repo = Annotated[Repository, Depends(storage, scope="function")]


def identity(
    repo: Repo,
    credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False)),
):
    verifier: Verifier = LocalVerifier(repo)
    return verifier.verify(credentials.credentials if credentials else "")


Auth = Annotated[Principal, Depends(identity)]


def services(repo: Repo, auth: Auth):
    return Services(repo, auth, benchmark=read_summary)


Svc = Annotated[Services, Depends(services)]


def organizer(auth: Auth):
    auth.require("organizer")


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
def signin(body: Login, request: HTTPRequest) -> Identity:
    return authenticate(
        SQLiteStore(DB), body, request.client.host if request.client else "local"
    )


@app.get("/auth/me")
def me(auth: Auth) -> Identity:
    return dict(user=auth.user, role=auth.role, expires=auth.expires)


@app.post("/auth/logout")
def logout(auth: Auth, svc: Svc, repo: Repo):
    if auth.role == "attendee":
        svc.abandon_walks()
    LocalVerifier(repo).revoke(auth)
    return {"signed_out": True}


@app.get("/profiles/me")
def profile(svc: Svc) -> Profile:
    return svc.profile()


@app.post("/profiles")
@app.patch("/profiles/me")
def update(body: Profile, svc: Svc) -> Profile:
    return svc.update(body)


@app.post("/route")
def directions(body: Trip, svc: Svc) -> Route:
    return svc.directions(body)


@app.post("/reservations", status_code=201)
def accept(body: Booking, svc: Svc) -> Ticket:
    return svc.accept(body)


@app.get("/reservations/me")
def mine(svc: Svc):
    return svc.mine()


@app.delete("/reservations/{id}")
def cancel(id: str, svc: Svc) -> Ticket:
    return svc.finish(id, "cancelled")


@app.post("/reservations/{id}/complete")
def complete(id: str, svc: Svc) -> Ticket:
    return svc.finish(id, "completed")


@app.get("/quiet-spaces")
def quiet(svc: Svc, start: Zone = "gate"):
    return svc.quiet(start)


@app.get("/journey")
def journey(svc: Svc, start: Zone = "gate"):
    return svc.journey(start)


@app.patch("/journey")
def adjust(body: Journey, svc: Svc):
    return svc.adjust(body)


@app.post("/checkin", status_code=201)
def checkin(body: Request, svc: Svc) -> Ticket:
    return svc.checkin(body)


Limit = Annotated[int, Query(ge=1, le=100)]


def page(response, result):
    if result.next_cursor:
        response.headers["X-Next-Cursor"] = str(result.next_cursor)
    return result.items


@app.get("/checkins/me")
def requests(
    svc: Svc, response: Response, limit: Limit = 50, before: int | None = None
) -> list[Ticket]:
    return page(response, svc.requests(limit, before))


@org.get("/alerts")
def alerts(
    svc: Svc, response: Response, limit: Limit = 50, before: int | None = None
) -> list[Ticket]:
    return page(response, svc.queue("alert", limit, before))


@org.get("/checkins")
def pending(
    svc: Svc, response: Response, limit: Limit = 50, before: int | None = None
) -> list[Ticket]:
    return page(response, svc.queue("checkin", limit, before))


@org.get("/audit")
def audit(svc: Svc, response: Response, limit: Limit = 50, before: int | None = None):
    return page(response, svc.queue("audit", limit, before))


@org.patch("/alerts/{id}")
def alert(id: str, body: Status, svc: Svc) -> Ticket:
    return svc.respond("alert", id, body)


@org.patch("/checkins/{id}")
def respond(id: str, body: Status, svc: Svc) -> Ticket:
    return svc.respond("checkin", id, body)


@org.post("/scenarios")
def scenario(body: Scenario, svc: Svc) -> Venue:
    return svc.scenario(body)


@org.post("/simulation/tick")
def tick(svc: Svc) -> Venue:
    return svc.tick()


@org.post("/simulation/reset")
def reset(svc: Svc) -> Venue:
    return svc.scenario(Scenario(scenario="reset"))


@org.patch("/pathways/{id}")
def restriction(id: str, body: Pathway, svc: Svc) -> Venue:
    return svc.pathway(id, body)


@org.post("/evaluate")
def compare(body: Demand, svc: Svc):
    return svc.compare(body)


@org.get("/analytics")
def analytics(svc: Svc):
    return svc.analytics()


app.include_router(org)
