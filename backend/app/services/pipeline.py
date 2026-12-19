"""Phase 1 audio intelligence pipeline orchestrator."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models import AnalysisReport, AudioEvent, AudioFile, ProcessingJob, TranscriptSegment
from app.services.audio_preprocessing import AudioPreprocessingService
from app.services.audio_understanding import AudioUnderstandingService
from app.services.transcription import TranscriptionService
from app.storage.base import StorageBackend

logger = get_logger(__name__)

ProgressCallback = Callable[[str, float, str, str], None]


class Phase1Pipeline:
    """Executes Preprocessing -> Transcription -> Audio Understanding -> Report persistence."""

    def __init__(
        self,
        storage: StorageBackend,
        preprocessing: AudioPreprocessingService | None = None,
        transcription: TranscriptionService | None = None,
        understanding: AudioUnderstandingService | None = None,
    ) -> None:
        self.storage = storage
        self.preprocessing = preprocessing or AudioPreprocessingService()
        self.transcription = transcription or TranscriptionService()
        self.understanding = understanding or AudioUnderstandingService()

    def run(
        self,
        db: Session,
        job: ProcessingJob,
        audio: AudioFile,
        on_progress: ProgressCallback | None = None,
    ) -> None:
        """Run all Phase 1 stages synchronously (invoked inside background worker thread)."""
        t0 = time.perf_counter()
        metrics: dict[str, float | str | int | bool] = {}

        def report_progress(status: str, pct: float, stage: str, msg: str) -> None:
            job.status = status
            job.progress_percent = pct
            job.current_stage = stage
            job.status_message = msg
            db.commit()
            if on_progress:
                on_progress(status, pct, stage, msg)

        job.started_at = datetime.now(UTC)
        report_progress("preprocessing", 10.0, "preprocessing", "Normalizing audio to 16kHz mono WAV...")

        raw_path = self.storage.get_local_path(audio.stored_path)
        norm_rel = f"preprocessed/{audio.id}_16k.wav"
        norm_path = self.storage.get_local_path(norm_rel)

        t_pre = time.perf_counter()
        self.preprocessing.normalize_to_wav(raw_path, norm_path)
        if audio.duration_seconds is None:
            meta = self.preprocessing.extract_metadata(norm_path)
            audio.duration_seconds = meta.duration_seconds
            audio.sample_rate = meta.sample_rate
            audio.channels = meta.channels
        audio.preprocessed_path = norm_rel
        db.commit()
        metrics["preprocessing_seconds"] = round(time.perf_counter() - t_pre, 3)

        # Stage 2: Speech Recognition (faster-whisper)
        report_progress(
            "transcribing",
            30.0,
            "transcription",
            "Running local speech recognition (Whisper Large V3 Turbo)...",
        )
        t_stt = time.perf_counter()
        language_override = (job.model_config_json or {}).get("language")
        stt_result = self.transcription.transcribe(Path(norm_path), language=language_override)
        metrics["transcription_seconds"] = round(time.perf_counter() - t_stt, 3)
        metrics["segment_count"] = len(stt_result.segments)

        # Clear any prior segments/events if re-running
        db.query(TranscriptSegment).filter(TranscriptSegment.job_id == job.id).delete()
        db.query(AudioEvent).filter(AudioEvent.job_id == job.id).delete()
        db.query(AnalysisReport).filter(AnalysisReport.job_id == job.id).delete()

        for seg in stt_result.segments:
            db.add(
                TranscriptSegment(
                    job_id=job.id,
                    segment_index=seg.segment_index,
                    start_time=seg.start_time,
                    end_time=seg.end_time,
                    text=seg.text,
                    language=seg.language,
                    confidence=seg.confidence,
                    is_overlapping=False,
                )
            )
        db.commit()

        # Stage 3: Holistic Audio Understanding (Eureka-Audio-Instruct)
        report_progress(
            "understanding",
            65.0,
            "audio_understanding",
            "Analyzing acoustic context and non-speech events (Eureka-Audio-Instruct)...",
        )
        t_eureka = time.perf_counter()
        enable_eureka = (job.model_config_json or {}).get("enable_audio_understanding")
        eureka_result = self.understanding.analyze(
            Path(norm_path),
            transcript_text=stt_result.full_transcript,
            enable_override=enable_eureka,
        )
        metrics["audio_understanding_seconds"] = round(time.perf_counter() - t_eureka, 3)
        metrics["audio_understanding_enabled"] = eureka_result.enabled

        for ev in eureka_result.events:
            db.add(
                AudioEvent(
                    job_id=job.id,
                    category=ev.category,
                    label=ev.label,
                    start_time=ev.start_time,
                    end_time=ev.end_time,
                    confidence=None,
                    source_type="model_interpretation",
                    description=ev.description,
                )
            )

        # Stage 4: Build & persist structured report
        report_progress("finalizing", 90.0, "report_generation", "Building structured analysis report...")
        metrics["total_seconds"] = round(time.perf_counter() - t0, 3)

        report = AnalysisReport(
            job_id=job.id,
            detected_language=stt_result.detected_language,
            language_probability=stt_result.language_probability,
            full_transcript=stt_result.full_transcript,
            audio_description=eureka_result.audio_description,
            summary=eureka_result.summary,
            acoustic_environment=eureka_result.acoustic_environment,
            verified_detections_json={
                "speech_segments_count": len(stt_result.segments),
                "detected_language": stt_result.detected_language,
                "language_probability": stt_result.language_probability,
                "speakers_diarized": False,
                "note": "Speech segments and timestamps are verified outputs from faster-whisper.",
            },
            inferred_interpretations_json={
                "model": "Eureka-Audio-Instruct" if eureka_result.enabled else "disabled",
                "acoustic_environment": eureka_result.acoustic_environment,
                "events_count": len(eureka_result.events),
                "error_note": eureka_result.error_note,
                "note": "Acoustic descriptions are model interpretations and not deterministic event classifications.",
            },
            processing_metrics_json=metrics,
        )
        db.add(report)

        job.completed_at = datetime.now(UTC)
        report_progress("completed", 100.0, "completed", "Analysis complete.")
        logger.info("Job %s completed in %.2fs.", job.id, metrics["total_seconds"])
