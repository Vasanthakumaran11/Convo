"""WebSocket endpoint for live job progress updates."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.db.models import ProcessingJob
from app.db.session import SessionLocal
from app.schemas.job import JobProgressEvent
from app.services.job_manager import JobManager

ws_router = APIRouter(tags=["WebSocket"])


@ws_router.websocket("/ws/jobs/{job_id}")
async def job_progress_ws(websocket: WebSocket, job_id: str) -> None:
    """Stream real-time processing progress for a specific job."""
    job_manager: JobManager = websocket.app.state.job_manager
    await job_manager.subscribe(job_id, websocket)

    # Send current state immediately on connect
    db = SessionLocal()
    try:
        job = db.get(ProcessingJob, job_id)
        if job:
            await websocket.send_json(
                JobProgressEvent(
                    job_id=job.id,
                    status=job.status,
                    progress_percent=job.progress_percent,
                    current_stage=job.current_stage,
                    message=job.status_message,
                    error=job.error_message,
                ).model_dump()
            )
    finally:
        db.close()

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        job_manager.unsubscribe(job_id, websocket)
    except Exception:
        job_manager.unsubscribe(job_id, websocket)
