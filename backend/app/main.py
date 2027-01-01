"""FastAPI application factory and lifespan."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .api.deps import async_session_factory, engine
from .api.errors import register_error_handling
from .api.routes import agents as agents_routes
from .api.routes import auth as auth_routes
from .api.routes import dashboard as dashboard_routes
from .api.routes import executions as executions_routes
from .api.routes import health
from .api.routes import tools as tools_routes
from .core.config import get_settings
from .observability.logging import configure_logging
from .services.tool_service import ToolService

logger = logging.getLogger("app.startup")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Startup: sync built-in tool metadata. Shutdown: dispose the pool."""
    try:
        async with async_session_factory() as session:
            count = await ToolService(session).sync_registry_to_db()
        logger.info("tool_metadata_synced", extra={"count": count})
    except Exception:
        # /health/ready will report the database as unavailable.
        logger.exception("tool_metadata_sync_failed")

    yield
    # Close the connection pool cleanly on shutdown.
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="AI Agent Execution Engine API",
        version=__version__,
        description=("Framework-free agent execution engine with full trace persistence."),
        debug=settings.app_debug,
        lifespan=lifespan,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )

    # CORS must be added before error handling so normal error responses carry
    # CORS headers. Credentials are required for the auth cookie.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    register_error_handling(app)

    app.include_router(health.router)
    app.include_router(auth_routes.router, prefix="/api/v1")
    app.include_router(agents_routes.router, prefix="/api/v1")
    app.include_router(tools_routes.router, prefix="/api/v1")
    app.include_router(executions_routes.router, prefix="/api/v1")
    app.include_router(dashboard_routes.router, prefix="/api/v1")

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "service": "ai-agent-execution-engine",
            "version": __version__,
            "docs": "/docs",
            "health": "/health/live",
        }

    return app


app = create_app()
