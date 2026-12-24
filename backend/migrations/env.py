from logging.config import fileConfig

from alembic import context
from app.core.config import Settings
from app.core.database import sqlalchemy_url
from app.repositories.models import Base
from sqlalchemy import engine_from_config, pool

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata
if not config.get_main_option("sqlalchemy.url"):
    value = Settings().database_url
    if not value:
        raise RuntimeError("DATABASE_URL is required for migrations")
    config.set_main_option("sqlalchemy.url", sqlalchemy_url(value).render_as_string(
        hide_password=False).replace("%", "%%"))


def run_migrations_offline():
    context.configure(url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata,
                      literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(config.get_section(config.config_ini_section, {}),
                                     prefix="sqlalchemy.", poolclass=pool.NullPool)
    try:
        with connectable.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata)
            with context.begin_transaction():
                context.run_migrations()
    except Exception:  # noqa: BLE001 - redact database/credential details at boundary
        raise RuntimeError("PostgreSQL migration failed; check local configuration") from None
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
