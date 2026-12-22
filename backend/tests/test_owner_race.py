"""Concurrent first requests must not fail creating the local owner (fresh database race)."""
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401  (registers all tables)
from app.database.base import Base
from app.models import User
from app.services.owner import LOCAL_OWNER_EMAIL, get_or_create_owner


def test_owner_insert_race_rereads_existing_row(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'race.db'}")
    Base.metadata.create_all(eng)
    S = sessionmaker(eng)
    with S() as a, S() as b:
        ua = get_or_create_owner(a)
        a.commit()
        # Simulate b having looked before a committed: its first lookup sees no owner, so it tries the insert.
        real = b.scalar
        calls = {"n": 0}

        def scalar(stmt, *args, **kw):
            calls["n"] += 1
            return None if calls["n"] == 1 else real(stmt, *args, **kw)

        b.scalar = scalar  # type: ignore[method-assign]
        ub = get_or_create_owner(b)
        assert ub.id == ua.id
        assert len(list(b.execute(select(User).where(User.email == LOCAL_OWNER_EMAIL)).scalars())) == 1
