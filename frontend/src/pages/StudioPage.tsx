import { Cpu, Settings2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AudioUploader } from "@/components/audio/AudioUploader";
import { MicRecorder } from "@/components/audio/MicRecorder";
import { HistoryTable } from "@/components/history/HistoryTable";
import { Badge, Card } from "@/components/ui/primitives";
import {
  useAudioListQuery,
  useDeleteAudioMutation,
  useModelsHealthQuery,
} from "@/hooks/useAudioQueries";
import { apiClient } from "@/lib/api-client";

export function StudioPage() {
  const navigate = useNavigate();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [language, setLanguage] = useState<string>("");
  const [enableUnderstanding, setEnableUnderstanding] = useState<boolean>(true);
  const [enableDiarization, setEnableDiarization] = useState<boolean>(true);
  const [minSpeakers, setMinSpeakers] = useState<string>("");
  const [maxSpeakers, setMaxSpeakers] = useState<string>("");

  const { data: audioList } = useAudioListQuery();
  const { data: models } = useModelsHealthQuery();
  const deleteMutation = useDeleteAudioMutation();

  const handleAudioSubmit = async (file: File, sourceType: "upload" | "microphone") => {
    setError(null);
    setIsSubmitting(true);
    try {
      const uploaded = await apiClient.uploadAudio(file, sourceType);
      const minSpk = minSpeakers.trim() ? Number.parseInt(minSpeakers, 10) : null;
      const maxSpk = maxSpeakers.trim() ? Number.parseInt(maxSpeakers, 10) : null;
      const job = await apiClient.createJob({
        audio_file_id: uploaded.id,
        language: language.trim() || null,
        enable_audio_understanding: enableUnderstanding,
        enable_diarization: enableDiarization,
        min_speakers: Number.isFinite(minSpk) ? minSpk : null,
        max_speakers: Number.isFinite(maxSpk) ? maxSpk : null,
      });
      navigate(`/analysis/${uploaded.id}/${job.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload and start analysis.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
          Audio Intelligence Studio
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-zinc-400">
          Upload or record audio for local Whisper transcription, pyannote speaker diarization, and Eureka-Audio understanding.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-800/70 dark:bg-rose-950/50 dark:text-rose-200">
          {error}
        </div>
      )}

      <Card className="flex flex-wrap items-center justify-between gap-4 py-3.5">
        <div className="flex items-center gap-2 text-xs font-semibold tracking-wider text-slate-700 uppercase dark:text-zinc-300">
          <Settings2 className="h-4 w-4 text-blue-600 dark:text-[#76E05E]" />
          Inference Options
        </div>

        <div className="flex flex-wrap items-center gap-5">
          <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-zinc-400">
            Language:
            <input
              type="text"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              placeholder="auto (e.g. en, es)"
              className="w-36 rounded-sm border border-blue-200 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none dark:border-[#222E26] dark:bg-[#060807] dark:text-white dark:placeholder:text-zinc-600 dark:focus:border-[#76E05E]"
            />
          </label>

          <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-700 dark:text-zinc-300">
            <input
              type="checkbox"
              checked={enableDiarization}
              onChange={(e) => setEnableDiarization(e.target.checked)}
              className="h-3.5 w-3.5 accent-blue-600 dark:accent-[#76E05E]"
            />
            Enable Speaker Diarization (pyannote.audio)
          </label>

          {enableDiarization && (
            <div className="flex items-center gap-2 text-xs text-slate-600 dark:text-zinc-400">
              <span>Speakers:</span>
              <input
                type="number"
                min={1}
                max={20}
                value={minSpeakers}
                onChange={(e) => setMinSpeakers(e.target.value)}
                placeholder="min"
                className="w-16 rounded-sm border border-blue-200 bg-white px-2 py-1 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none dark:border-[#222E26] dark:bg-[#060807] dark:text-white dark:placeholder:text-zinc-600"
              />
              <span>–</span>
              <input
                type="number"
                min={1}
                max={20}
                value={maxSpeakers}
                onChange={(e) => setMaxSpeakers(e.target.value)}
                placeholder="max"
                className="w-16 rounded-sm border border-blue-200 bg-white px-2 py-1 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none dark:border-[#222E26] dark:bg-[#060807] dark:text-white dark:placeholder:text-zinc-600"
              />
            </div>
          )}

          <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-700 dark:text-zinc-300">
            <input
              type="checkbox"
              checked={enableUnderstanding}
              onChange={(e) => setEnableUnderstanding(e.target.checked)}
              className="h-3.5 w-3.5 accent-blue-600 dark:accent-[#76E05E]"
            />
            Enable Eureka-Audio-Instruct Understanding
          </label>
        </div>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        <AudioUploader onFileSelected={handleAudioSubmit} isUploading={isSubmitting} />
        <MicRecorder onRecordingReady={handleAudioSubmit} isUploading={isSubmitting} />
      </div>

      {models && models.length > 0 && (
        <Card id="models-status" className="space-y-4">
          <div className="flex items-center gap-2 text-xs font-semibold tracking-wider text-slate-700 uppercase dark:text-zinc-300">
            <Cpu className="h-4 w-4 text-blue-600 dark:text-[#76E05E]" />
            Local AI Pipeline Models
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            {models.map((m) => (
              <div
                key={m.name}
                className="flex items-center justify-between rounded-md border border-blue-100 bg-blue-50/40 px-4 py-3 dark:border-[#1A221D] dark:bg-[#060807]"
              >
                <div className="min-w-0 pr-2">
                  <p className="truncate text-sm font-medium text-slate-900 dark:text-zinc-100">
                    {m.name}
                  </p>
                  <p className="mt-0.5 truncate font-mono text-[11px] text-slate-500 dark:text-zinc-500">
                    {m.model_id}
                  </p>
                </div>
                <Badge tone={m.loaded ? "success" : m.enabled ? "info" : "neutral"}>
                  {m.loaded ? "Loaded" : m.enabled ? "Ready" : "Off"}
                </Badge>
              </div>
            ))}
          </div>
        </Card>
      )}

      <div className="space-y-3">
        <h2 className="text-sm font-semibold tracking-wider text-slate-700 uppercase dark:text-zinc-300">
          Recent Recordings
        </h2>
        <HistoryTable
          items={(audioList?.items || []).slice(0, 5)}
          onDelete={(id) => deleteMutation.mutate(id)}
          isDeleting={deleteMutation.isPending}
        />
      </div>
    </div>
  );
}
