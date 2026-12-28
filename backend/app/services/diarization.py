"""Phase 2 Speaker Diarization powered by pyannote.audio."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.model_manager import ModelManager, get_model_manager
from app.services.transcription import TranscribedSegment, WordItem

logger = get_logger(__name__)

TARGET_SR = 16000


@dataclass
class SpeakerTurn:
    """Continuous speaking turn attributed to a single anonymous speaker."""

    speaker_label: str
    start_time: float
    end_time: float


@dataclass
class SpeakerStats:
    """Aggregated speaking statistics for a detected speaker."""

    speaker_label: str
    total_duration_seconds: float
    segment_count: int
    percentage: float


@dataclass
class DiarizationResult:
    """Complete Phase 2 speaker diarization output."""

    enabled: bool
    turns: list[SpeakerTurn] = field(default_factory=list)
    speakers: list[SpeakerStats] = field(default_factory=list)
    error_note: str | None = None


@dataclass
class SpeakerAlignedSegment:
    """Variable-length transcript segment strictly belonging to a single speaker."""

    segment_index: int
    start_time: float
    end_time: float
    text: str
    language: str
    confidence: float | None
    speaker_label: str


class DiarizationService:
    """Runs pyannote.audio speaker diarization and aligns turns with Whisper segments."""

    def __init__(
        self,
        model_manager: ModelManager | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model_manager = model_manager or get_model_manager()

    def diarize(
        self,
        wav_path: Path,
        enable_override: bool | None = None,
        min_speakers: int | None = None,
        max_speakers: int | None = None,
    ) -> DiarizationResult:
        """Identify speaker turns and compute sorted speaker statistics."""
        enabled = (
            enable_override if enable_override is not None else self.settings.enable_diarization
        )
        if not enabled:
            return DiarizationResult(enabled=False)

        try:
            audio, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
            if audio.ndim > 1:
                audio = np.mean(audio, axis=1, dtype=np.float32)
            if sr != TARGET_SR:
                import librosa

                audio = librosa.resample(audio, orig_sr=sr, target_sr=TARGET_SR)

            turns = self._diarize_pyannote(
                audio, min_speakers=min_speakers, max_speakers=max_speakers
            )
            stats = self._compute_speaker_stats(turns)
            logger.info(
                "pyannote diarization detected %d speakers across %d turns.",
                len(stats),
                len(turns),
            )
            return DiarizationResult(enabled=True, turns=turns, speakers=stats)
        except Exception as exc:
            logger.warning("Speaker diarization degraded gracefully: %s", exc)
            return DiarizationResult(enabled=True, error_note=str(exc))

    def _diarize_pyannote(
        self,
        audio: np.ndarray,
        min_speakers: int | None = None,
        max_speakers: int | None = None,
    ) -> list[SpeakerTurn]:
        """Run pyannote.audio diarization and sort speakers by speaking duration descending."""
        pipeline = self.model_manager.get_pyannote_pipeline()
        audio_input = {
            "waveform": torch.from_numpy(audio).unsqueeze(0).float(),
            "sample_rate": TARGET_SR,
        }
        kwargs: dict[str, int] = {}
        if min_speakers is not None:
            kwargs["min_speakers"] = min_speakers
        if max_speakers is not None:
            kwargs["max_speakers"] = max_speakers

        output = pipeline(audio_input, **kwargs)
        annotation = getattr(output, "speaker_diarization", output)

        raw_turns: list[tuple[float, float, str]] = []
        for turn, _, raw_spk in annotation.itertracks(yield_label=True):
            s_t = round(float(turn.start), 3)
            e_t = round(float(turn.end), 3)
            if e_t > s_t:
                raw_turns.append((s_t, e_t, raw_spk))

        return self._normalize_and_merge_turns(raw_turns)

    @staticmethod
    def _normalize_and_merge_turns(
        raw_turns: list[tuple[float, float, str]],
    ) -> list[SpeakerTurn]:
        """Sort raw speaker IDs by total speaking time descending and merge adjacent turns."""
        if not raw_turns:
            return []

        durations: dict[str, float] = defaultdict(float)
        first_seen: dict[str, float] = {}
        for s_t, e_t, raw_spk in raw_turns:
            durations[raw_spk] += e_t - s_t
            if raw_spk not in first_seen or s_t < first_seen[raw_spk]:
                first_seen[raw_spk] = s_t

        sorted_raw = sorted(
            durations.keys(),
            key=lambda spk: (-durations[spk], first_seen[spk]),
        )
        label_map = {raw: f"Speaker {idx}" for idx, raw in enumerate(sorted_raw, start=1)}

        merged: list[SpeakerTurn] = []
        for s_t, e_t, raw_spk in raw_turns:
            spk = label_map[raw_spk]
            if merged and merged[-1].speaker_label == spk and s_t <= merged[-1].end_time + 0.25:
                merged[-1].end_time = max(merged[-1].end_time, e_t)
            else:
                merged.append(SpeakerTurn(speaker_label=spk, start_time=s_t, end_time=e_t))
        return merged

    @staticmethod
    def _compute_speaker_stats(turns: list[SpeakerTurn]) -> list[SpeakerStats]:
        durations: dict[str, float] = defaultdict(float)
        counts: dict[str, int] = defaultdict(int)
        first_seen: dict[str, float] = {}
        for t in turns:
            durations[t.speaker_label] += max(0.0, t.end_time - t.start_time)
            counts[t.speaker_label] += 1
            if t.speaker_label not in first_seen or t.start_time < first_seen[t.speaker_label]:
                first_seen[t.speaker_label] = t.start_time

        total = sum(durations.values()) or 1.0
        ordered = sorted(
            durations.keys(),
            key=lambda spk: (-durations[spk], first_seen[spk]),
        )
        return [
            SpeakerStats(
                speaker_label=spk,
                total_duration_seconds=round(durations[spk], 2),
                segment_count=counts[spk],
                percentage=round((durations[spk] / total) * 100.0, 1),
            )
            for spk in ordered
        ]


def align_segments_with_speakers(
    segments: list[TranscribedSegment],
    turns: list[SpeakerTurn],
) -> dict[int, str]:
    """Map each Whisper segment_index to the speaker_label with maximum temporal overlap."""
    if not segments or not turns:
        return {}

    assignments: dict[int, str] = {}
    for seg in segments:
        best_label: str | None = None
        best_overlap = 0.0
        for turn in turns:
            overlap = min(seg.end_time, turn.end_time) - max(seg.start_time, turn.start_time)
            if overlap > best_overlap:
                best_overlap = overlap
                best_label = turn.speaker_label

        if best_label is None:
            seg_mid = (seg.start_time + seg.end_time) / 2.0
            nearest = min(
                turns,
                key=lambda t: min(abs(seg_mid - t.start_time), abs(seg_mid - t.end_time)),
            )
            best_label = nearest.speaker_label

        assignments[seg.segment_index] = best_label
    return assignments


def _find_speaker_for_interval(start_t: float, end_t: float, turns: list[SpeakerTurn]) -> str:
    """Return the speaker_label with maximum overlap for [start_t, end_t], or nearest turn."""
    best_label: str | None = None
    best_overlap = 0.0
    for turn in turns:
        overlap = min(end_t, turn.end_time) - max(start_t, turn.start_time)
        if overlap > best_overlap:
            best_overlap = overlap
            best_label = turn.speaker_label

    if best_label is not None:
        return best_label

    mid = (start_t + end_t) / 2.0
    nearest = min(
        turns,
        key=lambda t: min(abs(mid - t.start_time), abs(mid - t.end_time)),
    )
    return nearest.speaker_label


def build_speaker_segments(
    words: list[WordItem],
    turns: list[SpeakerTurn],
    language: str,
    max_pause_seconds: float = 1.5,
) -> list[SpeakerAlignedSegment]:
    """Assign each word to its pyannote speaker turn and split immediately on speaker change."""
    if not words or not turns:
        return []

    aligned: list[SpeakerAlignedSegment] = []
    current_words: list[WordItem] = []
    current_speaker: str | None = None

    def _flush() -> None:
        if not current_words or current_speaker is None:
            return
        text = "".join(w.text for w in current_words).strip()
        if not text:
            return
        probs = [w.confidence for w in current_words if w.confidence is not None]
        avg_conf = round(sum(probs) / len(probs), 4) if probs else None
        aligned.append(
            SpeakerAlignedSegment(
                segment_index=len(aligned),
                start_time=current_words[0].start_time,
                end_time=current_words[-1].end_time,
                text=text,
                language=language,
                confidence=avg_conf,
                speaker_label=current_speaker,
            )
        )

    for word in words:
        spk = _find_speaker_for_interval(word.start_time, word.end_time, turns)
        gap = (word.start_time - current_words[-1].end_time) if current_words else 0.0
        if current_speaker is not None and (spk != current_speaker or gap > max_pause_seconds):
            _flush()
            current_words = []
        current_speaker = spk
        current_words.append(word)

    _flush()
    return aligned
