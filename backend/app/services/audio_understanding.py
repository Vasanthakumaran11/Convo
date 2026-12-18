"""Local holistic audio understanding service powered by Qwen2-Audio-7B-Instruct."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import librosa
import numpy as np

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.model_manager import ModelManager, get_model_manager

logger = get_logger(__name__)


@dataclass
class InterpretedAudioEvent:
    """Acoustic event or contextual observation inferred by Qwen2-Audio."""

    category: str
    label: str
    start_time: float
    end_time: float
    description: str


@dataclass
class AudioUnderstandingResult:
    """Structured output from Qwen2-Audio analysis."""

    enabled: bool
    audio_description: str
    summary: str
    acoustic_environment: str
    events: list[InterpretedAudioEvent] = field(default_factory=list)
    error_note: str | None = None


class AudioUnderstandingService:
    """Analyzes overall audio content and non-speech context using Qwen2-Audio."""

    def __init__(
        self,
        model_manager: ModelManager | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model_manager = model_manager or get_model_manager()

    def analyze(
        self,
        wav_path: Path,
        transcript_text: str,
        enable_override: bool | None = None,
    ) -> AudioUnderstandingResult:
        """Run chunked Qwen2-Audio inference and return structured contextual insights."""
        enabled = (
            enable_override
            if enable_override is not None
            else self.settings.enable_audio_understanding
        )
        if not enabled:
            return AudioUnderstandingResult(
                enabled=False,
                audio_description="Audio understanding model was disabled for this job.",
                summary=self._fallback_summary(transcript_text),
                acoustic_environment="Not analyzed (disabled)",
            )

        try:
            processor, model = self.model_manager.get_qwen_audio_model()
            target_sr = processor.feature_extractor.sampling_rate
            audio, _ = librosa.load(str(wav_path), sr=target_sr, mono=True)
            total_duration = len(audio) / float(target_sr)

            chunk_sec = self.settings.qwen_chunk_seconds
            chunk_samples = int(chunk_sec * target_sr)
            windows = self._select_windows(len(audio), chunk_samples, max_windows=4)

            window_descriptions: list[str] = []
            interpreted_events: list[InterpretedAudioEvent] = []

            for start_sample, end_sample in windows:
                start_t = round(start_sample / float(target_sr), 2)
                end_t = round(end_sample / float(target_sr), 2)
                chunk_audio = audio[start_sample:end_sample]
                if len(chunk_audio) < target_sr * 0.25:
                    continue

                prompt = (
                    "Listen carefully to this audio clip. Describe: "
                    "(1) the acoustic environment and background sounds, "
                    "(2) any audible non-speech events (e.g., knocking, footsteps, music, applause, traffic, silence), "
                    "and (3) the overall tone or activity. Be factual and only report what is clearly audible."
                )
                response = self._infer_chunk(processor, model, chunk_audio, target_sr, prompt)
                window_descriptions.append(f"[{start_t:.1f}s - {end_t:.1f}s] {response}")
                interpreted_events.append(
                    InterpretedAudioEvent(
                        category="contextual_observation",
                        label=f"Audio Window {start_t:.0f}s-{end_t:.0f}s",
                        start_time=start_t,
                        end_time=end_t,
                        description=response,
                    )
                )

            combined_description = (
                "\n".join(window_descriptions)
                if window_descriptions
                else "No audible segments available for Qwen2-Audio analysis."
            )
            summary = self._build_summary(
                total_duration=total_duration,
                transcript_text=transcript_text,
                audio_description=combined_description,
            )
            environment = (
                window_descriptions[0][:200] if window_descriptions else "Undetermined"
            )

            return AudioUnderstandingResult(
                enabled=True,
                audio_description=combined_description,
                summary=summary,
                acoustic_environment=environment,
                events=interpreted_events,
            )
        except Exception as exc:
            logger.warning("Qwen2-Audio analysis degraded gracefully: %s", exc)
            return AudioUnderstandingResult(
                enabled=True,
                audio_description=(
                    "Qwen2-Audio inference could not complete on this hardware/environment."
                ),
                summary=self._fallback_summary(transcript_text),
                acoustic_environment="Unavailable",
                error_note=str(exc),
            )

    @staticmethod
    def _select_windows(
        total_samples: int, chunk_samples: int, max_windows: int = 4
    ) -> list[tuple[int, int]]:
        if total_samples <= chunk_samples:
            return [(0, total_samples)]
        num_chunks = int(np.ceil(total_samples / chunk_samples))
        if num_chunks <= max_windows:
            return [
                (i * chunk_samples, min((i + 1) * chunk_samples, total_samples))
                for i in range(num_chunks)
            ]
        # Evenly sample representative windows across long recordings
        indices = np.linspace(0, num_chunks - 1, num=max_windows, dtype=int)
        return [
            (int(idx) * chunk_samples, min((int(idx) + 1) * chunk_samples, total_samples))
            for idx in indices
        ]

    @staticmethod
    def _infer_chunk(
        processor, model, chunk_audio: np.ndarray, sampling_rate: int, prompt: str
    ) -> str:
        import torch

        conversation = [
            {
                "role": "user",
                "content": [
                    {"type": "audio", "audio": chunk_audio},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        text = processor.apply_chat_template(
            conversation, add_generation_prompt=True, tokenize=False
        )
        inputs = processor(
            text=text,
            audios=[chunk_audio],
            sampling_rate=sampling_rate,
            return_tensors="pt",
            padding=True,
        )
        model_device = next(model.parameters()).device
        inputs = {k: v.to(model_device) if hasattr(v, "to") else v for k, v in inputs.items()}

        with torch.no_grad():
            generate_ids = model.generate(**inputs, max_new_tokens=192)

        input_len = inputs["input_ids"].size(1)
        generated_ids = generate_ids[:, input_len:]
        decoded = processor.batch_decode(
            generated_ids, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )
        return decoded[0].strip() if decoded else ""

    @staticmethod
    def _fallback_summary(transcript_text: str) -> str:
        if not transcript_text:
            return "No speech detected in the recording."
        preview = transcript_text[:300].strip()
        suffix = "..." if len(transcript_text) > 300 else ""
        return f"Speech transcript captured ({len(transcript_text.split())} words): {preview}{suffix}"

    @staticmethod
    def _build_summary(
        total_duration: float, transcript_text: str, audio_description: str
    ) -> str:
        word_count = len(transcript_text.split()) if transcript_text else 0
        return (
            f"Recording duration: {total_duration:.1f}s | "
            f"Transcribed words: {word_count}. "
            f"Acoustic context: {audio_description[:280]}"
        )
