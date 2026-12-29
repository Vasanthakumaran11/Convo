import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AudioUploader } from "@/components/audio/AudioUploader";
import { MicRecorder } from "@/components/audio/MicRecorder";
import { Card } from "@/components/ui/primitives";
import { apiClient } from "@/lib/api-client";

const UTILIZED_MODELS = [
  "Whisper Large V3 Turbo",
  "pyannote 3.1",
  "SepFormer WSJ02Mix",
  "PANNs CNN14",
];

export function StudioPage() {
  const navigate = useNavigate();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleAudioSubmit = async (file: File, sourceType: "upload" | "microphone") => {
    setError(null);
    setIsSubmitting(true);
    try {
      const uploaded = await apiClient.uploadAudio(file, sourceType);
      const job = await apiClient.createJob({
        audio_file_id: uploaded.id,
        language: null,
        enable_diarization: true,
        min_speakers: null,
        max_speakers: null,
      });
      navigate(`/analysis/${uploaded.id}/${job.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload and start analysis.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-8 rounded-2xl p-1 sm:p-2 dark:bg-gradient-to-br dark:from-[#232825]/70 dark:via-[#1C211E]/60 dark:to-[#151816]/70">
      <div className="border-l-2 border-blue-600 pl-4 dark:border-[#00FF6A]">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
          Audio Intelligence <span className="text-blue-600 dark:text-[#00FF6A]">Studio</span>
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-zinc-300">
          Upload or record audio for local Whisper transcription, pyannote diarization, SepFormer overlap separation, and PANNs environmental sound classification.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-800/70 dark:bg-rose-950/50 dark:text-rose-200">
          {error}
        </div>
      )}

      <Card className="p-5 dark:border-[#00FF6A]/25 dark:bg-gradient-to-br dark:from-[#171E19] dark:to-[#111512] dark:shadow-[0_0_24px_rgba(0,255,106,0.06)]">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {UTILIZED_MODELS.map((modelName) => (
            <div
              key={modelName}
              className="flex items-center justify-center rounded-lg border border-blue-200 bg-blue-50/50 px-5 py-4 text-center dark:border-[#00FF6A]/25 dark:bg-[#0D130F]"
            >
              <span className="text-lg font-semibold tracking-tight text-slate-900 sm:text-xl dark:text-[#00FF6A]">
                {modelName}
              </span>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid gap-6 md:grid-cols-12">
        <div className="md:col-span-7">
          <AudioUploader onFileSelected={handleAudioSubmit} isUploading={isSubmitting} />
        </div>
        <div className="md:col-span-5">
          <MicRecorder onRecordingReady={handleAudioSubmit} isUploading={isSubmitting} />
        </div>
      </div>
    </div>
  );
}
