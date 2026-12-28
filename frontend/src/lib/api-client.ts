import type {
  APIResponse,
  AnalysisReport,
  AudioFileItem,
  AudioListResponse,
  AudioQuestionResponse,
  HealthStatus,
  ModelInfo,
  ProcessingJob,
  SpeakerSummary,
} from "@/types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  const payload = await response.json().catch(() => null);
  if (!response.ok || (payload && payload.success === false)) {
    const msg =
      payload?.error?.message || payload?.detail || `Request failed (${response.status})`;
    throw new Error(msg);
  }
  return (payload as APIResponse<T>).data;
}

export const apiClient = {
  getHealth: () => request<HealthStatus>("/health"),

  getModelsHealth: () =>
    request<{ models: ModelInfo[] }>("/health/models").then((r) => r.models),

  listAudio: () => request<AudioListResponse>("/audio"),

  getAudio: (audioId: string) => request<AudioFileItem>(`/audio/${audioId}`),

  uploadAudio: async (file: File, sourceType: "upload" | "microphone" = "upload") => {
    const form = new FormData();
    form.append("file", file);
    form.append("source_type", sourceType);
    return request<AudioFileItem>("/audio/upload", {
      method: "POST",
      body: form,
    });
  },

  deleteAudio: (audioId: string) =>
    request<{ deleted_id: string }>(`/audio/${audioId}`, { method: "DELETE" }),

  getAudioStreamUrl: (audioId: string) => `${API_BASE}/audio/${audioId}/stream`,

  createJob: (payload: {
    audio_file_id: string;
    language?: string | null;
    enable_audio_understanding?: boolean | null;
    enable_diarization?: boolean | null;
    min_speakers?: number | null;
    max_speakers?: number | null;
  }) =>
    request<ProcessingJob>("/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getJob: (jobId: string) => request<ProcessingJob>(`/jobs/${jobId}`),

  cancelJob: (jobId: string) =>
    request<ProcessingJob>(`/jobs/${jobId}/cancel`, { method: "POST" }),

  getReportByJob: (jobId: string) =>
    request<AnalysisReport>(`/reports/by-job/${jobId}`),

  getExportUrl: (jobId: string, format: "json" | "txt") =>
    `${API_BASE}/reports/by-job/${jobId}/export?format=${format}`,

  askEureka: (jobId: string, question: string) =>
    request<AudioQuestionResponse>(`/reports/by-job/${jobId}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    }),

  renameSpeaker: (jobId: string, speakerId: string, displayName: string) =>
    request<SpeakerSummary>(`/reports/by-job/${jobId}/speakers/${speakerId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ display_name: displayName }),
    }),
};
