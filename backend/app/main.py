from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langgraph.checkpoint.postgres import PostgresSaver
from sqlalchemy import text

from app.api.health import router
from app.api.auth import router as auth_router
from app.api.incidents import router as incidents_router
from app.api.knowledge import router as knowledge_router
from app.api.tools import router as tools_router
from app.core.config import get_settings
from app.core.database import psycopg_url
from app.core.logging import configure_logging
from app.integrations.mcp_client import MCPClient
from app.integrations.providers import create_provider
from app.repositories.memory import EpisodeMemory
from app.repositories.postgres import PostgresIncidentRepository
from app.services.events import EventHub
from app.services.incidents import IncidentService, WorkflowError
from app.services.knowledge import KnowledgeService
from app.services.auth import AuthService, PostgresAuthService


def make_knowledge(settings):
    secret = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
    return KnowledgeService(settings.data_dir, known_secret=secret)


def make_tools(settings):
    return MCPClient(settings.data_dir)


def make_postgres(settings):
    if not settings.database_url:
        raise RuntimeError("OPSPILOT_PERSISTENCE_BACKEND=postgresql requires DATABASE_URL")
    repository = None
    try:
        repository = PostgresIncidentRepository(settings.database_url,
            settings.database_pool_size, settings.database_max_overflow, settings.metric_retention)
        with repository.engine.connect() as connection:
            if connection.scalar(text("SELECT version_num FROM alembic_version")) != "0002_phase6_acceptance":
                raise RuntimeError("Migrations required")
            if connection.scalar(text("SELECT max(v) FROM checkpoint_migrations")) != 9:
                raise RuntimeError("Checkpoint migrations required")
        context = PostgresSaver.from_conn_string(psycopg_url(settings.database_url))
        checkpointer = context.__enter__()
        return repository, checkpointer, context
    except Exception:  # noqa: BLE001 - redact database/credential details at boundary
        if repository is not None:
            repository.engine.dispose()
        raise RuntimeError("PostgreSQL unavailable or unmigrated; run Alembic and check configuration") from None


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    app = FastAPI(title="OpsPilot AI", version="0.6.0",
                  description="Mock or Gemini reasoning with local RAG; remediation stays simulated")
    app.state.settings = settings
    setup_token = settings.admin_setup_token.get_secret_value() if settings.admin_setup_token else None
    auth_secret = settings.auth_secret.get_secret_value()
    app.state.auth = (PostgresAuthService(settings.database_url, auth_secret, setup_token)
                      if settings.persistence_backend == "postgresql"
                      else AuthService(settings.data_dir / "auth.sqlite3", auth_secret, setup_token))
    app.state.knowledge = make_knowledge(settings)
    app.state.event_hub = EventHub(settings.metric_retention, settings.stream_heartbeat_seconds)
    repository = None
    checkpointer = None
    checkpoint_context = None
    if settings.persistence_backend == "postgresql":
        repository, checkpointer, checkpoint_context = make_postgres(settings)
    app.state.incident_service = IncidentService(
        create_provider(settings.llm_provider, settings), app.state.knowledge,
        EpisodeMemory(settings.data_dir / "episodes.sqlite3"),
        tools=make_tools(settings), repository=repository, checkpointer=checkpointer,
        event_hub=app.state.event_hub,
    )

    @app.on_event("shutdown")
    def close_postgres():
        if checkpoint_context is not None:
            checkpoint_context.__exit__(None, None, None)
        if repository is not None:
            repository.engine.dispose()

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request, exc):
        if request.url.path.startswith("/api/v1/auth"):
            details = []
            for error in exc.errors():
                location = [str(value) for value in error.get("loc", []) if value != "body"]
                details.append({"field": location[-1] if location else "form", "message": error.get("msg", "Invalid value")})
            return JSONResponse(status_code=422, content={"detail": details})
        return JSONResponse(status_code=422, content={"detail": "Request validation failed"})

    @app.exception_handler(WorkflowError)
    async def workflow_error_handler(request, exc):
        return JSONResponse(status_code=exc.code, content={"detail": exc.message})
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = "default-src 'self'; connect-src 'self' http://127.0.0.1:8000 http://localhost:5173; style-src 'self' 'unsafe-inline'"
        return response
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "Last-Event-ID"],
        allow_credentials=True,
    )
    app.include_router(router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(incidents_router, prefix="/api/v1")
    app.include_router(knowledge_router, prefix="/api/v1")
    app.include_router(tools_router, prefix="/api/v1")
    return app


app = create_app()
