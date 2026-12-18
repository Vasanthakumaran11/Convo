import { Clock, Sparkles, Volume2 } from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import { formatTimestamp } from "@/lib/formatters";
import { usePlayerStore } from "@/stores/playerStore";
import type { TimelineEntry } from "@/types/api";

export function UnifiedTimeline({ entries }: { entries: TimelineEntry[] }) {
  const { requestSeek } = usePlayerStore();

  return (
    <Card className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Clock className="h-4 w-4 text-blue-600 dark:text-[#76E05E]" />
          <h3 className="text-base font-medium text-slate-900 dark:text-white">
            Unified Audio Timeline
          </h3>
        </div>
        <span className="text-xs text-slate-500 dark:text-zinc-500">
          Supports overlapping speech & acoustic events
        </span>
      </div>

      {entries.length === 0 ? (
        <p className="py-6 text-center text-sm text-slate-500 dark:text-zinc-500">
          No timeline entries available.
        </p>
      ) : (
        <div className="max-h-[420px] space-y-2 overflow-y-auto pr-1">
          {entries.map((entry) => {
            const isVerified = entry.source_type === "verified_detection";
            return (
              <div
                key={entry.id}
                onClick={() => requestSeek(entry.start_time)}
                className="cursor-pointer rounded-md border border-blue-100 bg-[#F8FBFF] p-3 transition-colors hover:border-blue-300 dark:border-[#1A221D] dark:bg-[#060807]/70 dark:hover:border-[#2B3B31]"
              >
                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-blue-600 dark:text-[#76E05E]">
                      {formatTimestamp(entry.start_time)}–{formatTimestamp(entry.end_time)}
                    </span>
                    <Badge tone={entry.entry_type === "speech" ? "info" : "warning"}>
                      {entry.entry_type === "speech" ? (
                        <Volume2 className="h-3 w-3" />
                      ) : (
                        <Sparkles className="h-3 w-3" />
                      )}
                      {entry.label}
                    </Badge>
                  </div>
                  <Badge tone={isVerified ? "success" : "neutral"}>
                    {isVerified ? "Verified Detection" : "Model Interpretation"}
                  </Badge>
                </div>
                <p className="text-sm text-slate-800 dark:text-zinc-200">{entry.content}</p>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}
