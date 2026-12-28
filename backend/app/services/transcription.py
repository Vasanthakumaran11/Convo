"""Local speech-to-text service powered by faster-whisper."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from app.core.config import Settings, get_settings
from app.core.exceptions import ModelInferenceError
from app.core.logging import get_logger
from app.services.model_manager import ModelManager, get_model_manager

logger = get_logger(__name__)


@dataclass
class WordItem:
    """Single word-level timestamped token from Whisper."""

    start_time: float
    end_time: float
    text: str
    confidence: float | None = None


@dataclass
class TranscribedSegment:
    """Single timestamped speech recognition segment."""

    segment_index: int
    start_time: float
    end_time: float
    text: str
    language: str
    confidence: float | None


@dataclass
class TranscriptionResult:
    """Complete speech recognition output."""

    detected_language: str
    language_probability: float
    full_transcript: str
    segments: list[TranscribedSegment]
    words: list[WordItem] = field(default_factory=list)


def bucket_segments_by_interval(
    raw_segments: list[Any],
    total_duration: float,
    detected_lang: str,
    interval_seconds: float = 5.0,
) -> list[TranscribedSegment]:
    """Group Whisper word timestamps into fixed N-second intervals (optional helper)."""
    if interval_seconds <= 0:
        interval_seconds = 5.0

    buckets: dict[int, list[tuple[str, float | None]]] = defaultdict(list)

    for seg in raw_segments:
        words = getattr(seg, "words", None)
        if words:
            for w in words:
                w_text = getattr(w, "word", "") or ""
                if not w_text.strip():
                    continue
                w_start = float(getattr(w, "start", seg.start))
                w_end = float(getattr(w, "end", seg.end))
                midpoint = max(0.0, (w_start + w_end) / 2.0)
                bucket_idx = int(midpoint // interval_seconds)
                prob = getattr(w, "probability", None)
                buckets[bucket_idx].append((w_text, float(prob) if prob is not None else None))
        else:
            text = (getattr(seg, "text", "") or "").strip()
            if not text:
                continue
            midpoint = max(0.0, (float(seg.start) + float(seg.end)) / 2.0)
            bucket_idx = int(midpoint // interval_seconds)
            avg_logprob = getattr(seg, "avg_logprob", None)
            conf = (
                min(1.0, max(0.0, math.exp(avg_logprob)))
                if avg_logprob is not None
                else None
            )
            buckets[bucket_idx].append((f" {text}", conf))

    segments: list[TranscribedSegment] = []
    for seg_idx, bucket_idx in enumerate(sorted(buckets.keys())):
        items = buckets[bucket_idx]
        combined_text = "".join(t for t, _ in items).strip()
        if not combined_text:
            continue
        probs = [p for _, p in items if p is not None]
        avg_conf = round(sum(probs) / len(probs), 4) if probs else None
        start_t = round(bucket_idx * interval_seconds, 3)
        raw_end = (bucket_idx + 1) * interval_seconds
        end_t = round(min(total_duration, raw_end) if total_duration > start_t else raw_end, 3)
        segments.append(
            TranscribedSegment(
                segment_index=seg_idx,
                start_time=start_t,
                end_time=end_t,
                text=combined_text,
                language=detected_lang,
                confidence=avg_conf,
            )
        )
    return segments


class TranscriptionService:
    """Runs local Whisper Large V3 Turbo inference via faster-whisper."""

    def __init__(
        self,
        model_manager: ModelManager | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model_manager = model_manager or get_model_manager()

    def transcribe(self, wav_path: Path, language: str | None = None) -> TranscriptionResult:
        """Transcribe normalized 16kHz mono WAV audio with word-level and segment timestamps."""
        model = self.model_manager.get_whisper_model()
        try:
            audio_data, _ = sf.read(str(wav_path), dtype="float32", always_2d=False)
            if audio_data.ndim > 1:
                audio_data = np.mean(audio_data, axis=1, dtype=np.float32)

            raw_segments_iter, info = model.transcribe(
                audio_data,
                language=language,
                beam_size=self.settings.whisper_beam_size,
                vad_filter=self.settings.whisper_vad_filter,
                word_timestamps=True,
            )
            raw_segments = list(raw_segments_iter)

            detected_lang = getattr(info, "language", language or "unknown") or "unknown"
            lang_prob = float(getattr(info, "language_probability", 0.0) or 0.0)

            segments: list[TranscribedSegment] = []
            words: list[WordItem] = []
            texts: list[str] = []

            for idx, seg in enumerate(raw_segments):
                text = (seg.text or "").strip()
                if not text:
                    continue
                avg_logprob = getattr(seg, "avg_logprob", None)
                confidence = (
                    round(min(1.0, max(0.0, math.exp(avg_logprob))), 4)
                    if avg_logprob is not None
                    else None
                )
                segments.append(
                    TranscribedSegment(
                        segment_index=idx,
                        start_time=round(float(seg.start), 3),
                        end_time=round(float(seg.end), 3),
                        text=text,
                        language=detected_lang,
                        confidence=confidence,
                    )
                )
                texts.append(text)

                for w in getattr(seg, "words", None) or []:
                    w_text = getattr(w, "word", "") or ""
                    if not w_text.strip():
                        continue
                    prob = getattr(w, "probability", None)
                    words.append(
                        WordItem(
                            start_time=round(float(getattr(w, "start", seg.start)), 3),
                            end_time=round(float(getattr(w, "end", seg.end)), 3),
                            text=w_text,
                            confidence=round(float(prob), 4) if prob is not None else None,
                        )
                    )

            logger.info(
                "Whisper transcribed %d segments and %d words (lang=%s, prob=%.2f).",
                len(segments),
                len(words),
                detected_lang,
                lang_prob,
            )
            return TranscriptionResult(
                detected_language=detected_lang,
                language_probability=round(lang_prob, 4),
                full_transcript=" ".join(texts).strip(),
                segments=segments,
                words=words,
            )
        except ModelInferenceError:
            raise
        except Exception as exc:
            raise ModelInferenceError(f"Whisper transcription failed: {exc}") from exc
