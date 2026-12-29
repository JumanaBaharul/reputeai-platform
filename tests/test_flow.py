import json
from pathlib import Path

import pytest

from backend.workflow import (
    Client,
    Decide,
    Fault,
    Publish,
    Resume,
    Review,
    Start,
    advance,
    begin,
    command,
    digest,
    identity,
)

request, canonical, generate, analysis, job, reply = [
    json.loads(line)
    for line in Path("docs/INTEGRATION_CONTRACT.md")
    .read_text(encoding="utf8")
    .splitlines()
    if line.startswith("{")
]
review = Review(**request["review"])


class Fake(Client):
    def profile(self, store):
        return dict(
            business=review.business.model_dump(),
            taxonomy_version=analysis["taxonomy_version"],
            policy_version="1",
        )

    def call(self, a, path, body=None, key=""):
        self.calls.append((path, key))
        if path == "analyses" and len(self.calls) == 1:
            raise Fault("timeout", 504)
        if path == "responses":
            assert body["analysis"] == analysis
        if path == "jobs/j1":
            return dict(job, status="succeeded", rows=[dict(result_id="a1")])
        if path == "analyses/a1":
            return analysis
        if path == "responses/a1":
            if getattr(self, "sent", False):
                return dict(
                    reply, approval_status="Approved", simulation_status="succeeded"
                )
            return reply
        if path.endswith("/publish"):
            self.sent = True
        if path.endswith("decisions"):
            return dict(reply, approval_status="Approved")
        return job


def test_fixtures():
    assert (
        identity(review.model_dump(), "t1")
        == digest(canonical)
        == analysis["review_digest"]
        == reply["review_digest"]
    )
    assert generate["review"] == request["review"]
    assert job["status"] == "queued"


def test_recovery():
    c = Fake({"tenant": "t1"}, "demo")
    c.calls = []
    w = begin(Start(**request, operation="analyse"), c)
    assert advance(w, c) == 2
    w = json.loads(json.dumps(w))
    advance(w, c)
    assert c.calls[0] == c.calls[1]
    advance(w, c)
    assert w["status"] == "analysed"
    command(w, "resume", Resume(schema_version="1.0", expected_version=w["version"]))
    advance(w, c)
    advance(w, c)
    assert w["status"] == "awaiting_approval"
    assert [p for p, k in c.calls].count("analyses") == 2
    with pytest.raises(Fault):
        command(
            w,
            "publish",
            Publish(
                schema_version="1.0",
                revision=1,
                mode="sandbox",
                expected_version=w["version"],
            ),
        )
    command(
        w,
        "decisions",
        Decide(
            schema_version="1.0",
            revision=1,
            reason="checked",
            decision="Approved",
            expected_version=w["version"],
        ),
    )
    advance(w, c)
    x = Publish(
        schema_version="1.0", revision=1, mode="sandbox", expected_version=w["version"]
    )
    command(w, "publish", x)
    with pytest.raises(Fault):
        command(w, "publish", x)
    advance(w, c)
    advance(w, c)
    assert w["status"] == "simulated"
    assert (
        w["reply"]["publishing_status"] == "Pending"
        and w["reply"]["published_at"] is None
    )
    with pytest.raises(Fault):
        command(w, "publish", x.model_copy(update={"expected_version": w["version"]}))
    assert len([path for path, key in c.calls if path.endswith("/publish")]) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("review_digest", "bad"),
        ("source", "api"),
        ("overall_evidence", [{"start": 0, "end": 2, "quote": "xx"}]),
    ],
)
def test_invalid_handoff(field, value):
    from backend.workflow import complete

    c = Fake({"tenant": "t1"}, "demo")
    w = begin(Start(**request, operation="full"), c)
    with pytest.raises(Fault):
        complete(w, w["steps"][0], {**analysis, field: value})
    assert "analysis" not in w


def test_outage_after_acceptance():
    c = Fake({"tenant": "t1"}, "demo")
    c.calls = [("initial", "")]
    w = begin(Start(**request, operation="analyse"), c)
    advance(w, c)

    def outage(*args):
        raise Fault("OFFLINE", 503)

    c.call = outage
    for delay in (2, 4, None):
        assert advance(w, c) == delay
    assert w["status"] == "failed"
    command(w, "resume", Resume(schema_version="1.0", expected_version=w["version"]))
    del c.call
    advance(w, c)
    assert w["status"] == "analysed"
    assert sum(path == "analyses" for path, key in c.calls) == 1


def test_denied():
    c = Client(dict(stores=["s1"], brand="b1"), "trace")
    with pytest.raises(Fault):
        c.profile("s2")


def test_divergence():
    c = Client(dict(stores=["s1"], brand="b1"), "trace")
    c.call = lambda a, p: dict(
        items=[dict(review.business.model_dump(), business_name=a)]
    )
    with pytest.raises(Fault, match="PROFILE_MISMATCH"):
        c.profile("s1")


def test_live_denied():
    with pytest.raises(ValueError):
        Publish(schema_version="1.0", revision=1, mode="live", expected_version=1)


def test_agent_quota_wait():
    from datetime import UTC, datetime, timedelta

    c = Fake({"tenant": "t1"}, "demo")
    c.calls = [("initial", "")]
    w = begin(Start(**request, operation="analyse"), c)
    advance(w, c)
    due = (datetime.now(UTC) + timedelta(minutes=55)).isoformat()
    c.call = lambda *args: dict(
        job,
        status="retry_wait",
        rows=[dict(next_attempt=due, error=dict(code="DAILY_LIMIT"))],
    )
    assert 3299 <= advance(w, c) <= 3301
    assert w["steps"][-1]["job_id"] == "j1"
    assert w["steps"][-1]["error"] == "DAILY_LIMIT"
