import json
import os
import secrets
from pathlib import Path

from argon2 import PasswordHasher
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine

load_dotenv(".env", encoding="utf-8-sig")


def database(migrate=False):
    role = "reputeai_migrate" if migrate else "reputeai_app"
    password = os.getenv("PGPASSWORD")
    if migrate:
        password = (
            os.getenv("MIGRATION_PASSWORD")
            or (
                Path(os.environ["LOCALAPPDATA"])
                / "ProManageDev/private/reputeai.migration"
            )
            .read_text()
            .strip()
        )
    return create_engine(
        URL.create(
            "postgresql+psycopg",
            role,
            password,
            os.getenv("PGHOST", "127.0.0.1"),
            int(os.getenv("PGPORT", "55432")),
            "reputeai",
        ),
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 4},
    )


if __name__ == "__main__":
    root = Path("private")
    root.mkdir(exist_ok=True, mode=0o700)
    password = secrets.token_urlsafe(22)
    with (root / "account.json").open("x") as f:
        json.dump(
            dict(
                actor="operator",
                tenant="t1",
                stores=["s1", "s2"],
                brand="b1",
                hash=PasswordHasher().hash(password),
            ),
            f,
        )
    with (root / "login.json").open("x") as f:
        json.dump(dict(username="operator", password=password), f)
