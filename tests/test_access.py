import secrets

from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from backend import main


def test_isolation(monkeypatch):
    password = secrets.token_urlsafe()
    account = dict(
        tenant="t1",
        brand="b1",
        stores=["s1"],
        actor="operator",
        hash=PasswordHasher().hash(password),
    )
    monkeypatch.setattr(main, "account", lambda: account)
    monkeypatch.setattr(main, "sessions", {})
    monkeypatch.setattr(main, "attempts", [])
    client = TestClient(main.app)
    assert (
        client.get(
            "/v1/profile?store_id=s1", headers={"X-Actor-ID": "operator"}
        ).status_code
        == 401
    )
    data = dict(schema_version="1.0", username="operator", password=password)
    assert client.post("/v1/session", json=data).status_code == 403
    client.headers["Origin"] = "http://127.0.0.1:8003"
    login = client.post("/v1/session", json=data)
    assert (
        login.status_code == 200 and "httponly" in login.headers["set-cookie"].lower()
    )
    assert client.delete("/v1/session").status_code == 403
    client.headers["X-CSRF-Token"] = login.json()["csrf_token"]
    for path in ("workflows", "quality", "activity", "profile"):
        assert client.get("/v1/" + path + "?store_id=s2").status_code == 403
    assert (
        client.post("/v1/workflows", json={"schema_version": "2.0"}).status_code == 422
    )
    account["tenant"] = "t2"
    assert client.get("/v1/session").status_code == 401
    account["tenant"] = "t1"
    assert client.delete("/v1/session").status_code == 200
    assert client.get("/v1/session").status_code == 401
