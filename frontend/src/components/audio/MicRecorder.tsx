import { ArrowUpRight, Loader2, Mic, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button, Card } from "@/components/ui/primitives";
import { formatTimestamp } from "@/lib/formatters";

interface MicRecorderProps {
  onRecordingReady: (file: File, sourceType: "upload" | "microphone") => Promise<void>;
  isUploading: boolean;
}

export function MicRecorder({ onRecordingReady, isUploading }: MicRecorderProps) {
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [recordedFile, setRecordedFile] = useState<File | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
      mediaRecorderRef.current?.stream.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const startRecording = async () => {
    setError(null);
    setRecordedFile(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : "audio/webm";
      const recorder = new MediaRecorder(stream, { mimeType });
      chunksRef.current = [];

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        const stamp = new Date().toISOString().replace(/[:.]/g, "-");
        const file = new File([blob], `mic-recording-${stamp}.webm`, { type: "audio/webm" });
        setRecordedFile(file);
        stream.getTracks().forEach((t) => t.stop());
      };

      recorder.start(250);
      mediaRecorderRef.current = recorder;
      setRecording(true);
      setElapsed(0);
      timerRef.current = window.setInterval(() => setElapsed((prev) => prev + 1), 1000);
    } catch {
      setError("Microphone access denied or unavailable in this browser.");
    }
  };

  const stopRecording = () => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    mediaRecorderRef.current?.stop();
    setRecording(false);
  };

  const handleAnalyze = async () => {
    if (!recordedFile) return;
    await onRecordingReady(recordedFile, "microphone");
    setRecordedFile(null);
  };

  return (
    <Card className="flex h-full flex-col justify-between gap-5 p-6 dark:border-[#00FF6A]/25 dark:bg-gradient-to-br dark:from-[#171E19] dark:to-[#101512] dark:shadow-[0_0_24px_rgba(0,255,106,0.06)]">
      <div>
        <h2 className="text-lg font-medium text-slate-900 dark:text-white">
          Microphone Recording
        </h2>
        <p className="mt-1 text-xs text-slate-500 dark:text-zinc-300">
          Capture live speech and ambient acoustics directly in your browser.
        </p>
      </div>

      <div className="flex flex-1 flex-col items-center justify-center rounded-lg border border-blue-100 bg-[#F8FBFF] py-10 dark:border-[#00FF6A]/25 dark:bg-[#0B100D]/90">
        <div className="mb-3 flex items-center gap-2 font-mono text-2xl font-medium text-slate-900 dark:text-white">
          {recording && (
            <span className="h-2 w-2 animate-pulse rounded-full bg-blue-600 dark:bg-[#00FF6A]" />
          )}
          {formatTimestamp(elapsed)}
        </div>

        {!recording ? (
          <Button
            onClick={startRecording}
            disabled={isUploading}
            variant="outline-accent"
            className="dark:border-[#00FF6A]/50 dark:text-[#00FF6A] dark:hover:border-[#00FF6A] dark:hover:bg-[#00FF6A]/10"
          >
            <Mic className="h-4 w-4 text-blue-600 dark:text-[#00FF6A]" />
            Start Recording
          </Button>
        ) : (
          <Button onClick={stopRecording} variant="danger">
            <Square className="h-4 w-4" />
            Stop Recording
          </Button>
        )}

        {error && <p className="mt-3 text-xs text-rose-500 dark:text-rose-400">{error}</p>}
      </div>

      {recordedFile && (
        <div className="flex items-center justify-between rounded-md border border-blue-200 bg-blue-50/50 px-3 py-2.5 dark:border-[#00FF6A]/30 dark:bg-[#0B100D]">
          <span className="truncate text-sm text-slate-800 dark:text-zinc-200">
            {recordedFile.name}
          </span>
          <Button onClick={handleAnalyze} disabled={isUploading} size="sm">
            {isUploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
            Analyze
            {!isUploading ? <ArrowUpRight className="h-3.5 w-3.5" /> : null}
          </Button>
        </div>
      )}
    </Card>
  );
}
