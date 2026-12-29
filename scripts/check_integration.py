"""Read the synthetic demo runs, check isolation and exercise local denial paths."""

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import httpx
from openpyxl import load_workbook

from backend.workflow import identity, uid
from scripts.verify import connect, url


def check():
    assert (
        httpx.get(url + "/v1/workflows?store_id=s1", trust_env=False).status_code == 401
    )
    c = connect()
    assert c.get("workflows?store_id=s9").status_code == 403
    contract = Path("docs/INTEGRATION_CONTRACT.md").read_text(encoding="utf8")
    seen = set()
    for store in ("s1", "s2"):
        rows = c.get("workflows?store_id=" + store).json()["items"]
        for w in rows:
            r = w["review"]
            assert r["business"]["store_id"] == store
            if r["review_id"] not in ("RA-CEDAR-001", "RA-WEST-002", "RA-MIX-003"):
                continue
            seen.add(r["review_id"])
            a = w["analysis"]
            assert identity(r, "t1") == w["review_digest"] == a["review_digest"]
            assert a["provenance"]["trace_id"] == w["trace_id"]
            for aspect in a["attributes"]:
                for e in aspect["evidence"]:
                    assert r["review_text"][e["start"] : e["end"]] == e["quote"]
            path = "workflows/" + w["workflow_id"]
            y = w.get("reply")
            if not y:
                continue
            assert y["provenance"]["trace_id"] == w["trace_id"]
            assert (
                y["review_digest"] == w["review_digest"]
                and y["review_id"] == r["review_id"]
            )
            assert (
                y["publish_mode"] == "sandbox"
                and y["publishing_status"] == "Pending"
                and y.get("published_at") is None
            )
            if w["status"] == "blocked":
                payload = dict(
                    schema_version="1.0",
                    expected_version=w["version"],
                    revision=y["revision"],
                )
                assert (
                    c.post(
                        path + "/publish",
                        json=dict(payload, mode="sandbox"),
                        headers={"Idempotency-Key": uid()},
                    ).status_code
                    == 409
                )
                assert (
                    c.post(
                        path + "/publish",
                        json=dict(payload, mode="live"),
                        headers={"Idempotency-Key": uid()},
                    ).status_code
                    == 422
                )
                assert c.get(path).json()["version"] == w["version"]
            z = ZipFile(BytesIO(c.get(path + "/export").content))
            assert len(z.namelist()) == 2
            for name in z.namelist():
                wb = load_workbook(BytesIO(z.read(name)))
                for sheet in wb:
                    headers = ", ".join(cell.value for cell in sheet[1])
                    assert headers in contract, headers
                    assert sheet["A2"].value == r["review_id"]
            print(
                r["review_id"],
                w["status"],
                len(a["attributes"]),
                y["revision"],
                y["approval_status"],
                y.get("simulation_status"),
                "identity, trace, evidence and three export headers passed",
            )
    assert {"RA-CEDAR-001", "RA-WEST-002"} <= seen
    c.delete("session")


if __name__ == "__main__":
    check()
