"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _resolve_project_root() -> Path:
    """Return repository root locally, or current working directory in container."""
    file_path = Path(__file__).resolve()
    if len(file_path.parents) > 3 and (file_path.parents[3] / "backend").is_dir():
        return file_path.parents[3]
    return Path.cwd()


PROJECT_ROOT = _resolve_project_root()


class Settings(BaseSettings):
    """Centralized application settings driven by environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Convo Audio Intelligence"
    app_env: Literal["development", "staging", "production"] = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    database_url: str = "sqlite:///./data/convo.db"

    # Storage
    storage_backend: Literal["local"] = "local"
    local_storage_path: Path = Path("./data/storage")
    max_upload_size_mb: int = 500
    allowed_audio_extensions: tuple[str, ...] = (
        ".wav",
        ".mp3",
        ".m4a",
        ".flac",
        ".ogg",
        ".webm",
        ".aac",
        ".opus",
    )

    # Model Cache & Offline Mode
    model_cache_dir: Path = Path("./data/models")
    hf_hub_offline: bool = False

    # Compute & Hardware
    device: Literal["auto", "cuda", "cpu"] = "auto"
    low_vram_mode: bool = True

    # Phase 1: Speech Recognition (faster-whisper)
    whisper_model_size: str = "large-v3-turbo"
    whisper_compute_type: Literal["auto", "float16", "int8_float16", "int8", "float32"] = "auto"
    whisper_beam_size: int = Field(default=5, ge=1, le=10)
    whisper_vad_filter: bool = True
    whisper_segment_interval_seconds: float = Field(default=5.0, ge=1.0, le=60.0)

    # Phase 2: Speaker Diarization (pyannote.audio)
    enable_diarization: bool = True
    diarization_model_id: str = "pyannote/speaker-diarization-3.1"

    # Phase 3: Overlapping Speech Separation (SepFormer WSJ02Mix)
    enable_overlap_separation: bool = True
    sepformer_model_id: str = "speechbrain/sepformer-wsj02mix"
    min_overlap_seconds: float = Field(default=0.4, ge=0.1, le=5.0)
    overlap_padding_seconds: float = Field(default=0.25, ge=0.0, le=2.0)
    speaker_match_min_similarity: float = Field(default=0.35, ge=0.0, le=1.0)
    speaker_match_min_margin: float = Field(default=0.05, ge=0.0, le=1.0)

    # Phase 3: Environmental Sound Classification (PANNs CNN14)
    enable_sound_events: bool = True
    sound_event_threshold: float = Field(default=0.15, ge=0.05, le=0.95)
    sound_event_min_duration: float = Field(default=0.3, ge=0.05, le=5.0)
    sound_event_merge_gap: float = Field(default=0.5, ge=0.0, le=5.0)

    @field_validator("database_url", mode="before")
    @classmethod
    def _resolve_sqlite_url(cls, value: str) -> str:
        if isinstance(value, str) and value.startswith("sqlite:///./"):
            rel_path = value.replace("sqlite:///./", "", 1)
            return f"sqlite:///{(PROJECT_ROOT / rel_path).resolve().as_posix()}"
        return value

    @field_validator("local_storage_path", "model_cache_dir", mode="before")
    @classmethod
    def _coerce_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            return (PROJECT_ROOT / path).resolve()
        return path

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
