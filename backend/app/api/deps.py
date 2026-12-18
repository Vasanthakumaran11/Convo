"""FastAPI dependency providers."""

from functools import lru_cache

from fastapi import Request

from app.core.config import get_settings
from app.services.job_manager import JobManager
from app.storage.base import StorageBackend
from app.storage.local import LocalStorageBackend


@lru_cache
def get_storage_backend() -> StorageBackend:
    """Return configured StorageBackend singleton."""
    settings = get_settings()
    return LocalStorageBackend(root_dir=settings.local_storage_path)


def get_job_manager(request: Request) -> JobManager:
    """Retrieve the app-scoped JobManager from FastAPI state."""
    return request.app.state.job_manager
