"""Health-check and model status endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.common import APIResponse, HealthStatus, ModelsHealthResponse
from app.services.audio_preprocessing import is_ffmpeg_available
from app.services.model_manager import get_model_manager

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=APIResponse[HealthStatus])
def check_health(db: Session = Depends(get_db)) -> APIResponse[HealthStatus]:
    """Return API, database, FFmpeg, and GPU/hardware health status."""
    settings = get_settings()
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    mm = get_model_manager()
    hw = mm.get_hardware_info()

    return APIResponse(
        data=HealthStatus(
            status="ok" if db_ok else "degraded",
            app_name=settings.app_name,
            database_ok=db_ok,
            ffmpeg_available=is_ffmpeg_available(),
            device=hw.device,
            cuda_available=hw.cuda_available,
            gpu_name=hw.gpu_name,
            vram_total_mb=hw.vram_total_mb,
            low_vram_mode=settings.low_vram_mode,
        )
    )


@router.get("/models", response_model=APIResponse[ModelsHealthResponse])
def check_models() -> APIResponse[ModelsHealthResponse]:
    """Return configuration and load status of local AI models."""
    mm = get_model_manager()
    return APIResponse(data=ModelsHealthResponse(models=mm.get_models_status()))
