export interface APIResponse<T> {
  success: boolean;
  data: T;
  message?: string | null;
}

export interface HealthStatus {
  status: string;
  app_name: string;
  database_ok: boolean;
  ffmpeg_available: boolean;
  device: string;
  cuda_available: boolean;
  gpu_name?: string | null;
  vram_total_mb?: number | null;
  low_vram_mode: boolean;
}

export interface ModelInfo {
  name: string;
  model_id: string;
  enabled: boolean;
  loaded: boolean;
  device: string;
  notes?: string | null;
}

export interface AudioFileItem {
  id: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  duration_seconds?: number | null;
  sample_rate?: number | null;
  channels?: number | null;
  format: string;
  source_type: string;
  created_at: string;
  latest_job_id?: string | null;
  latest_job_status?: string | null;
}

export interface AudioListResponse {
  items: AudioFileItem[];
  total: number;
}

export interface ProcessingJob {
  id: string;
  audio_file_id: string;
  status: string;
  progress_percent: number;
  current_stage: string;
  status_message?: string | null;
  error_message?: string | null;
  model_config_json: Record<string, unknown>;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface JobProgressEvent {
  job_id: string;
  status: string;
  progress_percent: number;
  current_stage: string;
  message?: string | null;
  error?: string | null;
}

export interface TranscriptSegment {
  id: string;
  segment_index: number;
  start_time: number;
  end_time: number;
  text: string;
  language?: string | null;
  confidence?: number | null;
  speaker_id?: string | null;
  speaker_label?: string | null;
  is_overlapping: boolean;
}

export interface AudioEventItem {
  id: string;
  category: string;
  label: string;
  start_time: number;
  end_time: number;
  confidence?: number | null;
  source_type: string;
  description?: string | null;
}

export interface TimelineEntry {
  id: string;
  entry_type: "speech" | "separated_speech" | "overlap_indicator" | "audio_event";
  start_time: number;
  end_time: number;
  label: string;
  content: string;
  confidence?: number | null;
  source_type: string;
  is_overlapping: boolean;
}

export interface OverlapRegion {
  start_time: number;
  end_time: number;
  duration: number;
  speaker_labels: string[];
  status: "eligible" | "too_short" | "unsupported";
  reason: string;
}

export interface SeparatedTranscriptSegment {
  overlap_index: number;
  stream_name: string;
  start_time: number;
  end_time: number;
  text: string;
  language?: string | null;
  confidence?: number | null;
  matched_speaker_label?: string | null;
  match_status: "matched" | "uncertain";
  match_confidence?: number | null;
  source_type: string;
}

export interface SpeakerSummary {
  id: string;
  speaker_label: string;
  display_name?: string | null;
  total_duration_seconds: number;
  segment_count: number;
  percentage: number;
}

export interface SpeakerTurn {
  speaker_label: string;
  display_name?: string | null;
  start_time: number;
  end_time: number;
}

export interface AnalysisReport {
  id: string;
  job_id: string;
  audio_file_id: string;
  original_filename: string;
  duration_seconds?: number | null;
  detected_language?: string | null;
  language_probability?: number | null;
  full_transcript: string;
  audio_description: string;
  summary: string;
  acoustic_environment?: string | null;
  verified_detections: Record<string, unknown>;
  inferred_interpretations: Record<string, unknown>;
  processing_metrics: Record<string, unknown>;
  speakers: SpeakerSummary[];
  speaker_turns: SpeakerTurn[];
  segments: TranscriptSegment[];
  overlap_regions: OverlapRegion[];
  separated_segments: SeparatedTranscriptSegment[];
  events: AudioEventItem[];
  timeline: TimelineEntry[];
  created_at: string;
}
