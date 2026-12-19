import { Download, Globe, Sparkles } from "lucide-react";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { apiClient } from "@/lib/api-client";
import type { AnalysisReport } from "@/types/api";

export function AudioInsightsPanel({ report }: { report: AnalysisReport }) {
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-blue-600 dark:text-[#76E05E]" />
          <h3 className="text-base font-medium text-slate-900 dark:text-white">
            Audio Intelligence Summary
          </h3>
        </div>
        <Badge tone="info">
          <Globe className="h-3 w-3" />
          Lang: {report.detected_language || "unknown"} (
          {report.language_probability != null
            ? `${Math.round(report.language_probability * 100)}%`
            : "N/A"}
          )
        </Badge>
      </div>

      <p className="text-sm leading-relaxed text-slate-700 dark:text-zinc-200">
        {report.summary}
      </p>

      <div className="rounded-md border border-blue-100 bg-blue-50/50 p-3.5 dark:border-[#243227] dark:bg-[#060807]">
        <div className="mb-1.5 flex items-center justify-between">
          <span className="text-[11px] font-semibold tracking-wider text-blue-700 uppercase dark:text-[#76E05E]">
            Eureka-Audio-Instruct Acoustic Understanding (Inferred)
          </span>
          <Badge tone="warning">Model Interpretation</Badge>
        </div>
        <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700 dark:text-zinc-300">
          {report.audio_description}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2.5 pt-1">
        {(["txt", "json"] as const).map((fmt) => (
          <a
            key={fmt}
            href={apiClient.getExportUrl(report.job_id, fmt)}
            target="_blank"
            rel="noreferrer"
          >
            <Button variant="secondary" size="sm">
              <Download className="h-3.5 w-3.5 text-blue-600 dark:text-[#76E05E]" />
              Download {fmt.toUpperCase()}
            </Button>
          </a>
        ))}
      </div>
    </Card>
  );
}
