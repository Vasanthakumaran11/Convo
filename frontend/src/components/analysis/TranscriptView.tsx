import { MessageSquareText } from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import { formatConfidence, formatTimestamp } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { usePlayerStore } from "@/stores/playerStore";
import type { TranscriptSegment } from "@/types/api";

export function TranscriptView({
  segments,
  selectedSpeaker,
}: {
  segments: TranscriptSegment[];
  selectedSpeaker?: string | null;
}) {
  const { currentTime, requestSeek } = usePlayerStore();
  const visibleSegments = selectedSpeaker
    ? segments.filter((s) => s.speaker_label === selectedSpeaker)
    : segments;

  return (
    <Card className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <MessageSquareText className="h-4 w-4 text-blue-600 dark:text-[#76E05E]" />
          <h3 className="text-base font-medium text-slate-900 dark:text-white">
            Synchronized Transcript
          </h3>
        </div>
        <Badge tone="success">Verified Speech ({segments.length})</Badge>
      </div>

      {visibleSegments.length === 0 ? (
        <p className="py-6 text-center text-sm text-slate-500 dark:text-zinc-500">
          No speech segments match the current filter.
        </p>
      ) : (
        <div className="max-h-[460px] space-y-2 overflow-y-auto pr-1">
          {visibleSegments.map((seg) => {
            const isActive = currentTime >= seg.start_time && currentTime <= seg.end_time;
            return (
              <button
                key={seg.id}
                type="button"
                onClick={() => requestSeek(seg.start_time)}
                className={cn(
                  "w-full rounded-md border p-3 text-left transition-colors",
                  isActive
                    ? "border-blue-500 bg-blue-50/80 dark:border-[#76E05E] dark:bg-[#76E05E]/10"
                    : "border-blue-100 bg-[#F8FBFF] hover:border-blue-300 dark:border-[#1A221D] dark:bg-[#060807]/70 dark:hover:border-[#2B3B31]"
                )}
              >
                <div className="mb-1 flex items-center justify-between text-xs text-slate-500 dark:text-zinc-500">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-blue-600 dark:text-[#76E05E]">
                      {formatTimestamp(seg.start_time)} – {formatTimestamp(seg.end_time)}
                    </span>
                    {seg.speaker_label && <Badge tone="info">{seg.speaker_label}</Badge>}
                  </div>
                  <span>Conf: {formatConfidence(seg.confidence)}</span>
                </div>
                <p className="text-sm leading-relaxed text-slate-800 dark:text-zinc-100">
                  {seg.text}
                </p>
              </button>
            );
          })}
        </div>
      )}
    </Card>
  );
}
