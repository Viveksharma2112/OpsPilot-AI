# OpsPilot AI migrations

Run from the repository root after PostgreSQL is installed and `DATABASE_URL` is
configured:

```powershell
& .\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
```

The migration creates Phase 6 relational tables and never removes the existing
`.data/*.sqlite3` files. SQLite-to-PostgreSQL import is an explicit, idempotent
operation; it is not performed automatically at startup.
