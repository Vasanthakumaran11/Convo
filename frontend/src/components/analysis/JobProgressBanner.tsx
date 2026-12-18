import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { Badge, Card, ProgressBar } from "@/components/ui/primitives";

interface JobProgressBannerProps {
  status: string;
  progressPercent: number;
  currentStage: string;
  message?: string | null;
  error?: string | null;
}

export function JobProgressBanner({
  status,
  progressPercent,
  currentStage,
  message,
  error,
}: JobProgressBannerProps) {
  const isFailed = status === "failed";
  const isCompleted = status === "completed";

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          {isFailed ? (
            <AlertCircle className="h-5 w-5 text-rose-500 dark:text-rose-400" />
          ) : isCompleted ? (
            <CheckCircle2 className="h-5 w-5 text-blue-600 dark:text-[#76E05E]" />
          ) : (
            <Loader2 className="h-5 w-5 animate-spin text-blue-600 dark:text-[#76E05E]" />
          )}
          <div>
            <p className="text-sm font-medium text-slate-900 dark:text-white">
              {message || `Stage: ${currentStage}`}
            </p>
            {error && <p className="mt-0.5 text-xs text-rose-600 dark:text-rose-400">{error}</p>}
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <Badge tone={isFailed ? "error" : isCompleted ? "success" : "info"}>
            {status.toUpperCase()}
          </Badge>
          <span className="font-mono text-xs text-slate-700 dark:text-zinc-300">
            {Math.round(progressPercent)}%
          </span>
        </div>
      </div>

      <ProgressBar value={progressPercent} />
    </Card>
  );
}
