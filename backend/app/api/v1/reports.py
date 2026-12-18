"""Analysis report retrieval and export endpoints."""

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.db.models import ProcessingJob
from app.db.session import get_db
from app.schemas.common import APIResponse
from app.schemas.report import AnalysisReportResponse
from app.services.report_service import ReportService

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
