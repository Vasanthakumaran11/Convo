"""Phase 2 Speaker Diarization: Silero VAD + CAM++ Embeddings + Dynamic Clustering + Alignment."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import torchaudio.compliance.kaldi as kaldi
from sklearn.cluster import AgglomerativeClustering

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.model_manager import ModelManager, get_model_manager
from app.services.transcription import TranscribedSegment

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


class DiarizationService:
    """Modular VAD -> CAM++ embedding -> clustering -> transcript alignment service."""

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
        """Detect speech regions, extract CAM++ embeddings, cluster, and merge turns."""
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

            vad_windows = self._extract_vad_windows(audio)
            if not vad_windows:
                return DiarizationResult(enabled=True, turns=[], speakers=[])

            campplus = self.model_manager.get_campplus_model()
            device = next(campplus.parameters()).device

            embeddings: list[np.ndarray] = []
            valid_windows: list[tuple[float, float]] = []
            for start_t, end_t in vad_windows:
                chunk = audio[int(start_t * TARGET_SR) : int(end_t * TARGET_SR)]
                if len(chunk) < int(0.35 * TARGET_SR):
                    continue
                embeddings.append(self._extract_embedding(campplus, chunk, device))
                valid_windows.append((start_t, end_t))

            if not embeddings:
                return DiarizationResult(enabled=True, turns=[], speakers=[])

            turns = self._cluster_and_merge(
                valid_windows,
                np.vstack(embeddings),
                threshold=self.settings.diarization_cluster_threshold,
                min_speakers=min_speakers,
                max_speakers=max_speakers,
            )
            stats = self._compute_speaker_stats(turns)
            logger.info(
                "CAM++ diarization detected %d speakers across %d turns.",
                len(stats),
                len(turns),
            )
            return DiarizationResult(enabled=True, turns=turns, speakers=stats)
        except Exception as exc:
            logger.warning("Speaker diarization degraded gracefully: %s", exc)
            return DiarizationResult(enabled=True, error_note=str(exc))

    def _extract_vad_windows(self, audio: np.ndarray) -> list[tuple[float, float]]:
        from silero_vad import get_speech_timestamps

        vad_model = self.model_manager.get_vad_model()
        speech_ts = get_speech_timestamps(
            torch.from_numpy(audio),
            vad_model,
            sampling_rate=TARGET_SR,
            return_seconds=True,
        )

        win_sec = self.settings.diarization_window_seconds
        hop_sec = self.settings.diarization_hop_seconds
        windows: list[tuple[float, float]] = []

        for seg in speech_ts:
            s_t, e_t = float(seg["start"]), float(seg["end"])
            if e_t - s_t < 0.4:
                continue
            if e_t - s_t <= win_sec:
                windows.append((round(s_t, 3), round(e_t, 3)))
            else:
                cur = s_t
                while cur < e_t - 0.35:
                    end = min(e_t, cur + win_sec)
                    if end - cur >= 0.4:
                        windows.append((round(cur, 3), round(end, 3)))
                    if end >= e_t:
                        break
                    cur += hop_sec
        return windows

    @staticmethod
    @torch.no_grad()
    def _extract_embedding(model, chunk: np.ndarray, device: torch.device) -> np.ndarray:
        waveform = torch.from_numpy(chunk).float().unsqueeze(0)
        feat = kaldi.fbank(waveform, num_mel_bins=80, sample_frequency=TARGET_SR, dither=0.0)
        feat = feat - feat.mean(dim=0, keepdim=True)
        emb = model(feat.unsqueeze(0).to(device)).squeeze(0).cpu().numpy()
        return emb / (np.linalg.norm(emb) + 1e-8)

    @staticmethod
    def _cluster_and_merge(
        windows: list[tuple[float, float]],
        emb_matrix: np.ndarray,
        threshold: float,
        min_speakers: int | None = None,
        max_speakers: int | None = None,
    ) -> list[SpeakerTurn]:
        n_samples = len(emb_matrix)
        if n_samples == 1:
            raw_labels = np.array([0])
        elif min_speakers is not None and max_speakers is not None and min_speakers == max_speakers:
            k = min(max(1, min_speakers), n_samples)
            raw_labels = AgglomerativeClustering(
                n_clusters=k, metric="cosine", linkage="average"
            ).fit_predict(emb_matrix)
        else:
            raw_labels = AgglomerativeClustering(
                n_clusters=None,
                metric="cosine",
                linkage="average",
                distance_threshold=threshold,
            ).fit_predict(emb_matrix)

            unique_count = len(set(raw_labels.tolist()))
            if max_speakers is not None and unique_count > max_speakers:
                k = min(max(1, max_speakers), n_samples)
                raw_labels = AgglomerativeClustering(
                    n_clusters=k, metric="cosine", linkage="average"
                ).fit_predict(emb_matrix)
            elif min_speakers is not None and unique_count < min_speakers and n_samples >= min_speakers:
                raw_labels = AgglomerativeClustering(
                    n_clusters=min_speakers, metric="cosine", linkage="average"
                ).fit_predict(emb_matrix)

        # Compute total speaking duration and earliest start time per cluster
        cluster_durations: dict[int, float] = defaultdict(float)
        cluster_first_seen: dict[int, float] = {}
        for (ws, we), cid in zip(windows, raw_labels):
            cid_int = int(cid)
            cluster_durations[cid_int] += max(0.0, we - ws)
            if cid_int not in cluster_first_seen or ws < cluster_first_seen[cid_int]:
                cluster_first_seen[cid_int] = ws

        # Sort clusters by speaking time descending (highest percentage first), then earliest turn
        sorted_cids = sorted(
            cluster_durations.keys(),
            key=lambda c: (-cluster_durations[c], cluster_first_seen[c]),
        )
        label_map = {cid: f"Speaker {idx}" for idx, cid in enumerate(sorted_cids, start=1)}

        turns: list[SpeakerTurn] = []
        for (ws, we), cid in zip(windows, raw_labels):
            spk = label_map[int(cid)]
            if turns and turns[-1].speaker_label == spk and ws <= turns[-1].end_time + 0.3:
                turns[-1].end_time = max(turns[-1].end_time, we)
            else:
                turns.append(SpeakerTurn(speaker_label=spk, start_time=ws, end_time=we))
        return turns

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
            # Nearest-turn fallback when segment falls between VAD boundaries
            seg_mid = (seg.start_time + seg.end_time) / 2.0
            nearest = min(
                turns,
                key=lambda t: min(abs(seg_mid - t.start_time), abs(seg_mid - t.end_time)),
            )
            best_label = nearest.speaker_label

        assignments[seg.segment_index] = best_label
    return assignments
