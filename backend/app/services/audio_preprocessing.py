"""Audio validation, metadata extraction, and preprocessing service."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import soundfile as sf

from app.core.exceptions import AudioProcessingError
from app.core.logging import get_logger

logger = get_logger(__name__)

TARGET_SAMPLE_RATE = 16000
TARGET_CHANNELS = 1


@dataclass
class AudioMetadata:
    """Extracted technical metadata for an audio file."""

    duration_seconds: float | None
    sample_rate: int | None
    channels: int | None
    format: str


def is_ffmpeg_available() -> bool:
    """Check whether ffmpeg is available on system PATH."""
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


class AudioPreprocessingService:
    """Handles metadata extraction and normalization to 16kHz mono WAV."""

    def has_audio_stream(self, file_path: Path) -> bool:
        """Return True if the file contains a decodable audio stream (via ffprobe or soundfile)."""
        if shutil.which("ffprobe"):
            try:
                cmd = [
                    "ffprobe",
                    "-v",
                    "quiet",
                    "-print_format",
                    "json",
                    "-show_streams",
                    "-select_streams",
                    "a",
                    str(file_path),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=15)
                payload = json.loads(proc.stdout)
                if payload.get("streams"):
                    return True
            except Exception:
                pass

        try:
            info = sf.info(str(file_path))
            return info.frames > 0 and info.samplerate > 0
        except Exception:
            return False

    def extract_metadata(self, file_path: Path) -> AudioMetadata:
        """Extract duration, sample rate, and channels using ffprobe with soundfile fallback."""
        ext = file_path.suffix.lstrip(".").lower() or "unknown"

        if shutil.which("ffprobe"):
            try:
                cmd = [
                    "ffprobe",
                    "-v",
                    "quiet",
                    "-print_format",
                    "json",
                    "-show_format",
                    "-show_streams",
                    str(file_path),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
                payload = json.loads(proc.stdout)
                audio_stream = next(
                    (s for s in payload.get("streams", []) if s.get("codec_type") == "audio"),
                    None,
                )
                duration_raw = (
                    (audio_stream or {}).get("duration")
                    or payload.get("format", {}).get("duration")
                )
                duration = float(duration_raw) if duration_raw is not None else None
                sample_rate = (
                    int(audio_stream["sample_rate"])
                    if audio_stream and audio_stream.get("sample_rate")
                    else None
                )
                channels = (
                    int(audio_stream["channels"])
                    if audio_stream and audio_stream.get("channels")
                    else None
                )
                return AudioMetadata(
                    duration_seconds=round(duration, 3) if duration is not None else None,
                    sample_rate=sample_rate,
                    channels=channels,
                    format=ext,
                )
            except Exception as exc:
                logger.warning("ffprobe metadata extraction failed for %s: %s", file_path.name, exc)

        # Fallback for uncompressed WAV/FLAC/OGG via soundfile
        try:
            info = sf.info(str(file_path))
            return AudioMetadata(
                duration_seconds=round(float(info.duration), 3),
                sample_rate=int(info.samplerate),
                channels=int(info.channels),
                format=ext,
            )
        except Exception as exc:
            logger.warning("soundfile metadata fallback failed for %s: %s", file_path.name, exc)
            return AudioMetadata(
                duration_seconds=None,
                sample_rate=None,
                channels=None,
                format=ext,
            )

    def normalize_to_wav(self, input_path: Path, output_path: Path) -> Path:
        """Convert any supported audio file to 16kHz mono PCM16 WAV preserving timeline."""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if shutil.which("ffmpeg"):
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(input_path),
                "-vn",
                "-acodec",
                "pcm_s16le",
                "-ar",
                str(TARGET_SAMPLE_RATE),
                "-ac",
                str(TARGET_CHANNELS),
                str(output_path),
            ]
            try:
                subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=300)
                return output_path
            except subprocess.CalledProcessError as exc:
                raise AudioProcessingError(
                    f"FFmpeg normalization failed: {exc.stderr.strip()}"
                ) from exc

        # Fallback using librosa + soundfile if ffmpeg is absent
        try:
            import librosa

            audio, _ = librosa.load(str(input_path), sr=TARGET_SAMPLE_RATE, mono=True)
            sf.write(str(output_path), audio, TARGET_SAMPLE_RATE, subtype="PCM_16")
            return output_path
        except Exception as exc:
            raise AudioProcessingError(
                f"Audio normalization failed without FFmpeg: {exc}"
            ) from exc
