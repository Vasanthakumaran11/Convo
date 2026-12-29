"""Processing job and WebSocket progress schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobCreateRequest(BaseModel):
    """Request payload to start an audio analysis job."""

    audio_file_id: str
    language: str | None = Field(
        default=None, description="Optional ISO-639-1 language code; auto-detected if omitted."
    )
    enable_diarization: bool | None = Field(
        default=None, description="Override server default for pyannote.audio speaker diarization."
    )
    enable_overlap_separation: bool | None = Field(
        default=None, description="Override server default for SepFormer overlap separation."
    )
    enable_sound_events: bool | None = Field(
        default=None, description="Override server default for PANNs CNN14 sound event detection."
    )
    min_speakers: int | None = Field(default=None, ge=1, le=20)
    max_speakers: int | None = Field(default=None, ge=1, le=20)


class ProcessingJobResponse(BaseModel):
    """Serialized ProcessingJob status."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    audio_file_id: str
    status: str
    progress_percent: float
    current_stage: str
    status_message: str | None = None
    error_message: str | None = None
    model_config_json: dict = Field(default_factory=dict)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class JobProgressEvent(BaseModel):
    """WebSocket payload broadcast during job execution."""

    job_id: str
    status: str
    progress_percent: float
    current_stage: str
    message: str | None = None
    error: str | None = None
