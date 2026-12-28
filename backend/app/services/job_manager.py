"""Asynchronous background job queue and WebSocket progress broadcaster."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from fastapi import WebSocket

from app.core.logging import get_logger
from app.db.models import AudioFile, ProcessingJob
from app.db.session import SessionLocal
from app.schemas.job import JobProgressEvent
from app.services.pipeline import Phase1Pipeline
from app.storage.base import StorageBackend

logger = get_logger(__name__)


class JobManager:
    """Executes AI pipelines in a worker thread and pushes live updates over WebSockets."""

    def __init__(self, storage: StorageBackend, max_workers: int = 1) -> None:
        self.storage = storage
        # Single worker prevents concurrent GPU OOM on local hardware
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="convo-ai")
        self._subscribers: dict[str, set[WebSocket]] = defaultdict(set)
        self._cancelled_jobs: set[str] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def subscribe(self, job_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._subscribers[job_id].add(websocket)

    def unsubscribe(self, job_id: str, websocket: WebSocket) -> None:
        self._subscribers[job_id].discard(websocket)
        if not self._subscribers[job_id]:
            self._subscribers.pop(job_id, None)

    def _broadcast_sync(self, event: JobProgressEvent) -> None:
        if self._loop is None or self._loop.is_closed():
            return
        sockets = list(self._subscribers.get(event.job_id, set()))
        if not sockets:
            return
        payload = event.model_dump()

        async def _send_all() -> None:
            dead: list[WebSocket] = []
            for ws in sockets:
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self.unsubscribe(event.job_id, ws)

        asyncio.run_coroutine_threadsafe(_send_all(), self._loop)

    def enqueue_job(self, job_id: str) -> None:
        """Schedule a job on the background AI worker pool."""
        self._cancelled_jobs.discard(job_id)
        self._executor.submit(self._run_job_sync, job_id)

    def cancel_job(self, job_id: str) -> None:
        """Mark a queued or running job as cancelled and notify subscribers."""
        self._cancelled_jobs.add(job_id)
        self._broadcast_sync(
            JobProgressEvent(
                job_id=job_id,
                status="cancelled",
                progress_percent=0.0,
                current_stage="cancelled",
                message="Aborted by user.",
            )
        )

    def is_cancelled(self, job_id: str) -> bool:
        return job_id in self._cancelled_jobs

    def _run_job_sync(self, job_id: str) -> None:
        db = SessionLocal()
        try:
            job = db.get(ProcessingJob, job_id)
            if not job:
                logger.error("Job %s not found in worker.", job_id)
                return
            audio = db.get(AudioFile, job.audio_file_id)
            if not audio:
                job.status = "failed"
                job.error_message = "Associated audio file missing."
                db.commit()
                return

            pipeline = Phase1Pipeline(storage=self.storage)

            def on_progress(status: str, pct: float, stage: str, msg: str) -> None:
                if self.is_cancelled(job_id):
                    raise InterruptedError("Job cancelled by user.")
                self._broadcast_sync(
                    JobProgressEvent(
                        job_id=job_id,
                        status=status,
                        progress_percent=pct,
                        current_stage=stage,
                        message=msg,
                    )
                )

            if self.is_cancelled(job_id):
                raise InterruptedError("Job cancelled by user.")
            pipeline.run(db=db, job=job, audio=audio, on_progress=on_progress)
        except InterruptedError:
            logger.info("Job %s aborted by user.", job_id)
            db.rollback()
            job = db.get(ProcessingJob, job_id)
            if job:
                job.status = "cancelled"
                job.current_stage = "cancelled"
                job.status_message = "Aborted by user."
                db.commit()
        except Exception as exc:
            logger.exception("Job %s failed: %s", job_id, exc)
            db.rollback()
            job = db.get(ProcessingJob, job_id)
            if job:
                job.status = "failed"
                job.current_stage = "failed"
                job.error_message = str(exc)
                job.status_message = "Processing failed."
                db.commit()
            self._broadcast_sync(
                JobProgressEvent(
                    job_id=job_id,
                    status="failed",
                    progress_percent=0.0,
                    current_stage="failed",
                    message="Processing failed.",
                    error=str(exc),
                )
            )
        finally:
            db.close()

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False)
