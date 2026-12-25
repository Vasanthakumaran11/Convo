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

    # Phase 1: Audio Understanding (Eureka-Audio-Instruct)
    enable_audio_understanding: bool = True
    eureka_audio_model_id: str = "cslys1999/Eureka-Audio-Instruct"
    eureka_quantization: Literal["auto", "4bit", "none"] = "auto"
    eureka_chunk_seconds: int = Field(default=30, ge=5, le=30)

    # Phase 2: Speaker Diarization (CAM++ + Silero VAD)
    enable_diarization: bool = True
    diarization_model_id: str = "damo/speech_campplus_sv_zh-cn_16k-common"
    diarization_cluster_threshold: float = Field(default=0.65, ge=0.1, le=1.5)
    diarization_window_seconds: float = Field(default=1.5, ge=0.5, le=5.0)
    diarization_hop_seconds: float = Field(default=0.75, ge=0.25, le=2.5)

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
