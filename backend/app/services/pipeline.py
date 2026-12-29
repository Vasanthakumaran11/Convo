"""Audio intelligence pipeline orchestrator (Phase 1 + Phase 2)."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models import (
    AnalysisReport,
    AudioEvent,
    AudioFile,
    ProcessingJob,
    Speaker,
    TranscriptSegment,
)
from app.services.audio_preprocessing import AudioPreprocessingService
from app.services.diarization import (
    DiarizationService,
    align_segments_with_speakers,
    build_speaker_segments,
)
from app.services.sound_events import SoundEventService
from app.services.speech_separation import SpeechSeparationService
from app.services.transcription import TranscriptionService
from app.storage.base import StorageBackend

logger = get_logger(__name__)

ProgressCallback = Callable[[str, float, str, str], None]


class Phase1Pipeline:
    """Executes Preprocessing -> Transcription -> Diarization -> Phase 3 Separation & Sound Events -> Report."""

    def __init__(
        self,
        storage: StorageBackend,
        preprocessing: AudioPreprocessingService | None = None,
        transcription: TranscriptionService | None = None,
        diarization: DiarizationService | None = None,
        separation: SpeechSeparationService | None = None,
        sound_events: SoundEventService | None = None,
    ) -> None:
        self.storage = storage
        self.preprocessing = preprocessing or AudioPreprocessingService()
        self.transcription = transcription or TranscriptionService()
        self.diarization = diarization or DiarizationService()
        self.separation = separation or SpeechSeparationService(transcription=self.transcription)
        self.sound_events = sound_events or SoundEventService()

    def run(
        self,
        db: Session,
        job: ProcessingJob,
        audio: AudioFile,
        on_progress: ProgressCallback | None = None,
    ) -> None:
        """Run all enabled pipeline stages inside background worker thread."""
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
            28.0,
            "transcription",
            "Running local speech recognition (Whisper Large V3 Turbo)...",
        )
        t_stt = time.perf_counter()
        cfg = job.model_config_json or {}
        stt_result = self.transcription.transcribe(Path(norm_path), language=cfg.get("language"))
        metrics["transcription_seconds"] = round(time.perf_counter() - t_stt, 3)
        metrics["segment_count"] = len(stt_result.segments)

        # Stage 3: Speaker Diarization (pyannote.audio)
        report_progress(
            "diarizing",
            50.0,
            "diarization",
            "Identifying speakers (pyannote.audio)...",
        )
        t_dia = time.perf_counter()
        dia_result = self.diarization.diarize(
            Path(norm_path),
            enable_override=cfg.get("enable_diarization"),
            min_speakers=cfg.get("min_speakers"),
            max_speakers=cfg.get("max_speakers"),
        )
        metrics["diarization_seconds"] = round(time.perf_counter() - t_dia, 3)
        metrics["diarization_enabled"] = dia_result.enabled
        metrics["speaker_count"] = len(dia_result.speakers)

        # Clear any prior segments/events/speakers if re-running
        db.query(TranscriptSegment).filter(TranscriptSegment.job_id == job.id).delete()
        db.query(AudioEvent).filter(AudioEvent.job_id == job.id).delete()
        db.query(AnalysisReport).filter(AnalysisReport.job_id == job.id).delete()
        db.query(Speaker).filter(Speaker.audio_file_id == audio.id).delete()
        db.flush()

        speaker_id_map: dict[str, str] = {}
        for spk_stat in dia_result.speakers:
            spk_row = Speaker(
                audio_file_id=audio.id,
                speaker_label=spk_stat.speaker_label,
            )
            db.add(spk_row)
            db.flush()
            speaker_id_map[spk_stat.speaker_label] = spk_row.id

        if dia_result.turns and stt_result.words:
            aligned_segments = build_speaker_segments(
                words=stt_result.words,
                turns=dia_result.turns,
                language=stt_result.detected_language,
            )
            for seg in aligned_segments:
                db.add(
                    TranscriptSegment(
                        job_id=job.id,
                        speaker_id=speaker_id_map.get(seg.speaker_label),
                        segment_index=seg.segment_index,
                        start_time=seg.start_time,
                        end_time=seg.end_time,
                        text=seg.text,
                        language=seg.language,
                        confidence=seg.confidence,
                        is_overlapping=False,
                    )
                )
            metrics["segment_count"] = len(aligned_segments)
        else:
            segment_speaker_labels = align_segments_with_speakers(stt_result.segments, dia_result.turns)
            for seg in stt_result.segments:
                spk_label = segment_speaker_labels.get(seg.segment_index)
                db.add(
                    TranscriptSegment(
                        job_id=job.id,
                        speaker_id=speaker_id_map.get(spk_label) if spk_label else None,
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

        # Stage 4: Overlapping Speech Separation (SepFormer WSJ02Mix) & Speaker Matching
        report_progress(
            "separating",
            66.0,
            "overlap_separation",
            "Detecting & separating overlapping speech (SepFormer WSJ02Mix)...",
        )
        t_sep = time.perf_counter()
        sep_result = self.separation.process_overlaps(
            Path(norm_path),
            turns=dia_result.turns,
            language=cfg.get("language"),
            enable_override=cfg.get("enable_overlap_separation"),
        )
        metrics["overlap_separation_seconds"] = round(time.perf_counter() - t_sep, 3)
        metrics["overlap_regions_count"] = len(sep_result.overlap_regions)
        metrics["separated_segments_count"] = len(sep_result.separated_segments)

        # Stage 5: Environmental Sound Classification (PANNs CNN14)
        report_progress(
            "classifying_sounds",
            80.0,
            "sound_events",
            "Classifying environmental & non-speech sounds (PANNs CNN14)...",
        )
        t_snd = time.perf_counter()
        sound_result = self.sound_events.detect_events(
            Path(norm_path),
            enable_override=cfg.get("enable_sound_events"),
        )
        metrics["sound_events_seconds"] = round(time.perf_counter() - t_snd, 3)
        metrics["sound_events_count"] = len(sound_result.events)

        for ev in sound_result.events:
            db.add(
                AudioEvent(
                    job_id=job.id,
                    category=ev.category,
                    label=ev.label,
                    start_time=ev.start_time,
                    end_time=ev.end_time,
                    confidence=ev.confidence,
                    source_type=ev.source_type,
                    description=ev.description,
                )
            )
        db.commit()

        # Stage 6: Build & persist structured report
        report_progress("finalizing", 92.0, "report_generation", "Building structured analysis report...")
        metrics["total_seconds"] = round(time.perf_counter() - t0, 3)

        word_count = len(stt_result.full_transcript.split())
        speaker_count = len(dia_result.speakers)
        duration_str = f"{audio.duration_seconds:.1f}s" if audio.duration_seconds else "unknown duration"
        summary_parts = [
            f"Transcribed {word_count} words across {len(stt_result.segments)} segments "
            f"({duration_str}, language: {stt_result.detected_language or 'unknown'})"
        ]
        if speaker_count > 0:
            summary_parts.append(f"with {speaker_count} identified speakers")
        if sep_result.overlap_regions:
            summary_parts.append(f"{len(sep_result.overlap_regions)} overlap region(s)")
        if sound_result.events:
            summary_parts.append(f"{len(sound_result.events)} environmental sound event(s)")
        summary_text = ", ".join(summary_parts) + "."

        report = AnalysisReport(
            job_id=job.id,
            detected_language=stt_result.detected_language,
            language_probability=stt_result.language_probability,
            full_transcript=stt_result.full_transcript,
            audio_description=summary_text,
            summary=summary_text,
            acoustic_environment=None,
            verified_detections_json={
                "speech_segments_count": len(stt_result.segments),
                "detected_language": stt_result.detected_language,
                "language_probability": stt_result.language_probability,
                "speakers_diarized": dia_result.enabled and len(dia_result.speakers) > 0,
                "speaker_count": len(dia_result.speakers),
                "diarization_error_note": dia_result.error_note,
                "speaker_stats": [
                    {
                        "speaker_label": s.speaker_label,
                        "total_duration_seconds": s.total_duration_seconds,
                        "segment_count": s.segment_count,
                        "percentage": s.percentage,
                    }
                    for s in dia_result.speakers
                ],
                "speaker_turns": [
                    {
                        "speaker_label": t.speaker_label,
                        "start_time": t.start_time,
                        "end_time": t.end_time,
                    }
                    for t in dia_result.turns
                ],
                "overlap_regions": [
                    {
                        "start_time": reg.start_time,
                        "end_time": reg.end_time,
                        "duration": reg.duration,
                        "speaker_labels": reg.speaker_labels,
                        "status": reg.status,
                        "reason": reg.reason,
                    }
                    for reg in sep_result.overlap_regions
                ],
                "separated_segments": [
                    {
                        "overlap_index": sseg.overlap_index,
                        "stream_name": sseg.stream_name,
                        "start_time": sseg.start_time,
                        "end_time": sseg.end_time,
                        "text": sseg.text,
                        "language": sseg.language,
                        "confidence": sseg.confidence,
                        "matched_speaker_label": sseg.matched_speaker_label,
                        "match_status": sseg.match_status,
                        "match_confidence": sseg.match_confidence,
                        "source_type": sseg.source_type,
                    }
                    for sseg in sep_result.separated_segments
                ],
                "sound_events_count": len(sound_result.events),
                "note": "Speech segments, pyannote speaker turns, SepFormer separated streams, and PANNs CNN14 sound events are verified model detections.",
            },
            inferred_interpretations_json={},
            processing_metrics_json=metrics,
        )
        db.add(report)

        job.completed_at = datetime.now(UTC)
        report_progress("completed", 100.0, "completed", "Analysis complete.")
        logger.info("Job %s completed in %.2fs.", job.id, metrics["total_seconds"])
