"""Processing job creation and status endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_job_manager
from app.core.exceptions import NotFoundError
from app.db.models import AudioFile, ProcessingJob
from app.db.session import get_db
from app.schemas.common import APIResponse
from app.schemas.job import JobCreateRequest, ProcessingJobResponse
from app.services.job_manager import JobManager

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post("", response_model=APIResponse[ProcessingJobResponse], status_code=status.HTTP_202_ACCEPTED)
def create_job(
    payload: JobCreateRequest,
    db: Session = Depends(get_db),
    job_manager: JobManager = Depends(get_job_manager),
) -> APIResponse[ProcessingJobResponse]:
    """Create and enqueue an asynchronous Phase 1 audio analysis job."""
    audio = db.get(AudioFile, payload.audio_file_id)
    if not audio:
        raise NotFoundError("AudioFile", payload.audio_file_id)

    job = ProcessingJob(
        audio_file_id=audio.id,
        status="queued",
        progress_percent=0.0,
        current_stage="queued",
        status_message="Job queued for processing.",
        model_config_json={
            "language": payload.language,
            "enable_diarization": payload.enable_diarization,
            "enable_overlap_separation": payload.enable_overlap_separation,
            "enable_sound_events": payload.enable_sound_events,
            "min_speakers": payload.min_speakers,
            "max_speakers": payload.max_speakers,
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    job_manager.enqueue_job(job.id)
    return APIResponse(
        data=ProcessingJobResponse.model_validate(job),
        message="Processing job queued.",
    )


@router.get("/{job_id}", response_model=APIResponse[ProcessingJobResponse])
def get_job(job_id: str, db: Session = Depends(get_db)) -> APIResponse[ProcessingJobResponse]:
    """Retrieve current status and progress for a processing job."""
    job = db.get(ProcessingJob, job_id)
    if not job:
        raise NotFoundError("ProcessingJob", job_id)
    return APIResponse(data=ProcessingJobResponse.model_validate(job))


@router.get("", response_model=APIResponse[list[ProcessingJobResponse]])
def list_jobs(db: Session = Depends(get_db)) -> APIResponse[list[ProcessingJobResponse]]:
    """List recent processing jobs."""
    jobs = db.scalars(select(ProcessingJob).order_by(ProcessingJob.created_at.desc()).limit(50)).all()
    return APIResponse(data=[ProcessingJobResponse.model_validate(j) for j in jobs])


@router.post("/{job_id}/cancel", response_model=APIResponse[ProcessingJobResponse])
def cancel_job(
    job_id: str,
    db: Session = Depends(get_db),
    job_manager: JobManager = Depends(get_job_manager),
) -> APIResponse[ProcessingJobResponse]:
    """Abort a queued or in-progress processing job."""
    job = db.get(ProcessingJob, job_id)
    if not job:
        raise NotFoundError("ProcessingJob", job_id)

    if job.status not in ("completed", "failed", "cancelled"):
        job.status = "cancelled"
        job.current_stage = "cancelled"
        job.status_message = "Aborted by user."
        db.commit()
        db.refresh(job)
        job_manager.cancel_job(job_id)

    return APIResponse(
        data=ProcessingJobResponse.model_validate(job),
        message="Job aborted.",
    )
