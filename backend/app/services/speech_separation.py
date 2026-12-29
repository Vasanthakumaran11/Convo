"""Phase 3 overlapping speech detection, SepFormer WSJ02Mix separation, and pyannote speaker matching."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import librosa
import numpy as np
import soundfile as sf

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.diarization import SpeakerTurn
from app.services.model_manager import ModelManager, get_model_manager
from app.services.transcription import TranscriptionService

logger = get_logger(__name__)


@dataclass
class OverlapRegion:
    """Detected simultaneous-speech interval from pyannote speaker turns."""

    start_time: float
    end_time: float
    duration: float
    speaker_labels: list[str]
    status: str  # "eligible" | "too_short" | "unsupported"
    reason: str


@dataclass
class SeparatedTranscriptItem:
    """Non-destructive separated-stream transcript segment with speaker match provenance."""

    overlap_index: int
    stream_name: str  # "Stream A" | "Stream B"
    start_time: float
    end_time: float
    text: str
    language: str | None
    confidence: float | None
    matched_speaker_label: str | None
    match_status: str  # "matched" | "uncertain"
    match_confidence: float | None
    source_type: str = "sepformer_wsj02mix"


@dataclass
class OverlapSeparationResult:
    """Complete Phase 3 overlap detection and separation output."""

    enabled: bool
    overlap_regions: list[OverlapRegion] = field(default_factory=list)
    separated_segments: list[SeparatedTranscriptItem] = field(default_factory=list)
    error_note: str | None = None


def find_overlap_regions(
    turns: list[SpeakerTurn],
    min_overlap_sec: float = 0.4,
) -> list[OverlapRegion]:
    """Identify all simultaneous speech intervals from pyannote SpeakerTurns."""
    if len(turns) < 2:
        return []

    events: list[tuple[float, int, str]] = []
    for t in turns:
        if t.end_time > t.start_time:
            events.append((t.start_time, 1, t.speaker_label))
            events.append((t.end_time, -1, t.speaker_label))

    events.sort(key=lambda x: (x[0], x[1]))

    active: dict[str, int] = {}
    raw_regions: list[tuple[float, float, tuple[str, ...]]] = []
    prev_t: float | None = None

    i = 0
    while i < len(events):
        cur_t = events[i][0]
        if prev_t is not None and cur_t > prev_t and len(active) >= 2:
            raw_regions.append((prev_t, cur_t, tuple(sorted(active.keys()))))

        while i < len(events) and events[i][0] == cur_t:
            _, delta, spk = events[i]
            if delta == 1:
                active[spk] = active.get(spk, 0) + 1
            else:
                cnt = active.get(spk, 0) - 1
                if cnt <= 0:
                    active.pop(spk, None)
                else:
                    active[spk] = cnt
            i += 1
        prev_t = cur_t

    # Merge contiguous intervals with identical speaker sets
    merged: list[tuple[float, float, tuple[str, ...]]] = []
    for s, e, spks in raw_regions:
        if merged and merged[-1][2] == spks and s - merged[-1][1] <= 0.05:
            ps, _, _ = merged[-1]
            merged[-1] = (ps, e, spks)
        else:
            merged.append((s, e, spks))

    results: list[OverlapRegion] = []
    for s, e, spks in merged:
        dur = round(e - s, 3)
        if dur <= 0.0:
            continue
        spk_list = list(spks)
        if len(spk_list) >= 3:
            status = "unsupported"
            reason = "3+ simultaneous speakers detected; unsupported by 2-speaker SepFormer WSJ02Mix."
        elif dur < min_overlap_sec:
            status = "too_short"
            reason = f"Overlap duration ({dur:.2f}s) is below {min_overlap_sec:.2f}s threshold; retained without separation."
        else:
            status = "eligible"
            reason = "2-speaker overlap eligible for SepFormer WSJ02Mix separation."

        results.append(
            OverlapRegion(
                start_time=round(s, 3),
                end_time=round(e, 3),
                duration=dur,
                speaker_labels=spk_list,
                status=status,
                reason=reason,
            )
        )
    return results


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom <= 1e-8:
        return 0.0
    return float(np.dot(a, b) / denom)


def _extract_clean_intervals(
    turns: list[SpeakerTurn],
    overlaps: list[OverlapRegion],
    speaker_label: str,
    min_clean_sec: float = 0.5,
) -> list[tuple[float, float]]:
    """Return non-overlapping intervals for a given speaker."""
    clean: list[tuple[float, float]] = []
    for t in turns:
        if t.speaker_label != speaker_label:
            continue
        pieces = [(t.start_time, t.end_time)]
        for ov in overlaps:
            next_pieces: list[tuple[float, float]] = []
            for ps, pe in pieces:
                if ov.end_time <= ps or ov.start_time >= pe:
                    next_pieces.append((ps, pe))
                else:
                    if ov.start_time > ps:
                        next_pieces.append((ps, ov.start_time))
                    if ov.end_time < pe:
                        next_pieces.append((ov.end_time, pe))
            pieces = next_pieces
        for ps, pe in pieces:
            if pe - ps >= min_clean_sec:
                clean.append((ps, pe))
    return clean


def _continuity_bonus(
    turns: list[SpeakerTurn],
    overlap: OverlapRegion,
    speaker_label: str,
    window: float = 1.5,
) -> float:
    """Small contextual score if speaker was active right before or after the overlap."""
    bonus = 0.0
    for t in turns:
        if t.speaker_label != speaker_label:
            continue
        if abs(t.end_time - overlap.start_time) <= window or (
            t.start_time <= overlap.start_time <= t.end_time
        ):
            bonus += 0.04
        if abs(t.start_time - overlap.end_time) <= window or (
            t.start_time <= overlap.end_time <= t.end_time
        ):
            bonus += 0.04
    return min(bonus, 0.08)


class SpeechSeparationService:
    """Detects overlaps, separates 2-speaker mixtures with SepFormer, and matches speakers."""

    def __init__(
        self,
        settings: Settings | None = None,
        model_manager: ModelManager | None = None,
        transcription: TranscriptionService | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model_manager = model_manager or get_model_manager()
        self.transcription = transcription or TranscriptionService(
            settings=self.settings, model_manager=self.model_manager
        )

    def _extract_embedding(self, embedder: Any, wav_16k: np.ndarray) -> np.ndarray | None:
        """Extract L2-normalized speaker embedding from a 16 kHz mono float32 array."""
        if embedder is None or len(wav_16k) < 4000:
            return None
        try:
            import torch

            tensor = torch.from_numpy(wav_16k).float().unsqueeze(0).unsqueeze(0)
            with torch.no_grad():
                emb = embedder(tensor)
            if isinstance(emb, torch.Tensor):
                vec = emb.squeeze().detach().cpu().numpy()
            else:
                vec = np.asarray(emb).squeeze()
            norm = float(np.linalg.norm(vec))
            return vec / norm if norm > 1e-8 else None
        except Exception as exc:
            logger.debug("Embedding extraction skipped: %s", exc)
            return None

    def _get_pyannote_embedder(self) -> Any:
        """Borrow the speaker embedding model already inside pyannote diarization pipeline."""
        try:
            pipeline = self.model_manager.get_pyannote_pipeline()
            return getattr(pipeline, "_embedding", None)
        except Exception as exc:
            logger.warning("Could not load pyannote embedder for speaker matching: %s", exc)
            return None

    def process_overlaps(
        self,
        wav_path: Path,
        turns: list[SpeakerTurn],
        language: str | None = None,
        enable_override: bool | None = None,
    ) -> OverlapSeparationResult:
        """Detect overlap regions, separate eligible 2-speaker overlaps, and transcribe streams."""
        enabled = (
            enable_override
            if enable_override is not None
            else self.settings.enable_overlap_separation
        )
        overlap_regions = find_overlap_regions(
            turns=turns,
            min_overlap_sec=self.settings.min_overlap_seconds,
        )
        if not enabled:
            return OverlapSeparationResult(
                enabled=False,
                overlap_regions=overlap_regions,
                error_note="Overlap separation disabled by configuration.",
            )

        eligible_indices = [
            idx for idx, reg in enumerate(overlap_regions) if reg.status == "eligible"
        ]
        if not eligible_indices:
            return OverlapSeparationResult(
                enabled=True,
                overlap_regions=overlap_regions,
            )

        try:
            import torch

            wav_16k, _ = librosa.load(str(wav_path), sr=16000, mono=True)
            total_dur = len(wav_16k) / 16000.0

            # 1. Extract clean reference embeddings per speaker while pyannote is available
            embedder = self._get_pyannote_embedder()
            ref_embeddings: dict[str, np.ndarray] = {}
            involved_speakers = {
                spk for idx in eligible_indices for spk in overlap_regions[idx].speaker_labels
            }
            for spk in involved_speakers:
                clean_spans = _extract_clean_intervals(turns, overlap_regions, spk)
                vecs = []
                for cs, ce in clean_spans[:6]:
                    s_i = max(0, int(cs * 16000))
                    e_i = min(len(wav_16k), int(ce * 16000))
                    v = self._extract_embedding(embedder, wav_16k[s_i:e_i])
                    if v is not None:
                        vecs.append(v)
                if vecs:
                    mean_v = np.mean(vecs, axis=0)
                    norm = float(np.linalg.norm(mean_v))
                    if norm > 1e-8:
                        ref_embeddings[spk] = mean_v / norm

            # 2. Separate each eligible 2-speaker overlap using SepFormer (8 kHz)
            sepformer = self.model_manager.get_sepformer_model()
            device = "cuda:0" if self.model_manager.get_hardware_info().device == "cuda" else "cpu"
            pad = self.settings.overlap_padding_seconds

            separated_audio_jobs: list[
                tuple[int, OverlapRegion, float, np.ndarray, np.ndarray, tuple[str, str], tuple[str, str], tuple[float | None, float | None]]
            ] = []

            for ov_idx in eligible_indices:
                reg = overlap_regions[ov_idx]
                pad_start = max(0.0, reg.start_time - pad)
                pad_end = min(total_dur, reg.end_time + pad)
                s_idx = int(pad_start * 16000)
                e_idx = int(pad_end * 16000)
                chunk_16k = wav_16k[s_idx:e_idx]
                if len(chunk_16k) < 1600:
                    continue

                chunk_8k = librosa.resample(chunk_16k, orig_sr=16000, target_sr=8000)
                mix_tensor = torch.from_numpy(chunk_8k).float().unsqueeze(0).to(device)
                with torch.no_grad():
                    est_sources = sepformer.separate_batch(mix_tensor)

                stream_a_8k = est_sources[0, :, 0].detach().cpu().numpy()
                stream_b_8k = est_sources[0, :, 1].detach().cpu().numpy()
                stream_a_16k = librosa.resample(stream_a_8k, orig_sr=8000, target_sr=16000)
                stream_b_16k = librosa.resample(stream_b_8k, orig_sr=8000, target_sr=16000)

                # Normalize amplitude safely for STT and embedding extraction
                for arr in (stream_a_16k, stream_b_16k):
                    peak = float(np.max(np.abs(arr))) if len(arr) else 0.0
                    if peak > 1e-6:
                        arr /= peak
                        arr *= 0.85

                # 3. Match Stream A & Stream B to speaker IDs using embeddings + continuity
                spk0, spk1 = reg.speaker_labels[0], reg.speaker_labels[1]
                emb_a = self._extract_embedding(embedder, stream_a_16k)
                emb_b = self._extract_embedding(embedder, stream_b_16k)

                match_a, status_a, conf_a = None, "uncertain", None
                match_b, status_b, conf_b = None, "uncertain", None

                if (
                    emb_a is not None
                    and emb_b is not None
                    and spk0 in ref_embeddings
                    and spk1 in ref_embeddings
                ):
                    b0 = _continuity_bonus(turns, reg, spk0)
                    b1 = _continuity_bonus(turns, reg, spk1)

                    sim_a0 = _cosine_similarity(emb_a, ref_embeddings[spk0])
                    sim_a1 = _cosine_similarity(emb_a, ref_embeddings[spk1])
                    sim_b0 = _cosine_similarity(emb_b, ref_embeddings[spk0])
                    sim_b1 = _cosine_similarity(emb_b, ref_embeddings[spk1])

                    score_direct = (sim_a0 + b0) + (sim_b1 + b1)
                    score_swapped = (sim_a1 + b1) + (sim_b0 + b0)
                    margin = abs(score_direct - score_swapped) / 2.0

                    if score_direct >= score_swapped:
                        cand_a, sim_a = spk0, sim_a0
                        cand_b, sim_b = spk1, sim_b1
                    else:
                        cand_a, sim_a = spk1, sim_a1
                        cand_b, sim_b = spk0, sim_b0

                    min_sim = self.settings.speaker_match_min_similarity
                    min_margin = self.settings.speaker_match_min_margin
                    if margin >= min_margin and sim_a >= min_sim:
                        match_a, status_a, conf_a = cand_a, "matched", round(sim_a, 3)
                    else:
                        conf_a = round(sim_a, 3)
                    if margin >= min_margin and sim_b >= min_sim:
                        match_b, status_b, conf_b = cand_b, "matched", round(sim_b, 3)
                    else:
                        conf_b = round(sim_b, 3)

                separated_audio_jobs.append(
                    (
                        ov_idx,
                        reg,
                        pad_start,
                        stream_a_16k,
                        stream_b_16k,
                        (match_a or spk0 if status_a == "matched" else "Uncertain", match_b or spk1 if status_b == "matched" else "Uncertain"),
                        (status_a, status_b),
                        (conf_a, conf_b),
                    )
                )

            # Unload SepFormer before loading Whisper for separated stream transcription
            if self.settings.low_vram_mode:
                self.model_manager.unload_sepformer()

            # 4. Transcribe each separated stream independently and restore absolute timestamps
            separated_segments: list[SeparatedTranscriptItem] = []
            with tempfile.TemporaryDirectory(prefix="convo_sep_") as tmp_dir:
                tmp_root = Path(tmp_dir)
                for (
                    ov_idx,
                    reg,
                    pad_start,
                    stream_a_16k,
                    stream_b_16k,
                    matched_labels,
                    statuses,
                    confs,
                ) in separated_audio_jobs:
                    for stream_idx, (stream_name, arr, spk_lbl, st, cf) in enumerate(
                        [
                            ("Stream A", stream_a_16k, matched_labels[0], statuses[0], confs[0]),
                            ("Stream B", stream_b_16k, matched_labels[1], statuses[1], confs[1]),
                        ]
                    ):
                        wav_out = tmp_root / f"ov{ov_idx}_s{stream_idx}.wav"
                        sf.write(str(wav_out), arr, 16000)
                        stt = self.transcription.transcribe(wav_out, language=language)
                        text = stt.full_transcript.strip()
                        if not text:
                            continue
                        avg_conf = (
                            round(
                                sum(s.confidence for s in stt.segments if s.confidence is not None)
                                / max(1, sum(1 for s in stt.segments if s.confidence is not None)),
                                3,
                            )
                            if stt.segments
                            else None
                        )
                        separated_segments.append(
                            SeparatedTranscriptItem(
                                overlap_index=ov_idx,
                                stream_name=stream_name,
                                start_time=round(reg.start_time, 3),
                                end_time=round(reg.end_time, 3),
                                text=text,
                                language=stt.detected_language,
                                confidence=avg_conf,
                                matched_speaker_label=spk_lbl if st == "matched" else None,
                                match_status=st,
                                match_confidence=cf,
                            )
                        )

            return OverlapSeparationResult(
                enabled=True,
                overlap_regions=overlap_regions,
                separated_segments=separated_segments,
            )
        except Exception as exc:
            logger.warning("Overlap separation degraded gracefully: %s", exc)
            return OverlapSeparationResult(
                enabled=False,
                overlap_regions=overlap_regions,
                error_note=f"Overlap separation failed: {exc}",
            )
