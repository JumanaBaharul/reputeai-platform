import io
import json
import os
import secrets
import threading
import time
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, FastAPI, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.db import database
from backend.preview import HEADERS, preview
from backend.workflow import (
    ID,
    Client,
    Decide,
    Edit,
    Fault,
    G,
    L,
    Publish,
    Resume,
    Root,
    Start,
    advance,
    begin,
    command,
    digest,
    uid,
)

engine = database()
sessions = {}
attempts = []
lock = threading.Lock()


def account():
    return json.loads(Path("private/account.json").read_text())


def context(u):
    return dict(t=u["tenant"], a=u["actor"], b=u["brand"], stores=u["stores"])


scope = "tenant=:t AND actor=:a AND brand=:b AND store=ANY(:stores)"


def public(w):
    return {
        **w,
        "steps": [
            {k: v for k, v in step.items() if k not in ("key", "payload", "retry_key")}
            for step in w["steps"]
        ],
    }


def save(conn, w, delay):
    conn.execute(
        text(
            "UPDATE flows SET state=cast(:w as jsonb),due=now()+cast(:d as integer)*interval '1 second' WHERE id=:i"
        ),
        dict(i=w["workflow_id"], w=json.dumps(w), d=delay),
    )


def tick():
    u = account()
    with engine.begin() as conn:
        w = conn.scalar(
            text(
                f"SELECT state FROM flows WHERE {scope} AND due<=now() ORDER BY due LIMIT 1 FOR UPDATE SKIP LOCKED"
            ),
            context(u),
        )
        if not w:
            return False
        try:
            delay = advance(w, Client(u, w["trace_id"]))
        except Exception as e:
            w["status"] = "failed"
            w["steps"][-1].update(status="failed", error="CONTRACT_" + type(e).__name__)
            delay = None
        save(conn, w, delay)
        return True


def worker(stop):
    while not stop.is_set():
        try:
            if not tick():
                stop.wait(0.5)
        except Exception as e:
            print("Worker paused", type(e).__name__)
            stop.wait(3)


@asynccontextmanager
async def lifespan(app):
    stop = threading.Event()
    thread = threading.Thread(target=worker, args=(stop,), daemon=True)
    thread.start()
    yield
    stop.set()
    thread.join(10)


app = FastAPI(title="ReputeAI", version="1.0", lifespan=lifespan)


@app.middleware("http")
async def headers(req: Request, call_next):
    req.state.trace = uid()
    try:
        req.state.trace = str(UUID(req.headers.get("x-request-id", "")))
    except ValueError:
        pass
    if req.headers.get("host") not in (
        "127.0.0.1:8003",
        "127.0.0.1:5175",
        "localhost:8003",
        "testserver",
    ):
        return Response(status_code=403)
    res = await call_next(req)
    res.headers.update(
        {
            "X-Request-ID": req.state.trace,
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
        }
    )
    return res


@app.exception_handler(Fault)
async def fault(req: Request, e: Fault):
    return JSONResponse(
        dict(
            schema_version="1.0",
            error=dict(
                code=e.code,
                message=e.code.replace("_", " ").capitalize(),
                trace_id=req.state.trace,
                retryable=e.status >= 500 or e.status == 429,
            ),
        ),
        status_code=e.status,
    )


@app.exception_handler(RequestValidationError)
async def invalid(req, e):
    return await fault(req, Fault("INVALID_INPUT", 422))


def origin(req):
    if req.headers.get("origin") not in (
        "http://127.0.0.1:8003",
        "http://127.0.0.1:5175",
        "http://localhost:8003",
    ):
        raise Fault("INVALID_ORIGIN", 403)


def auth(req: Request):
    sid = req.cookies.get("reputeai")
    sess = sessions.get(sid)
    if not sess or sess[0] < time.time():
        raise Fault("LOGIN_REQUIRED", 401)
    if req.method != "GET":
        origin(req)
        if req.headers.get("x-csrf-token") != sess[1]:
            raise Fault("CSRF", 403)
    u = account()
    if digest(u) != sess[2]:
        raise Fault("LOGIN_REQUIRED", 401)
    return u


