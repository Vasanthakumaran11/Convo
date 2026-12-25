import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { SpeakerTimeline } from "@/components/analysis/SpeakerTimeline";
import { TranscriptView } from "@/components/analysis/TranscriptView";
import { WaveformPlayer } from "@/components/audio/WaveformPlayer";
import { Button, Card } from "@/components/ui/primitives";
import { useJobQuery, useReportQuery } from "@/hooks/useAudioQueries";
import { apiClient } from "@/lib/api-client";

export function SpeakersPage() {
  const { audioId, jobId } = useParams<{ audioId: string; jobId: string }>();
  const [selectedSpeaker, setSelectedSpeaker] = useState<string | null>(null);

  const { data: job } = useJobQuery(jobId);
  const { data: report, isLoading } = useReportQuery(jobId, job?.status);

  if (!audioId || !jobId) {
    return <p className="text-slate-500 dark:text-zinc-400">Invalid speaker analysis route.</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to={`/analysis/${audioId}/${jobId}`}>
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Back to Analysis
          </Button>
        </Link>
        <h1 className="text-lg font-semibold text-slate-900 dark:text-white">
          Detailed Speaker Diarization & Timelines
        </h1>
      </div>

      <WaveformPlayer
        audioUrl={apiClient.getAudioStreamUrl(audioId)}
        filename={report?.original_filename || "Audio Recording"}
      />

      {isLoading ? (
        <Card>
          <p className="text-sm text-slate-500 dark:text-zinc-400">Loading speaker timelines…</p>
        </Card>
      ) : report && report.speakers.length > 0 ? (
        <div className="space-y-6">
          <SpeakerTimeline
            jobId={jobId}
            durationSeconds={report.duration_seconds || 0}
            speakers={report.speakers}
            turns={report.speaker_turns || []}
            selectedSpeaker={selectedSpeaker}
            onSelectSpeaker={setSelectedSpeaker}
          />

          <TranscriptView
            segments={report.segments}
            selectedSpeaker={selectedSpeaker}
          />
        </div>
      ) : (
        <Card>
          <p className="text-sm text-slate-500 dark:text-zinc-400">
            No speakers were detected or diarization was disabled for this recording.
          </p>
        </Card>
      )}
    </div>
  );
}
