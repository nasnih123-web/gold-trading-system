import os

os.environ.setdefault("GTS_ENV", "test")
os.environ.setdefault("GTS_LOCAL_API_TOKEN", "test-token-123456")
os.environ.setdefault("GTS_DATABASE_URL", "sqlite+pysqlite:///:memory:")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402

TOKEN = os.environ["GTS_LOCAL_API_TOKEN"]


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def auth() -> dict[str, str]:
    return {"X-GTS-Token": TOKEN}
