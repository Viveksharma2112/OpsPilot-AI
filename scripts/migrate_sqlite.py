"""Dry-run by default. --apply copies validated facts; never deletes legacy files."""
import argparse
import json

from app.core.config import Settings
from app.repositories.legacy_import import import_legacy
from app.repositories.postgres import PostgresIncidentRepository


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    repository = None
    try:
        settings = Settings()
        if not settings.database_url:
            raise ValueError("Database required")
        repository = PostgresIncidentRepository(settings.database_url)
        print(json.dumps(import_legacy(repository, settings.data_dir, apply=args.apply)))
    except Exception:  # noqa: BLE001 - redact database/credential details at boundary
        print("Legacy import failed; source files preserved. Check configuration and validated facts.")
        raise SystemExit(1) from None
    finally:
        if repository:
            repository.engine.dispose()


if __name__ == "__main__":
    main()
