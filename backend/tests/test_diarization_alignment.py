"""Unit and integration tests for Phase 2 CAM++ diarization and alignment."""

import io
from pathlib import Path

import numpy as np

from app.db.models import AudioFile, ProcessingJob
from app.services.audio_understanding import AudioUnderstandingResult
from app.services.diarization import (
    DiarizationResult,
    DiarizationService,
    SpeakerStats,
    SpeakerTurn,
    align_segments_with_speakers,
)
from app.services.pipeline import Phase1Pipeline
from app.services.report_service import ReportService
from app.services.transcription import TranscribedSegment, TranscriptionResult
from tests.conftest import make_wav_bytes


def test_align_segments_with_speakers():
    turns = [
        SpeakerTurn(speaker_label="Speaker_1", start_time=0.0, end_time=4.0),
        SpeakerTurn(speaker_label="Speaker_2", start_time=4.2, end_time=8.5),
    ]
    segments = [
        TranscribedSegment(0, 0.2, 3.8, "Hello everyone.", "en", 0.9),
        TranscribedSegment(1, 4.3, 8.0, "Thanks for joining.", "en", 0.92),
        TranscribedSegment(2, 8.6, 9.0, "Sure.", "en", 0.85),  # nearest fallback -> Speaker_2
    ]
    mapping = align_segments_with_speakers(segments, turns)
    assert mapping == {0: "Speaker_1", 1: "Speaker_2", 2: "Speaker_2"}


def test_cluster_and_merge_separates_orthogonal_embeddings():
    emb1 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    emb2 = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    # emb2 appears first (0.5s), emb1 speaks longer (2.25s) -> emb1 becomes Speaker 1
    windows = [(0.0, 0.5), (1.0, 2.5), (1.75, 3.25)]
    turns = DiarizationService._cluster_and_merge(
        windows=windows,
        emb_matrix=np.vstack([emb2, emb1, emb1]),
        threshold=0.5,
    )
    assert len(turns) == 2
    assert turns[0].speaker_label == "Speaker 2"
    assert turns[1].speaker_label == "Speaker 1"
    assert turns[1].start_time == 1.0 and turns[1].end_time == 3.25


def test_pipeline_with_mocked_diarization_and_speaker_rename(test_db_session, tmp_storage, client):
    class _MockSTT:
        def transcribe(self, wav_path: Path, language: str | None = None) -> TranscriptionResult:
            return TranscriptionResult(
                detected_language="en",
                language_probability=0.99,
                full_transcript="Hi. Hello.",
                segments=[
                    TranscribedSegment(0, 0.0, 1.0, "Hi.", "en", 0.95),
                    TranscribedSegment(1, 1.2, 2.2, "Hello.", "en", 0.94),
                ],
            )

    class _MockDia:
        def diarize(self, wav_path: Path, **_kwargs) -> DiarizationResult:
            return DiarizationResult(
                enabled=True,
                turns=[
                    SpeakerTurn("Speaker_1", 0.0, 1.0),
                    SpeakerTurn("Speaker_2", 1.2, 2.2),
                ],
                speakers=[
                    SpeakerStats("Speaker_1", 1.0, 1, 50.0),
                    SpeakerStats("Speaker_2", 1.0, 1, 50.0),
                ],
            )

    class _MockUnderstand:
        def analyze(self, wav_path: Path, transcript_text: str, enable_override=None):
            return AudioUnderstandingResult(
                enabled=False,
                audio_description="Disabled",
                summary="Summary",
                acoustic_environment="N/A",
            )

    wav_bytes = make_wav_bytes(duration_sec=2.5)
    key = tmp_storage.save_file(io.BytesIO(wav_bytes), "raw/dia_test.wav")
    audio = AudioFile(
        id="audio-dia-1",
        original_filename="dia_test.wav",
        stored_path=key,
        mime_type="audio/wav",
        file_size_bytes=len(wav_bytes),
        format="wav",
        source_type="upload",
    )
    job = ProcessingJob(id="job-dia-1", audio_file_id="audio-dia-1", status="queued")
    test_db_session.add(audio)
    test_db_session.add(job)
    test_db_session.commit()

    Phase1Pipeline(
        storage=tmp_storage,
        transcription=_MockSTT(),
        diarization=_MockDia(),
        understanding=_MockUnderstand(),
    ).run(db=test_db_session, job=job, audio=audio)

    test_db_session.refresh(job)
    report_resp = ReportService().build_report_response(job=job, audio=audio, report=job.report)
    assert len(report_resp.speakers) == 2
    assert report_resp.segments[0].speaker_label == "Speaker_1"
    assert report_resp.segments[1].speaker_label == "Speaker_2"

    # Verify speaker rename endpoint
    spk_id = report_resp.speakers[0].id
    patch_resp = client.patch(
        f"/api/v1/reports/by-job/{job.id}/speakers/{spk_id}",
        json={"display_name": "Alice"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["data"]["display_name"] == "Alice"
