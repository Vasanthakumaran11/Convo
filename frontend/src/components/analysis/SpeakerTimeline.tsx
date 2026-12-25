import { useQueryClient } from "@tanstack/react-query";
import { Check, Pencil, Users } from "lucide-react";
import { useState } from "react";
import { Badge, Card } from "@/components/ui/primitives";
import { apiClient } from "@/lib/api-client";
import { formatTimestamp } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { usePlayerStore } from "@/stores/playerStore";
import type { SpeakerSummary, SpeakerTurn } from "@/types/api";

const SPEAKER_COLORS = [
  "bg-[#76E05E]",
  "bg-sky-400",
  "bg-amber-400",
  "bg-violet-400",
  "bg-rose-400",
  "bg-teal-400",
];

interface SpeakerTimelineProps {
  jobId: string;
  durationSeconds: number;
  speakers: SpeakerSummary[];
  turns: SpeakerTurn[];
  selectedSpeaker: string | null;
  onSelectSpeaker: (speakerLabel: string | null) => void;
}

export function SpeakerTimeline({
  jobId,
  durationSeconds,
  speakers,
  turns,
  selectedSpeaker,
  onSelectSpeaker,
}: SpeakerTimelineProps) {
  const queryClient = useQueryClient();
  const { currentTime, requestSeek } = usePlayerStore();
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftName, setDraftName] = useState<string>("");

  if (speakers.length === 0) {
    return null;
  }

  const totalDur = Math.max(
    durationSeconds || 0,
    turns.reduce((acc, t) => Math.max(acc, t.end_time), 0),
    1
  );

  const handleSaveName = async (speakerId: string) => {
    const trimmed = draftName.trim();
    if (!trimmed) {
      setEditingId(null);
      return;
    }
    try {
      await apiClient.renameSpeaker(jobId, speakerId, trimmed);
      await queryClient.invalidateQueries({ queryKey: ["report", jobId] });
    } finally {
      setEditingId(null);
    }
  };

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Users className="h-4 w-4 text-blue-600 dark:text-[#76E05E]" />
          <h3 className="text-base font-medium text-slate-900 dark:text-white">
            Speaker Diarization & Timelines
          </h3>
        </div>
        <Badge tone="success">{speakers.length} Speakers Detected</Badge>
      </div>

      {/* Speaker Filter & Rename Chips */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => onSelectSpeaker(null)}
          className={cn(
            "rounded-sm border px-2.5 py-1 text-xs font-medium transition-colors",
            selectedSpeaker === null
              ? "border-blue-600 bg-blue-600 text-white dark:border-[#76E05E] dark:bg-[#76E05E] dark:text-[#050806]"
              : "border-blue-200 bg-white text-slate-700 hover:bg-blue-50 dark:border-[#222E26] dark:bg-[#0B0F0C] dark:text-zinc-300"
          )}
        >
          All Speakers
        </button>

        {speakers.map((spk, idx) => {
          const display = spk.display_name || spk.speaker_label;
          const colorCls = SPEAKER_COLORS[idx % SPEAKER_COLORS.length];
          const isSelected = selectedSpeaker === display || selectedSpeaker === spk.speaker_label;

          return (
            <div
              key={spk.id}
              className={cn(
                "inline-flex items-center gap-2 rounded-sm border px-2.5 py-1 text-xs transition-colors",
                isSelected
                  ? "border-blue-600 bg-blue-50 text-slate-900 dark:border-[#76E05E] dark:bg-[#76E05E]/15 dark:text-white"
                  : "border-blue-100 bg-[#F8FBFF] text-slate-700 dark:border-[#1D2720] dark:bg-[#060807] dark:text-zinc-300"
              )}
            >
              <span className={cn("h-2 w-2 rounded-full", colorCls)} />

              {editingId === spk.id ? (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleSaveName(spk.id);
                  }}
                  className="inline-flex items-center gap-1"
                >
                  <input
                    type="text"
                    value={draftName}
                    onChange={(e) => setDraftName(e.target.value)}
                    autoFocus
                    className="w-24 rounded-sm border border-blue-300 bg-white px-1.5 py-0.5 text-xs text-slate-900 focus:outline-none dark:border-[#76E05E] dark:bg-[#0B0F0C] dark:text-white"
                  />
                  <button type="submit" aria-label="Save speaker name">
                    <Check className="h-3.5 w-3.5 text-blue-600 dark:text-[#76E05E]" />
                  </button>
                </form>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => onSelectSpeaker(isSelected ? null : display)}
                    className="font-medium"
                  >
                    {display} · {spk.percentage}% ({formatTimestamp(spk.total_duration_seconds)})
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingId(spk.id);
                      setDraftName(display);
                    }}
                    aria-label={`Rename ${display}`}
                    className="text-slate-400 hover:text-slate-700 dark:text-zinc-500 dark:hover:text-zinc-200"
                  >
                    <Pencil className="h-3 w-3" />
                  </button>
                </>
              )}
            </div>
          );
        })}
      </div>

      {/* Per-Speaker Horizontal Tracks */}
      <div className="space-y-2.5 pt-1">
        {speakers.map((spk, idx) => {
          const display = spk.display_name || spk.speaker_label;
          const spkTurns = turns.filter((t) => t.speaker_label === spk.speaker_label);
          const colorCls = SPEAKER_COLORS[idx % SPEAKER_COLORS.length];

          return (
            <div key={spk.id} className="space-y-1">
              <div className="flex items-center justify-between text-[11px] text-slate-600 dark:text-zinc-400">
                <span className="font-medium text-slate-800 dark:text-zinc-200">{display}</span>
                <span className="font-mono">{spk.segment_count} turns</span>
              </div>

              <div className="relative h-6 w-full overflow-hidden rounded-sm border border-blue-100 bg-[#F8FBFF] dark:border-[#1A221D] dark:bg-[#060807]">
                {/* Current playback playhead */}
                <div
                  className="pointer-events-none absolute top-0 bottom-0 z-10 w-0.5 bg-slate-900/60 dark:bg-white/70"
                  style={{ left: `${Math.min(100, (currentTime / totalDur) * 100)}%` }}
                />

                {spkTurns.map((turn, tIdx) => {
                  const leftPct = (turn.start_time / totalDur) * 100;
                  const widthPct = Math.max(0.8, ((turn.end_time - turn.start_time) / totalDur) * 100);
                  return (
                    <button
                      key={`${spk.id}-${tIdx}`}
                      type="button"
                      title={`${display}: ${formatTimestamp(turn.start_time)} - ${formatTimestamp(turn.end_time)}`}
                      onClick={() => requestSeek(turn.start_time)}
                      className={cn(
                        "absolute top-1 bottom-1 rounded-[2px] opacity-85 transition-opacity hover:opacity-100",
                        colorCls
                      )}
                      style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                    />
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
