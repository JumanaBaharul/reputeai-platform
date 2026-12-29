import hashlib
import os
import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from urllib.parse import quote

import httpx
import rfc8785
from pydantic import BaseModel, ConfigDict, Field, field_validator

ID = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^\S(.*\S)?$")]
Text = Annotated[str, Field(max_length=1500, pattern=r"\S")]


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Business(Strict):
    brand_id: ID
    store_id: ID
    brand_name: ID
    business_name: ID
    business_category: ID
    gbp_location_id: ID | None = None
    industry: ID | None = None
    services: list[ID]
    location: Text | None = None
    business_description: Text | None = None
    brand_type: ID | None = None
    config_version: ID


class Review(Strict):
    business: Business
    source: Literal["manual", "api", "excel", "gbp"]
    review_id: ID
    review_text: Text
    star_rating: int | None = Field(None, ge=1, le=5)
    reviewer_name: ID | None = None
    review_date: str | None = Field(
        None,
        pattern=r"^\d{4}-\d\d-\d\d(T\d\d:\d\d:\d\d(\.\d{1,3})?(Z|[+-]\d\d:\d\d))?$",
    )
    language_hint: str | None = Field(
        None, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})*$"
    )

    @field_validator("review_date")
    @classmethod
    def normalize(cls, v):
        if v is None:
            return v
        if len(v) == 10:
            return date.fromisoformat(v).isoformat()
        return (
            datetime.fromisoformat(v)
            .astimezone(UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )


class Root(Strict):
    schema_version: Literal["1.0"]


class Start(Root):
    review: Review
    operation: Literal["analyse", "draft", "full"]


class Resume(Root):
    expected_version: int = Field(ge=1)


class Revision(Resume):
    revision: int = Field(ge=1)


class Decide(Revision):
    decision: Literal["Approved", "Rejected"]
    reason: Text


class Edit(Revision):
    text: Text
    reason: Text


class Publish(Revision):
    mode: Literal["sandbox"]


class Fault(Exception):
    def __init__(self, code: str, status: int = 409, delay: int = 0):
        self.code, self.status, self.delay = code, status, delay


def digest(data: dict) -> str:
    return hashlib.sha256(rfc8785.dumps(data)).hexdigest()


def identity(r: dict, tenant: str) -> str:
    b = r["business"]
    return digest(
        {
            **{k: v for k, v in r.items() if k != "business"},
            "tenant_id": tenant,
            "brand_id": b["brand_id"],
            "store_id": b["store_id"],
        }
    )


def uid() -> str:
    return str(uuid.uuid4())


def now() -> str:
    return datetime.now(UTC).isoformat()


L = "REVIEWLENS"
G = "REPLYGUARD"


class Client:
    def __init__(self, user: dict, trace: str):
        self.user = user
        self.trace = trace

    def call(self, agent: str, path: str, body: dict | None = None, key: str = ""):
        headers = {
            "Authorization": "Bearer " + os.environ[agent + "_SERVICE_TOKEN"],
            "X-Actor-ID": self.user["actor"],
            "X-Tenant-ID": self.user["tenant"],
            "X-Request-ID": self.trace,
        }
        if body is not None:
            headers["Idempotency-Key"] = key
        try:
            res = httpx.request(
                "POST" if body is not None else "GET",
                os.environ[agent + "_URL"].rstrip("/") + "/v1/" + path,
                headers=headers,
                json=body,
                timeout=8,
                trust_env=False,
            )
            if res.status_code >= 400:
                err = res.json().get("error", {})
                raise Fault(
                    err.get("code") or "UPSTREAM_ERROR",
                    res.status_code,
                    int(res.headers.get("retry-after", "0")),
                )
            if path.startswith("exports/"):
                if not res.content.startswith(b"PK"):
                    raise Fault("INVALID_EXPORT")
                return res.content
            data = res.json()
            if data.get("schema_version") != "1.0":
                raise Fault("VERSION_MISMATCH")
            return data
        except (ValueError, httpx.HTTPError):
            raise Fault(agent + "_UNAVAILABLE", 503)

    def profile(self, store: str) -> dict:
        if store not in self.user["stores"]:
            raise Fault("SCOPE_DENIED", 403)
        pair = []
        for agent in (L, G):
            items = self.call(
                agent, "stores?brand_id=" + quote(self.user["brand"], safe="")
            )["items"]
            p = next(
                (
                    x
                    for x in items
                    if x["store_id"] == store and x["brand_id"] == self.user["brand"]
                ),
                None,
            )
            if not p:
                raise Fault("SCOPE_DENIED", 403)
            pair.append(p)
        a, b = pair
        if any(a.get(k) != b.get(k) for k in Business.model_fields):
            raise Fault("PROFILE_MISMATCH")
        return dict(
            business=Business(
                **{k: a.get(k) for k in Business.model_fields}
            ).model_dump(),
            policy_version=b["policy_version"],
            taxonomy_version=a["taxonomy_version"],
        )


def queue(w: dict, name: str, body: dict) -> None:
    w["steps"].append(
        dict(
            name=name,
            key=uid(),
            payload={"schema_version": "1.0", **body},
            status="queued",
            attempt=0,
            updated_at=now(),
        )
    )
    w["status"] = {
        "analyses": "analysing",
        "responses": "generating",
        "revisions": "validating",
        "decisions": "deciding",
        "publish": "publishing",
    }[name]


def begin(x: Start, client: Client) -> dict:
    r = x.review.model_dump()
    p = client.profile(r["business"]["store_id"])
    if p["business"] != r["business"]:
        raise Fault("PROFILE_MISMATCH")
    w = dict(
        schema_version="1.0",
        workflow_id=uid(),
        version=1,
        review_ref=uid(),
        review=r,
        review_digest=identity(r, client.user["tenant"]),
        profile=p,
        trace_id=client.trace,
        steps=[],
        created=now(),
        operation=x.operation,
        history=[],
    )
    queue(w, "analyses", dict(review=r))
    return w


def generate(w: dict) -> None:
    queue(
        w,
        "responses",
        dict(
            review=w["review"],
            analysis=w["analysis"],
            policy_version=w["profile"]["policy_version"],
        ),
    )


def command(w: dict, name: str, x: Resume) -> None:
    if x.expected_version != w["version"]:
        raise Fault("STALE_VERSION")
    s = w["steps"][-1]
    if name == "resume":
        if w["status"] == "analysed":
            generate(w)
        elif w["status"] == "failed" and s.get("retryable") and s["attempt"] < 6:
            if s.get("job_failed"):
                s["retry_key"] = uid()
            s.update(status="queued", failures=0, polls=0, error=None)
            w["status"] = "retrying"
        else:
            raise Fault("NO_SAFE_RETRY")
    else:
        r = w.get("reply")
        if (
            not r
            or w["status"]
            not in ("awaiting_approval", "blocked", "approved", "rejected")
            or x.revision != r["revision"]
        ):
            raise Fault("STALE_REVISION")
        if name == "publish" and w["status"] != "approved":
            raise Fault("APPROVAL_REQUIRED")
        if name == "decisions" and (
            r["approval_status"] != "Pending"
            or (x.decision == "Approved" and w["status"] != "awaiting_approval")
        ):
            raise Fault("DECISION_UNAVAILABLE")
        queue(w, name, x.model_dump(exclude={"expected_version"}))
    w["version"] += 1


def complete(w: dict, s: dict, item: dict) -> None:
    b = w["review"]["business"]
    if (
        any(item[k] != b[k] for k in ("brand_id", "store_id"))
        or item["review_digest"] != w["review_digest"]
        or item["review_id"] != w["review"]["review_id"]
    ):
        raise Fault("IDENTITY_MISMATCH")
    if s["name"] == "analyses":
        if (
            item["source"] != w["review"]["source"]
            or item["taxonomy_version"] != w["profile"]["taxonomy_version"]
            or item.get("business") not in (None, b)
        ):
            raise Fault("STALE_ANALYSIS")
        for group in [
            item["overall_evidence"],
            *[a["evidence"] for a in item["attributes"]],
        ]:
            for e in group:
                if (
                    not 0 <= e["start"] < e["end"] <= len(w["review"]["review_text"])
                    or w["review"]["review_text"][e["start"] : e["end"]] != e["quote"]
                ):
                    raise Fault("EVIDENCE_MISMATCH")
        w.update(analysis=item, status="analysed")
        if w["operation"] != "analyse":
            generate(w)
    else:
        if item["publish_mode"] != "sandbox" or item.get("published_at"):
            raise Fault("UNEXPECTED_MODE")
        if "reply" in w:
            previous = w["reply"]
            expected = previous["revision"] + int(s["name"] == "revisions")
            if (
                item["response_id"] != previous["response_id"]
                or item["revision"] != expected
            ):
                raise Fault("STALE_REVISION")
            if s["name"] == "publish" and item.get("simulation_status") != "succeeded":
                raise Fault("RECONCILE_DELIVERY")
            w["history"].append(w["reply"])
        w["reply"] = item
        w["status"] = (
            "simulated"
            if item.get("simulation_status") == "succeeded"
            else {"Approved": "approved", "Rejected": "rejected"}.get(
                item["approval_status"],
                "awaiting_approval"
                if item["generation_status"] == "ready"
                else "blocked",
            )
        )
    s.update(status="succeeded", error=None)


def advance(w: dict, c: Client) -> int | None:
    s = w["steps"][-1]
    name = s["name"]
    agent = L if name == "analyses" else G
    s.update(updated_at=now())
    w["version"] += 1
    try:
        if not s.get("job_id") or s.get("retry_key"):
            if c.profile(w["review"]["business"]["store_id"]) != w["profile"]:
                raise Fault("PROFILE_CHANGED")
            path = (
                name
                if name in ("analyses", "responses")
                else "responses/"
                + quote(w["reply"]["response_id"], safe="")
                + "/"
                + name
            )
            s["attempt"] += 1
            if s.get("retry_key"):
                job = c.call(
                    agent,
                    "jobs/" + s["job_id"] + "/retry",
                    {"schema_version": "1.0"},
                    s["retry_key"],
                )
                s.pop("retry_key")
                s.pop("job_failed")
            else:
                job = c.call(agent, path, s["payload"], s["key"])
            if name == "decisions":
                complete(w, s, job)
                return None
            s.update(job_id=job["job_id"], status="running", error=None)
            return 1
        job = c.call(agent, "jobs/" + s["job_id"])
        s.update(
            status=job["status"], counts=job["counts"], polls=s.get("polls", 0) + 1
        )
        if job["status"] in ("queued", "running", "retry_wait"):
            progress = next(iter(job.get("rows", [])), {})
            s.update(
                next_attempt=progress.get("next_attempt"),
                error=(progress.get("error") or {}).get("code"),
            )
            if s["polls"] >= 150:
                raise Fault("POLL_DEADLINE", 504)
            if s.get("next_attempt"):
                due = datetime.fromisoformat(s["next_attempt"])
                remaining = (due - datetime.now(UTC)).total_seconds()
                if remaining > 5:
                    return min(3600, int(remaining) + 1)
            return min(5, 1 + s["polls"] // 5)
        row = job["rows"][0]
        s.update(
            result_id=row.get("result_id"),
            review_ref=row.get("review_ref"),
            revision=row.get("revision"),
        )
        if job["status"] != "succeeded":
            err = row.get("error") or {}
            s.update(
                job_failed=True,
                retryable=bool(err.get("retryable")) and name != "publish",
                error=err.get("code", "JOB_FAILED"),
            )
            s["status"] = w["status"] = "failed"
            return None
        item = c.call(
            agent,
            ("analyses/" if agent == L else "responses/")
            + quote(s["result_id"], safe=""),
        )
        complete(w, s, item)
        return 0 if w["steps"][-1] is not s else None
    except Fault as exc:
        transient = exc.status in (429, 500, 502, 503, 504)
        s.update(error=exc.code, failures=s.get("failures", 0) + 1, retryable=transient)
        if transient and s["failures"] < 3 and exc.code != "POLL_DEADLINE":
            s["status"] = "retry_wait"
            return max(exc.delay, 2 ** s["failures"])
        s["status"] = w["status"] = "failed"
        return None
