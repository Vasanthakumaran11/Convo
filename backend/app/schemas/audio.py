"""Audio file upload and metadata schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AudioFileResponse(BaseModel):
    """Serialized AudioFile metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    duration_seconds: float | None = None
    sample_rate: int | None = None
    channels: int | None = None
    format: str
    source_type: str
    created_at: datetime
    latest_job_id: str | None = None
    latest_job_status: str | None = None


class AudioListResponse(BaseModel):
    """List of audio files."""

    items: list[AudioFileResponse]
    total: int
