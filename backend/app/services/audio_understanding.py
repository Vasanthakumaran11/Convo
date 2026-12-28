"""Local holistic audio understanding service powered by Eureka-Audio-Instruct."""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import librosa
import numpy as np

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.model_manager import ModelManager, get_model_manager

logger = get_logger(__name__)

AUDIO_TOKEN_TYPE = 3  # TokenType.audio in modeling_eureka_audio.py


@dataclass
class InterpretedAudioEvent:
    """Acoustic event or contextual observation inferred by Eureka-Audio-Instruct."""

    category: str
    label: str
    start_time: float
    end_time: float
    description: str


@dataclass
class AudioUnderstandingResult:
    """Structured output from Eureka-Audio-Instruct analysis."""

    enabled: bool
    audio_description: str
    summary: str
    acoustic_environment: str
    events: list[InterpretedAudioEvent] = field(default_factory=list)
    error_note: str | None = None


class AudioUnderstandingService:
    """Analyzes overall audio content and non-speech context using Eureka-Audio-Instruct."""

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
        """Run chunked Eureka-Audio-Instruct inference and return structured contextual insights."""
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
            tokenizer, feature_extractor, model = self.model_manager.get_eureka_audio_model()
            target_sr = getattr(feature_extractor, "sampling_rate", 16000)
            audio, _ = librosa.load(str(wav_path), sr=target_sr, mono=True)
            total_duration = len(audio) / float(target_sr)

            chunk_sec = self.settings.eureka_chunk_seconds
            chunk_samples = int(chunk_sec * target_sr)
            max_win = 1 if total_duration <= 60.0 else 2
            windows = self._select_windows(len(audio), chunk_samples, max_windows=max_win)

            window_descriptions: list[str] = []
            interpreted_events: list[InterpretedAudioEvent] = []

            for start_sample, end_sample in windows:
                start_t = round(start_sample / float(target_sr), 2)
                end_t = round(end_sample / float(target_sr), 2)
                chunk_audio = audio[start_sample:end_sample]
                if len(chunk_audio) < target_sr * 0.25:
                    continue

                prompt = (
                    "Listen carefully to this audio clip and provide a factual, structured analysis covering:\n"
                    "1. Audio Captioning: Describe only what is clearly audible (spoken language, speaking style, "
                    "background noise level, and whether music is present). Do NOT invent or guess a physical setting or situation.\n"
                    "2. Acoustic Characteristics: Speech vs non-speech balance, background noise, changes in sound intensity.\n"
                    "3. Vocal Delivery (Estimates Only): Estimate vocal characteristics (e.g., calm, excited, "
                    "neutral, angry, whispering, shouting, or intensity shifts) as estimates rather than definitive emotions.\n"
                    "4. Sound Events: Identify any audible non-speech events (e.g., door closing, dog barking, "
                    "phone ringing, rain, vehicle sounds, applause), or state that none are clearly audible."
                )
                response = self._infer_chunk(
                    tokenizer, feature_extractor, model, chunk_audio, target_sr, prompt
                )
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
                else "No audible segments available for Eureka-Audio analysis."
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
            logger.warning("Eureka-Audio analysis degraded gracefully: %s", exc)
            return AudioUnderstandingResult(
                enabled=True,
                audio_description=(
                    "Eureka-Audio-Instruct inference could not complete on this hardware/environment."
                ),
                summary=self._fallback_summary(transcript_text),
                acoustic_environment="Unavailable",
                error_note=str(exc),
            )

    def answer_question(
        self,
        wav_path: Path,
        transcript_text: str,
        question: str,
    ) -> str:
        """Answer a user question about the uploaded audio using Eureka-Audio-Instruct."""
        tokenizer, feature_extractor, model = self.model_manager.get_eureka_audio_model()
        target_sr = getattr(feature_extractor, "sampling_rate", 16000)
        audio, _ = librosa.load(str(wav_path), sr=target_sr, mono=True)
        max_samples = int(self.settings.eureka_chunk_seconds * target_sr)
        chunk_audio = audio[:max_samples]
        transcript_excerpt = transcript_text[:2000].strip() if transcript_text else ""

        prompt = (
            "You are Eureka, an AI audio intelligence assistant. "
            "Answer the user's question based strictly on what is audible in the audio "
            "and the verified speech transcript below. "
            "Do NOT invent facts or settings; if something cannot be determined from the audio, "
            "explicitly say that you cannot determine it.\n\n"
            f"Verified Transcript:\n{transcript_excerpt or '(No speech transcribed)'}\n\n"
            f"User Question: {question.strip()}"
        )
        return self._infer_chunk(
            tokenizer, feature_extractor, model, chunk_audio, target_sr, prompt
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
        indices = np.linspace(0, num_chunks - 1, num=max_windows, dtype=int)
        return [
            (int(idx) * chunk_samples, min((int(idx) + 1) * chunk_samples, total_samples))
            for idx in indices
        ]

    @staticmethod
    def _infer_chunk(
        tokenizer,
        feature_extractor,
        model,
        chunk_audio: np.ndarray,
        sampling_rate: int,
        prompt: str,
    ) -> str:
        import torch

        # Compute 128-bin Whisper mel spectrogram padded to 3000 frames (30s)
        feats = feature_extractor(
            chunk_audio,
            sampling_rate=sampling_rate,
            return_tensors="pt",
            padding="max_length",
            max_length=sampling_rate * 30,
            truncation=True,
            return_attention_mask=True,
        )
        mel_batch = feats["input_features"]  # [1, 128, 3000]
        if "attention_mask" in feats:
            real_mel_frames = int(feats["attention_mask"][0].sum().item())
        else:
            real_mel_frames = min(3000, max(1, int(math.ceil(len(chunk_audio) / 160))))
        # Whisper encoder downsamples 2x, MoE adaptor downsamples 4x -> 8 mel frames per audio token
        num_audio_tokens = max(1, min(375, int(math.ceil(real_mel_frames / 8))))

        audio_pad_id = tokenizer.convert_tokens_to_ids("<|audio_pad|>")
        audio_placeholder = "<|audio_start|>" + ("<|audio_pad|>" * num_audio_tokens) + "<|audio_end|>"
        formatted_prompt = (
            f"<|im_start|>user\n{audio_placeholder}{prompt}<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )

        encoded = tokenizer(formatted_prompt, return_tensors="pt")
        input_ids = encoded["input_ids"]
        attention_mask = encoded["attention_mask"]
        token_type_ids = torch.where(
            input_ids == audio_pad_id,
            torch.full_like(input_ids, AUDIO_TOKEN_TYPE),
            torch.zeros_like(input_ids),
        )

        model_device = next(model.parameters()).device
        model_dtype = next(model.parameters()).dtype

        input_ids = input_ids.to(model_device)
        attention_mask = attention_mask.to(model_device)
        token_type_ids = token_type_ids.to(model_device)
        mel_batch = mel_batch.to(device=model_device, dtype=model_dtype)

        im_end_id = tokenizer.convert_tokens_to_ids("<|im_end|>")
        eos_ids = [
            tid for tid in (tokenizer.eos_token_id, im_end_id) if isinstance(tid, int) and tid >= 0
        ]

        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message=".*past_key_values.*deprecated.*",
                category=FutureWarning,
            )
            with torch.no_grad():
                generate_ids = model.generate(
                    input_ids=input_ids,
                    attention_mask=attention_mask,
                    token_type_ids=token_type_ids,
                    mel_batch_list=mel_batch,
                    max_new_tokens=150,
                    do_sample=False,
                    repetition_penalty=1.1,
                    eos_token_id=eos_ids or tokenizer.eos_token_id,
                    pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
                )

        input_len = input_ids.size(1)
        generated_ids = generate_ids[:, input_len:]
        decoded = tokenizer.batch_decode(
            generated_ids, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )
        raw_text = decoded[0].strip() if decoded else ""
        # Strip any accidental multi-turn continuation if the model emits a newline + "user"
        for marker in ("\nuser\n", "\n<|im_start|>"):
            if marker in raw_text:
                raw_text = raw_text.split(marker, 1)[0].strip()
        return raw_text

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
