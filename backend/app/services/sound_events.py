"""Phase 3 environmental & non-speech sound classification powered by PANNs CNN14."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import librosa
import numpy as np

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.model_manager import ModelManager, get_model_manager

logger = get_logger(__name__)

# Exclude pure speech classes (handled by Whisper + pyannote)
_EXCLUDED_SPEECH_LABELS = {
    "Speech",
    "Male speech, man speaking",
    "Female speech, woman speaking",
    "Child speech, kid speaking",
    "Conversation",
    "Narration, monologue",
    "Babbling",
    "Speech synthesizer",
}

_HIERARCHICAL_RULES: list[tuple[tuple[str, ...], str]] = [
    (("door", "knock", "slam", "creak"), "Door & Entry"),
    (("footstep", "walk", "run", "shuffle"), "Footsteps & Movement"),
    (("chair", "furniture", "table", "scrape", "drag", "drawer", "wood"), "Furniture & Impacts"),
    (("applause", "clap", "cheering", "laughter", "laugh", "giggle", "chuckle", "cough", "sneeze"), "Human Vocalization & Reaction"),
    (("telephone", "phone", "ring", "alarm", "siren", "bell", "beep", "buzzer"), "Alerts & Signals"),
    (("vehicle", "car", "engine", "traffic", "bus", "truck", "train", "aircraft", "motorcycle", "horn"), "Vehicles & Transport"),
    (("music", "singing", "guitar", "piano", "drum", "instrument", "song"), "Music & Instruments"),
    (("rain", "wind", "thunder", "water", "dog", "bark", "bird", "animal", "air conditioning", "fan", "noise"), "Environmental Ambience"),
]


def map_audioset_category(label: str) -> str:
    """Map a fine-grained AudioSet label to a broader hierarchical category."""
    low = label.lower()
    for keywords, category in _HIERARCHICAL_RULES:
        if any(kw in low for kw in keywords):
            return category
    return "Environmental Sound"


@dataclass
class DetectedSoundEvent:
    """Verified non-speech acoustic event with merged continuous timestamps."""

    category: str
    label: str
    start_time: float
    end_time: float
    confidence: float
    source_type: str = "panns_cnn14"
    description: str | None = None


@dataclass
class SoundEventResult:
    """Structured output from PANNs CNN14 sound event classification."""

    enabled: bool
    events: list[DetectedSoundEvent] = field(default_factory=list)
    error_note: str | None = None


def merge_frame_predictions(
    frame_probs: np.ndarray,
    labels: list[str],
    frame_duration_sec: float = 0.01,
    threshold: float = 0.25,
    min_duration_sec: float = 0.3,
    merge_gap_sec: float = 0.5,
    smooth_window_frames: int = 15,
) -> list[DetectedSoundEvent]:
    """Smooth framewise PANNs scores and merge consecutive detections into continuous intervals."""
    num_frames, num_classes = frame_probs.shape
    if num_frames == 0:
        return []

    # Moving average temporal smoothing along time axis
    if smooth_window_frames > 1 and num_frames >= smooth_window_frames:
        kernel = np.ones(smooth_window_frames, dtype=np.float32) / float(smooth_window_frames)
        smoothed = np.apply_along_axis(
            lambda col: np.convolve(col, kernel, mode="same"),
            axis=0,
            arr=frame_probs,
        )
    else:
        smoothed = frame_probs

    events: list[DetectedSoundEvent] = []
    max_per_class = smoothed.max(axis=0)
    candidate_indices = np.where(max_per_class >= threshold)[0]

    for cls_idx in candidate_indices:
        label = labels[int(cls_idx)]
        if label in _EXCLUDED_SPEECH_LABELS:
            continue

        scores = smoothed[:, int(cls_idx)]
        active = scores >= threshold
        if not np.any(active):
            continue

        # Find contiguous True runs
        raw_spans: list[tuple[int, int]] = []
        in_span = False
        start_i = 0
        for i, flag in enumerate(active):
            if flag and not in_span:
                start_i = i
                in_span = True
            elif not flag and in_span:
                raw_spans.append((start_i, i))
                in_span = False
        if in_span:
            raw_spans.append((start_i, num_frames))

        # Merge spans separated by <= merge_gap_sec
        gap_frames = int(round(merge_gap_sec / frame_duration_sec))
        merged_spans: list[tuple[int, int]] = []
        for s_i, e_i in raw_spans:
            if merged_spans and (s_i - merged_spans[-1][1]) <= gap_frames:
                merged_spans[-1] = (merged_spans[-1][0], e_i)
            else:
                merged_spans.append((s_i, e_i))

        category = map_audioset_category(label)
        for s_i, e_i in merged_spans:
            start_t = round(s_i * frame_duration_sec, 3)
            end_t = round(e_i * frame_duration_sec, 3)
            if (end_t - start_t) < min_duration_sec:
                continue
            conf = round(float(np.max(scores[s_i:e_i])), 3)
            events.append(
                DetectedSoundEvent(
                    category=category,
                    label=label,
                    start_time=start_t,
                    end_time=end_t,
                    confidence=conf,
                    description=f"{category}: {label} ({conf * 100:.0f}% confidence)",
                )
            )

    events.sort(key=lambda ev: (ev.start_time, -ev.confidence))
    return events


class SoundEventService:
    """Runs PANNs CNN14 sound event classification on original audio."""

    def __init__(
        self,
        settings: Settings | None = None,
        model_manager: ModelManager | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model_manager = model_manager or get_model_manager()

    def detect_events(
        self,
        audio_path: Path,
        enable_override: bool | None = None,
    ) -> SoundEventResult:
        """Analyze original audio at 32 kHz and return merged non-speech sound events."""
        enabled = (
            enable_override if enable_override is not None else self.settings.enable_sound_events
        )
        if not enabled:
            return SoundEventResult(
                enabled=False,
                error_note="Environmental sound classification disabled by configuration.",
            )

        try:
            sed, labels = self.model_manager.get_panns_sed_model()
            wav_32k, _ = librosa.load(str(audio_path), sr=32000, mono=True)
            total_samples = len(wav_32k)
            if total_samples == 0:
                return SoundEventResult(enabled=True, events=[])

            # Process in 30s chunks to keep memory bounded on long recordings
            chunk_samples = 30 * 32000
            all_probs: list[np.ndarray] = []
            for start in range(0, total_samples, chunk_samples):
                chunk = wav_32k[start : start + chunk_samples]
                if len(chunk) < 3200:
                    continue
                out = sed.inference(chunk[None, :])
                all_probs.append(out[0])

            if not all_probs:
                return SoundEventResult(enabled=True, events=[])

            frame_probs = np.concatenate(all_probs, axis=0)
            total_dur = total_samples / 32000.0
            frame_dur = total_dur / max(1, frame_probs.shape[0])

            events = merge_frame_predictions(
                frame_probs=frame_probs,
                labels=labels,
                frame_duration_sec=frame_dur,
                threshold=self.settings.sound_event_threshold,
                min_duration_sec=self.settings.sound_event_min_duration,
                merge_gap_sec=self.settings.sound_event_merge_gap,
            )
            return SoundEventResult(enabled=True, events=events)
        except Exception as exc:
            logger.warning("PANNs CNN14 sound event detection degraded gracefully: %s", exc)
            return SoundEventResult(
                enabled=False,
                error_note=f"Sound event classification failed: {exc}",
            )