class Login(Root):
    username: ID
    password: ID


def session_data(u, csrf):
    return dict(
        schema_version="1.0",
        actor=u["actor"],
        brand_id=u["brand"],
        stores=u["stores"],
        csrf_token=csrf,
    )


@app.post("/v1/session")
def login(req: Request, res: Response, x: Login):
    origin(req)
    with lock:
        attempts[:] = [t for t in attempts if t > time.time() - 60]
        if len(attempts) >= 8:
            raise Fault("THROTTLED", 429)
        attempts.append(time.time())
    u = account()
    try:
        if (
            not PasswordHasher().verify(u["hash"], x.password)
            or x.username != u["actor"]
        ):
            raise Fault("INVALID_LOGIN", 401)
    except VerifyMismatchError:
        raise Fault("INVALID_LOGIN", 401)
    sessions.pop(req.cookies.get("reputeai"), None)
    sid, csrf = secrets.token_urlsafe(32), uid()
    sessions[sid] = (time.time() + 28800, csrf, digest(u))
    res.set_cookie(
        "reputeai",
        sid,
        httponly=True,
        samesite="strict",
        max_age=28800,
        secure=req.url.scheme == "https",
    )
    return session_data(u, csrf)


@app.get("/v1/session")
def current(req: Request, u=Depends(auth)):
    return session_data(u, sessions[req.cookies["reputeai"]][1])


@app.delete("/v1/session")
def logout(req: Request, res: Response, u=Depends(auth)):
    sessions.pop(req.cookies["reputeai"], None)
    res.delete_cookie("reputeai")
    return {"schema_version": "1.0"}


@app.get("/v1/health")
def health():
    flags = {}
    for agent in (L, G):
        try:
            import httpx

            h = httpx.get(
                os.environ[agent + "_URL"].rstrip("/") + "/v1/health",
                timeout=2,
                trust_env=False,
            ).json()
            flags[agent] = (
                "Ready"
                if h.get("database")
                and h.get("model_configured")
                and h.get("encoder_cached", True)
                and h.get("environment") == "Sandbox"
                else "Degraded"
            )
        except Exception:
            flags[agent] = "Offline"
    return dict(schema_version="1.0", services=flags)


@app.get("/v1/profile")
def profile(req: Request, store_id: str, u=Depends(auth)):
    return dict(schema_version="1.0", **Client(u, req.state.trace).profile(store_id))


def read(conn, u, i, locked=False):
    w = conn.scalar(
        text(
            f"SELECT state FROM flows WHERE {scope} AND id=:i"
            + (" FOR UPDATE" if locked else "")
        ),
        dict(context(u), i=i),
    )
    if not w:
        raise Fault("NOT_FOUND", 404)
    return w


def mutate(req, u, x, i=None):
    key = req.headers.get("idempotency-key", "")
    if not 1 <= len(key) <= 128:
        raise Fault("KEY_REQUIRED", 400)
    args = dict(context(u), path=req.url.path, key=key, h=digest(x.model_dump()))
    try:
        with engine.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), args)
            prev = conn.execute(
                text(
                    "SELECT digest,flow FROM commands WHERE tenant=:t AND actor=:a AND path=:path AND key=:key"
                ),
                args,
            ).first()
            if prev:
                if prev.digest != args["h"]:
                    raise Fault("KEY_CONFLICT")
                return public(read(conn, u, prev.flow))
            if i:
                w = read(conn, u, i, True)
                command(w, args["path"].split("/")[-1], x)
            else:
                w = begin(x, Client(u, req.state.trace))
                r = w["review"]
                conn.execute(
                    text(
                        "INSERT INTO flows(id,tenant,actor,brand,store,source,review,state) VALUES (:i,:t,:a,:b,:s,:src,:rid,'{}')"
                    ),
                    dict(
                        args,
                        i=w["workflow_id"],
                        s=r["business"]["store_id"],
                        src=r["source"],
                        rid=r["review_id"],
                    ),
                )
            save(conn, w, 0)
            conn.execute(
                text("INSERT INTO commands VALUES (:t,:a,:path,:key,:h,:i)"),
                dict(args, i=w["workflow_id"]),
            )
            return public(w)
    except IntegrityError:
        raise Fault("REVIEW_ALREADY_EXISTS")


