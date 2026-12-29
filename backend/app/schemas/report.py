"""Transcript, audio event, unified timeline, and analysis report schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TranscriptSegmentResponse(BaseModel):
    """Serialized timestamped transcript segment."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    segment_index: int
    start_time: float
    end_time: float
    text: str
    language: str | None = None
    confidence: float | None = None
    speaker_id: str | None = None
    speaker_label: str | None = None
    is_overlapping: bool = False


class AudioEventResponse(BaseModel):
    """Serialized detected or interpreted acoustic event."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    label: str
    start_time: float
    end_time: float
    confidence: float | None = None
    source_type: str
    description: str | None = None


class TimelineEntry(BaseModel):
    """Unified chronological timeline entry supporting overlapping speech & events."""

    id: str
    entry_type: str  # "speech" | "audio_event"
    start_time: float
    end_time: float
    label: str
    content: str
    confidence: float | None = None
    source_type: str  # "verified_detection" | "model_interpretation"
    is_overlapping: bool = False


class SpeakerSummaryResponse(BaseModel):
    """Serialized speaker identity and speaking statistics."""

    id: str
    speaker_label: str
    display_name: str | None = None
    total_duration_seconds: float = 0.0
    segment_count: int = 0
    percentage: float = 0.0


class SpeakerTurnResponse(BaseModel):
    """Serialized diarized speaker turn interval."""

    speaker_label: str
    display_name: str | None = None
    start_time: float
    end_time: float


class SpeakerRenameRequest(BaseModel):
    """Request payload to assign a human-readable name to a speaker."""

    display_name: str = Field(..., min_length=1, max_length=128)


class OverlapRegionResponse(BaseModel):
    """Detected simultaneous-speech interval from pyannote diarization."""

    start_time: float
    end_time: float
    duration: float
    speaker_labels: list[str] = Field(default_factory=list)
    status: str  # "eligible" | "too_short" | "unsupported"
    reason: str


class SeparatedTranscriptResponse(BaseModel):
    """Non-destructive separated-stream transcript segment."""

    overlap_index: int
    stream_name: str
    start_time: float
    end_time: float
    text: str
    language: str | None = None
    confidence: float | None = None
    matched_speaker_label: str | None = None
    match_status: str  # "matched" | "uncertain"
    match_confidence: float | None = None
    source_type: str = "sepformer_wsj02mix"


class AnalysisReportResponse(BaseModel):
    """Complete structured audio intelligence report."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    audio_file_id: str
    original_filename: str
    duration_seconds: float | None = None
    detected_language: str | None = None
    language_probability: float | None = None
    full_transcript: str
    audio_description: str
    summary: str
    acoustic_environment: str | None = None
    verified_detections: dict = Field(default_factory=dict)
    inferred_interpretations: dict = Field(default_factory=dict)
    processing_metrics: dict = Field(default_factory=dict)
    speakers: list[SpeakerSummaryResponse] = Field(default_factory=list)
    speaker_turns: list[SpeakerTurnResponse] = Field(default_factory=list)
    segments: list[TranscriptSegmentResponse] = Field(default_factory=list)
    overlap_regions: list[OverlapRegionResponse] = Field(default_factory=list)
    separated_segments: list[SeparatedTranscriptResponse] = Field(default_factory=list)
    events: list[AudioEventResponse] = Field(default_factory=list)
    timeline: list[TimelineEntry] = Field(default_factory=list)
    created_at: datetime
