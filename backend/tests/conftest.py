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


@pytest.fixture
def db_client():  # type: ignore[no-untyped-def]
    """TestClient whose DB is a fresh shared in-memory SQLite with the full schema."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    import app.models  # noqa: F401
    from app.database.base import Base
    from app.database.session import get_session

    engine = create_engine("sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    maker = sessionmaker(bind=engine, expire_on_commit=False)

    def override():  # type: ignore[no-untyped-def]
        with maker() as s:
            yield s

    application = create_app()
    application.dependency_overrides[get_session] = override
    client = TestClient(application)
    client.engine = engine  # type: ignore[attr-defined]  # lets tests inspect / tamper with stored rows
    return client
