# v1.0.0 database fixtures (Increment 10 upgrade test)

Produced by the **v1.0.0 code itself** (tag `v1.0.0`, commit `6972943`), not hand-written:

```bash
git worktree add /tmp/v100 v1.0.0 && cd /tmp/v100/backend
PYTHONPATH=. python <this repo>/backend/tests/fixtures/v1_0_0/generate_v1_0_0_db.py sqlite+pysqlite:////tmp/v100.db
PYTHONPATH=. python .../generate_v1_0_0_db.py postgresql+psycopg://gts:...@127.0.0.1:5432/gts_v100_src
python -c "import sqlite3;c=sqlite3.connect('/tmp/v100.db');open('gts_v1.0.0_sqlite.sql','w').write('\n'.join(c.iterdump())+'\n')"
pg_dump -d gts_v100_src --inserts --no-owner --no-privileges --no-comments > gts_v1.0.0_postgres.sql   # \restrict lines removed
```

Schema `0005_v1_trading_core` (v1.0.0 head). Content, all FIXTURE/DEMO (no market data): local owner, seeded strategy
templates + one VISUAL version, a FIXTURE contract spec and quote, a paper account with confirmed risk limits, two filled
paper orders (one closed with realized P&L, one open), a synthetic DEMO dataset (600 H1 bars) and one stored backtest.
Used by `tests/test_inc10_upgrade_v100.py` (SQLite always; PostgreSQL with `GTS_TEST_PG_URL`).
