import { ArrowLeft, Users } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { AudioInsightsPanel } from "@/components/analysis/AudioInsightsPanel";
import { JobProgressBanner } from "@/components/analysis/JobProgressBanner";
import { TranscriptView } from "@/components/analysis/TranscriptView";
import { UnifiedTimeline } from "@/components/analysis/UnifiedTimeline";
import { WaveformPlayer } from "@/components/audio/WaveformPlayer";
import { Button } from "@/components/ui/primitives";
import { useJobQuery, useReportQuery } from "@/hooks/useAudioQueries";
import { useJobWebSocket } from "@/hooks/useJobWebSocket";
import { apiClient } from "@/lib/api-client";

export function AnalysisPage() {
  const { audioId, jobId } = useParams<{ audioId: string; jobId: string }>();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<"transcript" | "timeline">("transcript");
  const [isAborting, setIsAborting] = useState(false);

  const { data: job } = useJobQuery(jobId);
  const isRunning = Boolean(
    job && job.status !== "completed" && job.status !== "failed" && job.status !== "cancelled"
  );
  const wsEvent = useJobWebSocket(jobId, isRunning);

  const handleAbort = async () => {
    if (!jobId || isAborting) return;
    setIsAborting(true);
    try {
      await apiClient.cancelJob(jobId);
      await queryClient.invalidateQueries({ queryKey: ["job", jobId] });
    } finally {
      setIsAborting(false);
    }
  };

  const effectiveStatus = wsEvent?.status || job?.status || "queued";
  const effectiveProgress = wsEvent?.progress_percent ?? job?.progress_percent ?? 0;
  const effectiveStage = wsEvent?.current_stage || job?.current_stage || "queued";
  const effectiveMessage = wsEvent?.message ?? job?.status_message;
  const effectiveError = wsEvent?.error ?? job?.error_message;

  const { data: report } = useReportQuery(jobId, effectiveStatus);

  if (!audioId || !jobId) {
    return <p className="text-slate-400">Invalid analysis route.</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link to="/studio">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Back to Studio
          </Button>
        </Link>
      </div>

      <JobProgressBanner
        status={effectiveStatus}
        progressPercent={effectiveProgress}
        currentStage={effectiveStage}
        message={effectiveMessage}
        error={effectiveError}
        onAbort={handleAbort}
        isAborting={isAborting}
      />

      <WaveformPlayer
        audioUrl={apiClient.getAudioStreamUrl(audioId)}
        filename={report?.original_filename || "Audio Recording"}
      />

      {report && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex gap-2">
                <Button
                  variant={activeTab === "transcript" ? "primary" : "secondary"}
                  size="sm"
                  onClick={() => setActiveTab("transcript")}
                >
                  Synchronized Transcript
                </Button>
                <Button
                  variant={activeTab === "timeline" ? "primary" : "secondary"}
                  size="sm"
                  onClick={() => setActiveTab("timeline")}
                >
                  Unified Timeline
                </Button>
              </div>

              {report.speakers && report.speakers.length > 0 && (
                <Link to={`/analysis/${audioId}/${jobId}/speakers`}>
                  <Button variant="outline-accent" size="sm">
                    <Users className="h-3.5 w-3.5 text-blue-600 dark:text-[#76E05E]" />
                    Speaker Timelines ({report.speakers.length})
                  </Button>
                </Link>
              )}
            </div>

            {activeTab === "transcript" ? (
              <TranscriptView
                segments={report.segments}
                separatedSegments={report.separated_segments}
                overlapRegions={report.overlap_regions}
              />
            ) : (
              <UnifiedTimeline entries={report.timeline} />
            )}
          </div>

          <div className="lg:col-span-5">
            <AudioInsightsPanel report={report} />
          </div>
        </div>
      )}
    </div>
  );
}
