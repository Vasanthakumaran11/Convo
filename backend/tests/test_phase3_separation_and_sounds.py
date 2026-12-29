"""Unit & pipeline integration tests for Phase 3 overlap separation and PANNs sound events."""

import io
from pathlib import Path

import numpy as np

from app.db.models import AudioFile, ProcessingJob
from app.services.diarization import (
    DiarizationResult,
    SpeakerStats,
    SpeakerTurn,
)
from app.services.pipeline import Phase1Pipeline
from app.services.report_service import ReportService
from app.services.sound_events import (
    DetectedSoundEvent,
    SoundEventResult,
    map_audioset_category,
    merge_frame_predictions,
)
from app.services.speech_separation import (
    OverlapRegion,
    OverlapSeparationResult,
    SeparatedTranscriptItem,
    find_overlap_regions,
)
from app.services.transcription import TranscribedSegment, TranscriptionResult
from tests.conftest import make_wav_bytes


def test_find_overlap_regions_gating_and_three_speakers():
    turns = [
        SpeakerTurn("Speaker 1", 0.0, 3.0),
        SpeakerTurn("Speaker 2", 1.0, 1.25),   # 0.25s -> too_short (< 0.4s)
        SpeakerTurn("Speaker 2", 2.0, 4.0),    # 2.0-3.0 -> eligible (1.0s, 2 speakers)
        SpeakerTurn("Speaker 3", 2.5, 3.2),    # 2.5-3.0 -> 3 speakers -> unsupported
    ]
    regions = find_overlap_regions(turns, min_overlap_sec=0.4)
    assert len(regions) == 4

    assert regions[0].status == "too_short"
    assert regions[0].speaker_labels == ["Speaker 1", "Speaker 2"]

    assert regions[1].status == "eligible"
    assert regions[1].speaker_labels == ["Speaker 1", "Speaker 2"]
    assert regions[1].start_time == 2.0 and regions[1].end_time == 2.5

    assert regions[2].status == "unsupported"
    assert len(regions[2].speaker_labels) == 3

    assert regions[3].status == "too_short"
    assert regions[3].speaker_labels == ["Speaker 2", "Speaker 3"]


def test_merge_frame_predictions_excludes_speech_and_merges_intervals():
    labels = ["Speech", "Knock", "Applause"]
    probs = np.zeros((300, 3), dtype=np.float32)  # 3.0s at 10ms/frame
    probs[10:250, 0] = 0.90  # Speech should be excluded
    probs[50:95, 1] = 0.72   # Knock ~0.45s
    probs[110:155, 1] = 0.68 # Knock ~0.45s, 0.15s gap -> merged into 1 Knock event
    probs[200:210, 2] = 0.60 # Applause ~0.10s -> dropped (< 0.30s min_duration)

    events = merge_frame_predictions(
        frame_probs=probs,
        labels=labels,
        frame_duration_sec=0.01,
        threshold=0.25,
        min_duration_sec=0.3,
        merge_gap_sec=0.5,
        smooth_window_frames=5,
    )
    assert len(events) == 1
    assert events[0].label == "Knock"
    assert events[0].category == "Door & Entry"
    assert events[0].start_time < 0.6
    assert events[0].end_time > 1.4


def test_map_audioset_category_hierarchy():
    assert map_audioset_category("Door") == "Door & Entry"
    assert map_audioset_category("Footsteps") == "Footsteps & Movement"
    assert map_audioset_category("Siren") == "Alerts & Signals"
    assert map_audioset_category("Vehicle") == "Vehicles & Transport"


def test_pipeline_preserves_original_transcript_with_phase3_outputs(test_db_session, tmp_storage):
    class _MockSTT:
        def transcribe(self, wav_path: Path, language: str | None = None) -> TranscriptionResult:
            return TranscriptionResult(
                detected_language="en",
                language_probability=0.97,
                full_transcript="Original mixed transcript.",
                segments=[TranscribedSegment(0, 0.0, 2.5, "Original mixed transcript.", "en", 0.91)],
            )

    class _MockDia:
        def diarize(self, wav_path: Path, **_kwargs) -> DiarizationResult:
            return DiarizationResult(
                enabled=True,
                turns=[
                    SpeakerTurn("Speaker 1", 0.0, 2.0),
                    SpeakerTurn("Speaker 2", 1.0, 2.5),
                ],
                speakers=[
                    SpeakerStats("Speaker 1", 2.0, 1, 57.1),
                    SpeakerStats("Speaker 2", 1.5, 1, 42.9),
                ],
            )

    class _MockSep:
        def process_overlaps(self, wav_path: Path, turns, language=None, enable_override=None):
            return OverlapSeparationResult(
                enabled=True,
                overlap_regions=[
                    OverlapRegion(1.0, 2.0, 1.0, ["Speaker 1", "Speaker 2"], "eligible", "2-speaker overlap")
                ],
                separated_segments=[
                    SeparatedTranscriptItem(
                        overlap_index=0,
                        stream_name="Stream A",
                        start_time=1.0,
                        end_time=2.0,
                        text="First speaker overlap line.",
                        language="en",
                        confidence=0.89,
                        matched_speaker_label="Speaker 1",
                        match_status="matched",
                        match_confidence=0.78,
                    ),
                    SeparatedTranscriptItem(
                        overlap_index=0,
                        stream_name="Stream B",
                        start_time=1.0,
                        end_time=2.0,
                        text="Second speaker overlap line.",
                        language="en",
                        confidence=0.86,
                        matched_speaker_label=None,
                        match_status="uncertain",
                        match_confidence=0.29,
                    ),
                ],
            )

    class _MockSound:
        def detect_events(self, audio_path: Path, enable_override=None):
            return SoundEventResult(
                enabled=True,
                events=[
                    DetectedSoundEvent(
                        category="Door & Entry",
                        label="Knock",
                        start_time=2.1,
                        end_time=2.6,
                        confidence=0.84,
                        description="Door & Entry: Knock (84% confidence)",
                    )
                ],
            )

    wav_bytes = make_wav_bytes(duration_sec=2.8)
    key = tmp_storage.save_file(io.BytesIO(wav_bytes), "raw/phase3_test.wav")
    audio = AudioFile(
        id="audio-p3-1",
        original_filename="phase3_test.wav",
        stored_path=key,
        mime_type="audio/wav",
        file_size_bytes=len(wav_bytes),
        format="wav",
        source_type="upload",
    )
    job = ProcessingJob(id="job-p3-1", audio_file_id="audio-p3-1", status="queued")
    test_db_session.add(audio)
    test_db_session.add(job)
    test_db_session.commit()

    Phase1Pipeline(
        storage=tmp_storage,
        transcription=_MockSTT(),
        diarization=_MockDia(),
        separation=_MockSep(),
        sound_events=_MockSound(),
    ).run(db=test_db_session, job=job, audio=audio)

    test_db_session.refresh(job)
    assert job.status == "completed"
    # Original transcript is preserved intact
    assert len(job.segments) == 1
    assert job.segments[0].text == "Original mixed transcript."
    assert len(job.events) == 1

    resp = ReportService().build_report_response(job=job, audio=audio, report=job.report)
    assert len(resp.overlap_regions) == 1
    assert len(resp.separated_segments) == 2
    assert resp.separated_segments[1].match_status == "uncertain"
    entry_types = {e.entry_type for e in resp.timeline}
    assert {"speech", "separated_speech", "audio_event"}.issubset(entry_types)
