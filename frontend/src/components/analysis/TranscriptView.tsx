import { GitFork, MessageSquareText } from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import { formatConfidence, formatTimestamp } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { usePlayerStore } from "@/stores/playerStore";
import type {
  OverlapRegion,
  SeparatedTranscriptSegment,
  TranscriptSegment,
} from "@/types/api";

export function TranscriptView({
  segments,
  selectedSpeaker,
  separatedSegments = [],
  overlapRegions = [],
}: {
  segments: TranscriptSegment[];
  selectedSpeaker?: string | null;
  separatedSegments?: SeparatedTranscriptSegment[];
  overlapRegions?: OverlapRegion[];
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

      {(separatedSegments.length > 0 || overlapRegions.length > 0) && (
        <div className="space-y-2 border-t border-blue-100 pt-3 dark:border-[#1A221D]">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-semibold tracking-wider text-slate-700 uppercase dark:text-zinc-300">
              <GitFork className="h-3.5 w-3.5 text-blue-600 dark:text-[#76E05E]" />
              Separated Overlap Streams (SepFormer WSJ02Mix)
            </div>
            <Badge tone="info">{overlapRegions.length} overlap(s)</Badge>
          </div>
          <div className="max-h-[220px] space-y-2 overflow-y-auto pr-1">
            {separatedSegments.map((sseg, idx) => (
              <button
                key={`sep-${sseg.overlap_index}-${idx}`}
                type="button"
                onClick={() => requestSeek(sseg.start_time)}
                className="w-full rounded-md border border-blue-100 bg-[#F8FBFF] p-2.5 text-left transition-colors hover:border-blue-300 dark:border-[#1A221D] dark:bg-[#060807]/70 dark:hover:border-[#2B3B31]"
              >
                <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-zinc-500">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-blue-600 dark:text-[#76E05E]">
                      {formatTimestamp(sseg.start_time)} – {formatTimestamp(sseg.end_time)}
                    </span>
                    <Badge tone={sseg.match_status === "matched" ? "success" : "warning"}>
                      {sseg.match_status === "matched" && sseg.matched_speaker_label
                        ? sseg.matched_speaker_label
                        : `Uncertain (${sseg.stream_name})`}
                    </Badge>
                  </div>
                  <span>Match: {formatConfidence(sseg.match_confidence)}</span>
                </div>
                <p className="text-sm text-slate-800 dark:text-zinc-100">{sseg.text}</p>
              </button>
            ))}
            {overlapRegions
              .filter((r) => r.status !== "eligible")
              .map((reg, idx) => (
                <div
                  key={`ov-ind-${idx}`}
                  onClick={() => requestSeek(reg.start_time)}
                  className="cursor-pointer rounded-md border border-amber-200/70 bg-amber-50/40 p-2.5 text-xs text-slate-700 dark:border-amber-900/40 dark:bg-amber-950/20 dark:text-zinc-300"
                >
                  <span className="font-mono font-medium">
                    {formatTimestamp(reg.start_time)} – {formatTimestamp(reg.end_time)}
                  </span>{" "}
                  · {reg.speaker_labels.join(" + ")} — {reg.reason}
                </div>
              ))}
          </div>
        </div>
      )}
    </Card>
  );
}
