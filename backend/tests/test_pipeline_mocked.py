"""End-to-end Phase 1 pipeline test using mocked local AI model outputs."""

import io
from pathlib import Path

from app.db.models import AudioFile, ProcessingJob
from app.services.audio_understanding import AudioUnderstandingResult, InterpretedAudioEvent
from app.services.diarization import DiarizationResult
from app.services.pipeline import Phase1Pipeline
from app.services.report_service import ReportService
from app.services.transcription import TranscribedSegment, TranscriptionResult
from tests.conftest import make_wav_bytes


class _MockTranscriptionService:
    def transcribe(self, wav_path: Path, language: str | None = None) -> TranscriptionResult:
        assert wav_path.is_file()
        return TranscriptionResult(
            detected_language=language or "en",
            language_probability=0.98,
            full_transcript="Hello team, let's begin the review.",
            segments=[
                TranscribedSegment(
                    segment_index=0,
                    start_time=0.0,
                    end_time=2.5,
                    text="Hello team, let's begin the review.",
                    language=language or "en",
                    confidence=0.95,
                )
            ],
        )


class _MockUnderstandingService:
    def analyze(self, wav_path: Path, transcript_text: str, enable_override=None):
        assert wav_path.is_file()
        return AudioUnderstandingResult(
            enabled=True,
            audio_description="[0.0s - 2.5s] Quiet indoor room with clear speech.",
            summary="Short indoor speech clip.",
            acoustic_environment="Quiet indoor room",
            events=[
                InterpretedAudioEvent(
                    category="contextual_observation",
                    label="Audio Window 0s-2s",
                    start_time=0.0,
                    end_time=2.5,
                    description="Quiet indoor room with clear speech.",
                )
            ],
        )


class _MockDiarizationService:
    def diarize(self, wav_path: Path, **_kwargs) -> DiarizationResult:
        return DiarizationResult(enabled=False)


def test_phase1_pipeline_and_report_export(test_db_session, tmp_storage):
    wav_bytes = make_wav_bytes(duration_sec=1.0)
    stored_key = tmp_storage.save_file(io.BytesIO(wav_bytes), "raw/test_pipe.wav")

    audio = AudioFile(
        id="audio-1",
        original_filename="test_pipe.wav",
        stored_path=stored_key,
        mime_type="audio/wav",
        file_size_bytes=len(wav_bytes),
        format="wav",
        source_type="upload",
    )
    job = ProcessingJob(id="job-1", audio_file_id="audio-1", status="queued")
    test_db_session.add(audio)
    test_db_session.add(job)
    test_db_session.commit()

    pipeline = Phase1Pipeline(
        storage=tmp_storage,
        transcription=_MockTranscriptionService(),
        diarization=_MockDiarizationService(),
        understanding=_MockUnderstandingService(),
    )
    pipeline.run(db=test_db_session, job=job, audio=audio)

    test_db_session.refresh(job)
    assert job.status == "completed"
    assert job.progress_percent == 100.0
    assert job.report is not None
    assert job.report.detected_language == "en"
    assert len(job.segments) == 1
    assert len(job.events) == 1

    report_svc = ReportService()
    resp = report_svc.build_report_response(job=job, audio=audio, report=job.report)
    assert len(resp.timeline) == 2
    srt_text, _, srt_name = report_svc.export_report(resp, "srt")
    assert srt_name == "test_pipe.srt"
    assert "Hello team, let's begin the review." in srt_text
