"""Credential-safe database URL adaptation for psycopg and SQLAlchemy."""
from sqlalchemy.engine import make_url


def sqlalchemy_url(value: str):
    url = make_url(value)
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("Only PostgreSQL with psycopg is supported")
    return url.set(drivername="postgresql+psycopg")


def psycopg_url(value: str) -> str:
    return sqlalchemy_url(value).set(drivername="postgresql").render_as_string(hide_password=False)
