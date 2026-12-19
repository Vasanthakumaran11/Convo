"""Local speech-to-text service powered by faster-whisper."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from app.core.config import Settings, get_settings
from app.core.exceptions import ModelInferenceError
from app.core.logging import get_logger
from app.services.model_manager import ModelManager, get_model_manager

logger = get_logger(__name__)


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
        """Transcribe normalized 16kHz mono WAV audio with timestamps."""
        model = self.model_manager.get_whisper_model()
        try:
            # Load normalized 16kHz mono WAV via soundfile to avoid PyAV >=19 metadata_errors incompatibility
            audio_data, _ = sf.read(str(wav_path), dtype="float32", always_2d=False)
            if audio_data.ndim > 1:
                audio_data = np.mean(audio_data, axis=1, dtype=np.float32)

            raw_segments, info = model.transcribe(
                audio_data,
                language=language,
                beam_size=self.settings.whisper_beam_size,
                vad_filter=self.settings.whisper_vad_filter,
                word_timestamps=False,
            )

            segments: list[TranscribedSegment] = []
            texts: list[str] = []
            detected_lang = getattr(info, "language", language or "unknown") or "unknown"
            lang_prob = float(getattr(info, "language_probability", 0.0) or 0.0)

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

            logger.info(
                "Whisper transcribed %d segments (lang=%s, prob=%.2f).",
                len(segments),
                detected_lang,
                lang_prob,
            )
            return TranscriptionResult(
                detected_language=detected_lang,
                language_probability=round(lang_prob, 4),
                full_transcript=" ".join(texts).strip(),
                segments=segments,
            )
        except ModelInferenceError:
            raise
        except Exception as exc:
            raise ModelInferenceError(f"Whisper transcription failed: {exc}") from exc
