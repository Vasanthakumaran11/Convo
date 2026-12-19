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


class AnalysisReportResponse(BaseModel):
    """Complete Phase 1 structured audio intelligence report."""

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
    segments: list[TranscriptSegmentResponse] = Field(default_factory=list)
    events: list[AudioEventResponse] = Field(default_factory=list)
    timeline: list[TimelineEntry] = Field(default_factory=list)
    created_at: datetime


class AudioQuestionRequest(BaseModel):
    """User question about an analyzed audio recording."""

    question: str = Field(..., min_length=2, max_length=1000)


class AudioQuestionResponse(BaseModel):
    """Answer returned by Eureka-Audio-Instruct."""

    question: str
    answer: str
    model: str = "Eureka-Audio-Instruct"