base = "/v1/workflows"


@app.post(base, status_code=202)
def start(req: Request, x: Start, u=Depends(auth)):
    return mutate(req, u, x)


@app.get(base + "/{i}")
def detail(i: UUID, u=Depends(auth)):
    with engine.connect() as conn:
        return public(read(conn, u, i))


@app.post(base + "/{i}/resume", status_code=202)
def resume(req: Request, i: UUID, x: Resume, u=Depends(auth)):
    return mutate(req, u, x, i)


@app.post(base + "/{i}/decisions", status_code=202)
def decide(req: Request, i: UUID, x: Decide, u=Depends(auth)):
    return mutate(req, u, x, i)


@app.post(base + "/{i}/revisions", status_code=202)
def edit(req: Request, i: UUID, x: Edit, u=Depends(auth)):
    return mutate(req, u, x, i)


@app.post(base + "/{i}/publish", status_code=202)
def publish(req: Request, i: UUID, x: Publish, u=Depends(auth)):
    return mutate(req, u, x, i)


@app.get(base)
@app.get("/v1/activity")
@app.get("/v1/quality")
def listing(
    req: Request, store_id: str, cursor: int = 0, limit: int = 100, u=Depends(auth)
):
    if store_id not in u["stores"]:
        raise Fault("SCOPE_DENIED", 403)
    if cursor < 0 or not 1 <= limit <= 100:
        raise Fault("INVALID_PAGE", 422)
    with engine.connect() as conn:
        items = [
            public(w)
            for w in conn.scalars(
                text(
                    f"SELECT state FROM flows WHERE {scope} AND store=:s ORDER BY created DESC LIMIT :l OFFSET :o"
                ),
                dict(context(u), s=store_id, l=limit + 1, o=cursor),
            )
        ]
    more = len(items) > limit
    items = items[:limit]
    if req.url.path != base:
        fields = ["trace_id", "workflow_id", "status"] + (
            ["steps"] if req.url.path.endswith("activity") else ["reply", "analysis"]
        )
        items = [{k: w.get(k) for k in fields} for w in items]
    return dict(
        schema_version="1.0", items=items, next_cursor=cursor + limit if more else None
    )


@app.get(base + "/{i}/export")
def export(req: Request, i: UUID, u=Depends(auth)):
    with engine.connect() as conn:
        w = read(conn, u, i)
    jobs = {
        L if s["name"] == "analyses" else G: s["job_id"]
        for s in w["steps"]
        if s["status"] == "succeeded"
        and s["name"] in ("analyses", "responses", "revisions")
    }
    if not jobs:
        raise Fault("NO_COMPLETED_ROWS")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for agent, j in jobs.items():
            z.writestr(
                agent + "-sandbox.xlsx",
                Client(u, req.state.trace).call(agent, "exports/" + j),
            )
    return Response(
        buf.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="ReputeAI-sandbox-{i}.zip"'
        },
    )


@app.post("/v1/preview")
def check_excel(req: Request, store_id: str, file: UploadFile, u=Depends(auth)):
    p = Client(u, req.state.trace).profile(store_id)
    with engine.connect() as conn:
        ids = set(
            conn.scalars(
                text(
                    f"SELECT review FROM flows WHERE {scope} AND store=:s AND source='excel'"
                ),
                dict(context(u), s=store_id),
            )
        )
    try:
        items = preview(file.file.read(1000001), p["business"], ids)
    except Fault:
        raise
    except Exception:
        raise Fault("INVALID_WORKBOOK", 422)
    return dict(schema_version="1.0", headers=HEADERS, items=items)


app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
