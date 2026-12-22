import os

os.environ.setdefault("GTS_ENV", "test")
os.environ.setdefault("GTS_LOCAL_API_TOKEN", "test-token-123456")
os.environ.setdefault("GTS_DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("GTS_SECRET_BACKEND", "memory")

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


@pytest.fixture
def pg_client():  # type: ignore[no-untyped-def]
    """TestClient on a real PostgreSQL (GTS_TEST_PG_URL) whose schema was created by `alembic upgrade head`.

    Every table except alembic_version is truncated first, so each test starts empty. Skipped without the env var.
    """
    url = os.environ.get("GTS_TEST_PG_URL")
    if not url:
        pytest.skip("GTS_TEST_PG_URL not set (PostgreSQL tests run in CI)")
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.orm import sessionmaker

    from app.database.session import get_session

    engine = create_engine(url, future=True)
    tables = [t for t in inspect(engine).get_table_names() if t != "alembic_version"]
    if not tables:
        pytest.fail("PostgreSQL schema is empty: run `alembic upgrade head` first")
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE " + ", ".join(f'"{t}"' for t in tables) + " RESTART IDENTITY CASCADE"))
    maker = sessionmaker(bind=engine, expire_on_commit=False)

    def override():  # type: ignore[no-untyped-def]
        with maker() as s:
            yield s

    application = create_app()
    application.dependency_overrides[get_session] = override
    client = TestClient(application)
    client.engine = engine  # type: ignore[attr-defined]
    return client
