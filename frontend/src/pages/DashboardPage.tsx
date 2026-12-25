import { ArrowRight, ArrowUpRight, Cpu, Settings2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AcousticOrb } from "@/components/audio/AcousticOrb";
import { AudioUploader } from "@/components/audio/AudioUploader";
import { MicRecorder } from "@/components/audio/MicRecorder";
import { HistoryTable } from "@/components/history/HistoryTable";
import { Badge, Button, Card } from "@/components/ui/primitives";
import {
  useAudioListQuery,
  useDeleteAudioMutation,
  useModelsHealthQuery,
} from "@/hooks/useAudioQueries";
import { apiClient } from "@/lib/api-client";

export function DashboardPage() {
  const navigate = useNavigate();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [language, setLanguage] = useState<string>("");
  const [enableUnderstanding, setEnableUnderstanding] = useState<boolean>(true);
  const [enableDiarization, setEnableDiarization] = useState<boolean>(true);

  const { data: audioList } = useAudioListQuery();
  const { data: models } = useModelsHealthQuery();
  const deleteMutation = useDeleteAudioMutation();

  const handleAudioSubmit = async (file: File, sourceType: "upload" | "microphone") => {
    setError(null);
    setIsSubmitting(true);
    try {
      const uploaded = await apiClient.uploadAudio(file, sourceType);
      const job = await apiClient.createJob({
        audio_file_id: uploaded.id,
        language: language.trim() || null,
        enable_audio_understanding: enableUnderstanding,
        enable_diarization: enableDiarization,
      });
      navigate(`/analysis/${uploaded.id}/${job.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload and start analysis.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const scrollToStudio = () => {
    document.getElementById("upload-studio")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="space-y-12">
      {/* Hero Section */}
      <section className="relative overflow-hidden rounded-xl border border-blue-100 bg-gradient-to-br from-white via-[#F5FAFF] to-[#E6F1FF] px-6 py-10 shadow-sm transition-colors sm:px-12 sm:py-14 dark:border-[#19221C] dark:bg-gradient-to-br dark:from-[#090D0A] dark:via-[#060807] dark:to-[#08100A]">
        <div className="grid items-center gap-10 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-7">
            <p className="text-[11px] font-semibold tracking-[0.26em] text-blue-600/80 uppercase dark:text-zinc-500">
              LOCAL. PRIVATE. MULTIMODAL.
            </p>

            <h1 className="text-4xl leading-[1.08] font-light tracking-tight text-slate-900 sm:text-5xl lg:text-6xl dark:text-white">
              Audio intelligence for{" "}
              <span className="font-normal text-slate-950 dark:text-white">
                real-world sound<span className="text-blue-600 dark:text-[#76E05E]">.</span>
              </span>
            </h1>

            <p className="max-w-lg text-sm leading-relaxed text-slate-600 sm:text-base dark:text-zinc-400">
              Transcribe multilingual speech with Whisper Large V3 Turbo and uncover acoustic
              context with Eureka-Audio-Instruct — running 100% locally on your hardware.
            </p>

            <div className="flex flex-wrap items-center gap-6 pt-2">
              <Button onClick={scrollToStudio} size="md">
                Upload audio
                <ArrowUpRight className="h-4 w-4" />
              </Button>

              <button
                type="button"
                onClick={scrollToStudio}
                className="group inline-flex items-center gap-2 border-b border-blue-200 pb-1 text-sm font-medium text-slate-700 transition-colors hover:border-blue-600 hover:text-slate-950 dark:border-zinc-700 dark:text-zinc-300 dark:hover:border-[#76E05E] dark:hover:text-white"
              >
                Record microphone
                <ArrowRight className="h-3.5 w-3.5 text-slate-500 transition-transform group-hover:translate-x-0.5 group-hover:text-blue-600 dark:text-zinc-400 dark:group-hover:text-[#76E05E]" />
              </button>
            </div>
          </div>

          <div className="flex items-center justify-center lg:col-span-5">
            <AcousticOrb />
          </div>
        </div>
      </section>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-800/70 dark:bg-rose-950/50 dark:text-rose-200">
          {error}
        </div>
      )}

      {/* Functional Phase 1 Studio */}
      <section id="upload-studio" className="space-y-6">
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
              Enable Speaker Diarization (CAM++)
            </label>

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
      </section>

      {/* Local Models Status */}
      {models && models.length > 0 && (
        <section id="models-status">
          <Card className="space-y-4">
            <div className="flex items-center gap-2 text-xs font-semibold tracking-wider text-slate-700 uppercase dark:text-zinc-300">
              <Cpu className="h-4 w-4 text-blue-600 dark:text-[#76E05E]" />
              Local AI Pipeline Models
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {models.map((m) => (
                <div
                  key={m.name}
                  className="flex items-center justify-between rounded-md border border-blue-100 bg-blue-50/40 px-4 py-3 dark:border-[#1A221D] dark:bg-[#060807]"
                >
                  <div>
                    <p className="text-sm font-medium text-slate-900 dark:text-zinc-100">{m.name}</p>
                    <p className="mt-0.5 font-mono text-[11px] text-slate-500 dark:text-zinc-500">
                      {m.model_id} · {m.notes}
                    </p>
                  </div>
                  <Badge tone={m.loaded ? "success" : m.enabled ? "info" : "neutral"}>
                    {m.loaded ? "Loaded" : m.enabled ? "Lazy Ready" : "Disabled"}
                  </Badge>
                </div>
              ))}
            </div>
          </Card>
        </section>
      )}

      {/* Recent Recordings */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold tracking-wider text-slate-700 uppercase dark:text-zinc-300">
            Recent Recordings
          </h2>
        </div>
        <HistoryTable
          items={(audioList?.items || []).slice(0, 5)}
          onDelete={(id) => deleteMutation.mutate(id)}
          isDeleting={deleteMutation.isPending}
        />
      </section>
    </div>
  );
}
