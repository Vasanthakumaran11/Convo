"""FastAPI application factory and lifespan configuration."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import get_storage_backend
from app.api.v1.router import api_v1_router
from app.api.ws import ws_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import engine
from app.services.job_manager import JobManager

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB tables, storage, and background JobManager on startup."""
    settings = get_settings()
    setup_logging(settings.log_level)
    logger.info("Starting %s (%s)", settings.app_name, settings.app_env)

    Base.metadata.create_all(bind=engine)

    storage = get_storage_backend()
    job_manager = JobManager(storage=storage, max_workers=1)
    job_manager.set_event_loop(asyncio.get_running_loop())
    app.state.job_manager = job_manager

    yield

    logger.info("Shutting down %s", settings.app_name)
    job_manager.shutdown()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Local AI-Powered Multi-Speaker Audio Intelligence & Environmental Sound Understanding API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    app.include_router(ws_router)
    return app


app = create_app()
