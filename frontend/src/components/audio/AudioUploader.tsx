import { ArrowUpRight, FileAudio, Loader2, UploadCloud } from "lucide-react";
import { useRef, useState } from "react";
import { Button, Card } from "@/components/ui/primitives";
import { formatFileSize } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface AudioUploaderProps {
  onFileSelected: (file: File, sourceType: "upload" | "microphone") => Promise<void>;
  isUploading: boolean;
}

export function AudioUploader({ onFileSelected, isUploading }: AudioUploaderProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (files && files[0]) {
      setSelectedFile(files[0]);
    }
  };

  const handleSubmit = async () => {
    if (!selectedFile) return;
    await onFileSelected(selectedFile, "upload");
    setSelectedFile(null);
  };

  return (
    <Card className="flex h-full flex-col justify-between gap-5 p-6 dark:border-[#00FF6A]/25 dark:bg-gradient-to-br dark:from-[#171E19] dark:to-[#101512] dark:shadow-[0_0_24px_rgba(0,255,106,0.06)]">
      <div>
        <h2 className="text-lg font-medium text-slate-900 dark:text-white">
          Upload Audio Recording
        </h2>
        <p className="mt-1 text-xs text-slate-500 dark:text-zinc-300">
          All audio & media formats supported via FFmpeg (WAV, MP3, M4A, FLAC, OGG, WMA, AIFF, OPUS, WEBM, MP4, etc.) up to 500 MB.
        </p>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={cn(
          "flex min-h-[220px] flex-1 cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-6 py-14 text-center transition-colors",
          isDragging
            ? "border-blue-500 bg-blue-50 dark:border-[#00FF6A] dark:bg-[#00FF6A]/10"
            : "border-blue-200 bg-[#F8FBFF] hover:border-blue-400 dark:border-[#00FF6A]/35 dark:bg-[#0B100D]/90 dark:hover:border-[#00FF6A]/75"
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept="audio/*,video/*"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <UploadCloud className="mb-3 h-9 w-9 text-blue-600 dark:text-[#00FF6A]" />
        <p className="text-base font-medium text-slate-800 dark:text-zinc-100">
          Click to browse or drag & drop an audio file
        </p>
        <p className="mt-1.5 text-xs tracking-wide text-slate-500 uppercase dark:text-zinc-400">
          100% Local Inference
        </p>
      </div>

      {selectedFile && (
        <div className="flex items-center justify-between rounded-md border border-blue-200 bg-blue-50/50 px-3 py-2.5 dark:border-[#00FF6A]/30 dark:bg-[#0B100D]">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <FileAudio className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#00FF6A]" />
            <div className="truncate">
              <p className="truncate text-sm font-medium text-slate-900 dark:text-zinc-100">
                {selectedFile.name}
              </p>
              <p className="text-xs text-slate-500 dark:text-zinc-400">
                {formatFileSize(selectedFile.size)}
              </p>
            </div>
          </div>
          <Button onClick={handleSubmit} disabled={isUploading} size="sm">
            {isUploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
            {isUploading ? "Uploading…" : "Analyze"}
            {!isUploading ? <ArrowUpRight className="h-3.5 w-3.5" /> : null}
          </Button>
        </div>
      )}
    </Card>
  );
}
