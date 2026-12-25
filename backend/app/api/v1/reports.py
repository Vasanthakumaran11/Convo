"""Analysis report retrieval and export endpoints."""

from fastapi import APIRouter, Depends, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_storage_backend
from app.core.exceptions import NotFoundError, ValidationError
from app.db.models import ProcessingJob, Speaker
from app.db.session import get_db
from app.schemas.common import APIResponse
from app.schemas.report import (
    AnalysisReportResponse,
    AudioQuestionRequest,
    AudioQuestionResponse,
    SpeakerRenameRequest,
    SpeakerSummaryResponse,
)
from app.services.audio_understanding import AudioUnderstandingService
from app.services.report_service import ReportService
from app.storage.base import StorageBackend

router = APIRouter(prefix="/reports", tags=["Reports"])


def _load_report_or_404(job_id: str, db: Session) -> AnalysisReportResponse:
    job = db.get(ProcessingJob, job_id)
    if not job:
        raise NotFoundError("ProcessingJob", job_id)
    if not job.report:
        raise NotFoundError("AnalysisReport", job_id)
    return ReportService().build_report_response(job=job, audio=job.audio_file, report=job.report)


@router.get("/by-job/{job_id}", response_model=APIResponse[AnalysisReportResponse])
def get_report_by_job(
    job_id: str, db: Session = Depends(get_db)
) -> APIResponse[AnalysisReportResponse]:
    """Return full structured report, transcript segments, events, and unified timeline."""
    return APIResponse(data=_load_report_or_404(job_id, db))


@router.get("/by-job/{job_id}/export")
def export_report(
    job_id: str,
    format: str = Query(default="json", pattern="^(json|txt|srt|md)$"),
    db: Session = Depends(get_db),
) -> Response:
    """Download report as JSON, TXT, SRT subtitles, or Markdown."""
    if format not in {"json", "txt", "srt", "md"}:
        raise ValidationError("Export format must be one of: json, txt, srt, md.")
    report_resp = _load_report_or_404(job_id, db)
    content, media_type, filename = ReportService().export_report(report_resp, format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/by-job/{job_id}/ask", response_model=APIResponse[AudioQuestionResponse])
async def ask_eureka_about_audio(
    job_id: str,
    payload: AudioQuestionRequest,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage_backend),
) -> APIResponse[AudioQuestionResponse]:
    """Ask Eureka-Audio-Instruct a question about the analyzed audio recording."""
    job = db.get(ProcessingJob, job_id)
    if not job or not job.report:
        raise NotFoundError("AnalysisReport", job_id)

    audio = job.audio_file
    target_key = audio.preprocessed_path or audio.stored_path
    wav_path = storage.get_local_path(target_key)
    transcript_text = job.report.full_transcript or ""

    answer = await run_in_threadpool(
        AudioUnderstandingService().answer_question,
        wav_path,
        transcript_text,
        payload.question,
    )
    return APIResponse(
        data=AudioQuestionResponse(
            question=payload.question,
            answer=answer or "I could not determine an answer from this audio.",
        )
    )


@router.patch(
    "/by-job/{job_id}/speakers/{speaker_id}",
    response_model=APIResponse[SpeakerSummaryResponse],
)
def rename_speaker(
    job_id: str,
    speaker_id: str,
    payload: SpeakerRenameRequest,
    db: Session = Depends(get_db),
) -> APIResponse[SpeakerSummaryResponse]:
    """Assign a custom display name to a diarized speaker."""
    job = db.get(ProcessingJob, job_id)
    if not job:
        raise NotFoundError("ProcessingJob", job_id)
    speaker = db.get(Speaker, speaker_id)
    if not speaker or speaker.audio_file_id != job.audio_file_id:
        raise NotFoundError("Speaker", speaker_id)

    speaker.display_name = payload.display_name.strip()
    db.commit()
    db.refresh(speaker)

    return APIResponse(
        data=SpeakerSummaryResponse(
            id=speaker.id,
            speaker_label=speaker.speaker_label,
            display_name=speaker.display_name,
        ),
        message="Speaker updated.",
    )
