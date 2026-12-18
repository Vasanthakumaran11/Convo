"""Shared response wrappers and health check schemas."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standardized API envelope."""

    success: bool = True
    data: T
    message: str | None = None


class HealthStatus(BaseModel):
    """System health check response."""

    status: str
    app_name: str
    database_ok: bool
    ffmpeg_available: bool
    device: str
    cuda_available: bool
    gpu_name: str | None = None
    vram_total_mb: int | None = None
    low_vram_mode: bool


class ModelInfo(BaseModel):
    """Configured and loaded status for a local AI model."""

    name: str
    model_id: str
    enabled: bool
    loaded: bool
    device: str
    notes: str | None = None


class ModelsHealthResponse(BaseModel):
    """Status of all local AI models."""

    models: list[ModelInfo] = Field(default_factory=list)
