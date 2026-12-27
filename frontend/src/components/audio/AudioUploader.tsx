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
    <Card className="flex flex-col justify-between gap-4">
      <div>
        <h2 className="text-base font-medium text-slate-900 dark:text-white">
          Upload Audio Recording
        </h2>
        <p className="mt-1 text-xs text-slate-500 dark:text-zinc-400">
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
          "flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed px-4 py-9 text-center transition-colors",
          isDragging
            ? "border-blue-500 bg-blue-50 dark:border-[#76E05E] dark:bg-[#76E05E]/10"
            : "border-blue-200 bg-[#F8FBFF] hover:border-blue-400 dark:border-[#25322A] dark:bg-[#060807]/80 dark:hover:border-[#76E05E]/50"
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept="audio/*,video/*"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <UploadCloud className="mb-2.5 h-7 w-7 text-blue-600 dark:text-[#76E05E]" />
        <p className="text-sm font-medium text-slate-800 dark:text-zinc-200">
          Click to browse or drag & drop an audio file
        </p>
        <p className="mt-1 text-[11px] tracking-wide text-slate-500 uppercase dark:text-zinc-500">
          100% Local Inference
        </p>
      </div>

      {selectedFile && (
        <div className="flex items-center justify-between rounded-md border border-blue-200 bg-blue-50/50 px-3 py-2.5 dark:border-[#1E2922] dark:bg-[#060807]">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <FileAudio className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#76E05E]" />
            <div className="truncate">
              <p className="truncate text-sm font-medium text-slate-900 dark:text-zinc-100">
                {selectedFile.name}
              </p>
              <p className="text-xs text-slate-500 dark:text-zinc-500">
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
