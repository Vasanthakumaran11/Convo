"""Unit and integration tests for Phase 2 pyannote diarization and alignment."""

import io
from pathlib import Path

from app.db.models import AudioFile, ProcessingJob
from app.services.audio_understanding import AudioUnderstandingResult
from app.services.diarization import (
    DiarizationResult,
    DiarizationService,
    SpeakerStats,
    SpeakerTurn,
    align_segments_with_speakers,
    build_speaker_segments,
)
from app.services.pipeline import Phase1Pipeline
from app.services.report_service import ReportService
from app.services.transcription import TranscribedSegment, TranscriptionResult, WordItem
from tests.conftest import make_wav_bytes


def test_align_segments_with_speakers():
    turns = [
        SpeakerTurn(speaker_label="Speaker 1", start_time=0.0, end_time=4.0),
        SpeakerTurn(speaker_label="Speaker 2", start_time=4.2, end_time=8.5),
    ]
    segments = [
        TranscribedSegment(0, 0.2, 3.8, "Hello everyone.", "en", 0.9),
        TranscribedSegment(1, 4.3, 8.0, "Thanks for joining.", "en", 0.92),
        TranscribedSegment(2, 8.6, 9.0, "Sure.", "en", 0.85),
    ]
    mapping = align_segments_with_speakers(segments, turns)
    assert mapping == {0: "Speaker 1", 1: "Speaker 2", 2: "Speaker 2"}


def test_normalize_and_merge_turns_sorts_by_speaking_duration():
    raw_turns = [
        (0.0, 0.5, "SPEAKER_01"),
        (1.0, 2.5, "SPEAKER_00"),
        (2.6, 3.6, "SPEAKER_00"),
    ]
    turns = DiarizationService._normalize_and_merge_turns(raw_turns)
    assert len(turns) == 2
    assert turns[0].speaker_label == "Speaker 2"
    assert turns[1].speaker_label == "Speaker 1"
    assert turns[1].start_time == 1.0 and turns[1].end_time == 3.6


def test_build_speaker_segments_splits_immediately_on_speaker_change():
    turns = [
        SpeakerTurn(speaker_label="Speaker 1", start_time=0.0, end_time=2.5),
        SpeakerTurn(speaker_label="Speaker 2", start_time=2.6, end_time=4.8),
        SpeakerTurn(speaker_label="Speaker 1", start_time=5.0, end_time=7.0),
    ]
    words = [
        WordItem(0.2, 0.7, " Good", 0.90),
        WordItem(0.8, 1.4, " morning.", 0.94),
        WordItem(2.7, 3.3, " Ready", 0.88),
        WordItem(3.4, 4.1, " now.", 0.92),
        WordItem(5.1, 5.8, " Great!", 0.95),
    ]

    segments = build_speaker_segments(words=words, turns=turns, language="en")
    assert len(segments) == 3
    assert (segments[0].speaker_label, segments[0].text) == ("Speaker 1", "Good morning.")
    assert (segments[1].speaker_label, segments[1].text) == ("Speaker 2", "Ready now.")
    assert (segments[2].speaker_label, segments[2].text) == ("Speaker 1", "Great!")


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
                    SpeakerTurn("Speaker 1", 0.0, 1.0),
                    SpeakerTurn("Speaker 2", 1.2, 2.2),
                ],
                speakers=[
                    SpeakerStats("Speaker 1", 1.0, 1, 50.0),
                    SpeakerStats("Speaker 2", 1.0, 1, 50.0),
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
    assert report_resp.segments[0].speaker_label == "Speaker 1"
    assert report_resp.segments[1].speaker_label == "Speaker 2"

    spk_id = report_resp.speakers[0].id
    patch_resp = client.patch(
        f"/api/v1/reports/by-job/{job.id}/speakers/{spk_id}",
        json={"display_name": "Alice"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["data"]["display_name"] == "Alice"
