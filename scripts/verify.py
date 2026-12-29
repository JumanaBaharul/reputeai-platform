"""Opt-in synthetic API check. Stops before a decision."""

import json
import sys
import time
import uuid
from pathlib import Path

import httpx

url = "http://127.0.0.1:8003"


def connect():
    c = httpx.Client(
        base_url=url + "/v1/", headers={"Origin": url}, timeout=35, trust_env=False
    )
    r = c.post(
        "session",
        json=dict(
            schema_version="1.0", **json.loads(Path("private/login.json").read_text())
        ),
    )
    r.raise_for_status()
    c.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return c


def post(c, path, **body):
    key = str(uuid.uuid4())

    def send():
        return c.post(
            path,
            json=dict(schema_version="1.0", **body),
            headers={"Idempotency-Key": key},
        )

    r = send()
    if r.status_code != 202:
        print(r.status_code, r.text[:160])
        raise SystemExit(1)
    assert send().json()["workflow_id"] == r.json()["workflow_id"]
    return r.json()


def show(w):
    print(
        w["workflow_id"],
        w["status"],
        [(s["name"], s.get("error"), s.get("job_id")) for s in w["steps"]],
        flush=True,
    )
    if w.get("analysis"):
        print(
            w["analysis"]["provenance"],
            w["analysis"]["overall_sentiment"],
            [a["attribute"] for a in w["analysis"]["attributes"]],
        )
    if w.get("reply"):
        r = w["reply"]
        print(
            r["provenance"],
            r["generated_response"],
            r["guardrail_status"],
            r["reason_codes"],
            r["uniqueness"],
            r["approval_status"],
        )


if __name__ == "__main__":
    c = connect()
    assert c.get("profile?store_id=s9").status_code == 403
    p = c.get("profile?store_id=s1")
    print("profile", p.status_code, flush=True)
    p.raise_for_status()
    rid = "RA-CEDAR-001"
    w = next(
        (
            x
            for x in c.get("workflows?store_id=s1").json()["items"]
            if x["review"]["review_id"] == rid
        ),
        None,
    )
    if not w and "analyse" in sys.argv:
        w = post(
            c,
            "workflows",
            operation="analyse",
            review=dict(
                business=p.json()["business"],
                review_id=rid,
                review_text="The server explained the seasonal menu clearly and the roasted pumpkin soup arrived piping hot.",
                source="manual",
                star_rating=5,
                review_date="2026-12-29",
            ),
        )
    if w:
        path = "workflows/" + w["workflow_id"]
        if "generate" in sys.argv and w["status"] == "analysed":
            w = post(c, path + "/resume", expected_version=w["version"])
        for _ in range(60):
            if w["status"] not in [
                "analysing",
                "generating",
                "validating",
                "publishing",
                "deciding",
            ]:
                break
            time.sleep(2)
            w = c.get(path).json()
        show(w)
    c.delete("session")
