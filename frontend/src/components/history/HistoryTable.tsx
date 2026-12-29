import { ArrowUpRight, Trash2 } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { formatFileSize, formatTimestamp } from "@/lib/formatters";
import type { AudioFileItem } from "@/types/api";

interface HistoryTableProps {
  items: AudioFileItem[];
  onDelete: (audioId: string) => void;
  isDeleting: boolean;
}

export function HistoryTable({ items, onDelete, isDeleting }: HistoryTableProps) {
  const statusTone = (status?: string | null) => {
    if (status === "completed") return "success";
    if (status === "failed") return "error";
    if (status) return "info";
    return "neutral";
  };

  return (
    <Card className="overflow-hidden p-0 dark:border-[#00FF6A]/25 dark:bg-gradient-to-br dark:from-[#171E19] dark:to-[#101512] dark:shadow-[0_0_24px_rgba(0,255,106,0.06)]">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-base">
          <thead className="border-b border-blue-100 bg-blue-50/70 text-xs font-semibold tracking-wider text-slate-600 uppercase dark:border-[#00FF6A]/20 dark:bg-[#0D130F] dark:text-[#00FF6A]">
            <tr>
              <th className="px-5 py-4">Recording</th>
              <th className="px-5 py-4">Source</th>
              <th className="px-5 py-4">Duration</th>
              <th className="px-5 py-4">Size</th>
              <th className="px-5 py-4">Status</th>
              <th className="px-5 py-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-blue-50 dark:divide-[#00FF6A]/10">
            {items.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-5 py-12 text-center text-base text-slate-500 dark:text-zinc-400">
                  No audio recordings uploaded yet.
                </td>
              </tr>
            ) : (
              items.map((item) => (
                <tr
                  key={item.id}
                  className="transition-colors hover:bg-blue-50/50 dark:hover:bg-[#00FF6A]/[0.05]"
                >
                  <td className="px-5 py-4 font-medium text-slate-900 dark:text-white">
                    {item.original_filename}
                  </td>
                  <td className="px-5 py-4 capitalize text-slate-600 dark:text-zinc-300">
                    {item.source_type}
                  </td>
                  <td className="px-5 py-4 font-mono text-slate-700 dark:text-zinc-200">
                    {formatTimestamp(item.duration_seconds)}
                  </td>
                  <td className="px-5 py-4 text-slate-500 dark:text-zinc-400">
                    {formatFileSize(item.file_size_bytes)}
                  </td>
                  <td className="px-5 py-4">
                    <Badge tone={statusTone(item.latest_job_status)}>
                      {item.latest_job_status || "uploaded"}
                    </Badge>
                  </td>
                  <td className="px-5 py-4 text-right">
                    <div className="inline-flex items-center gap-2">
                      {item.latest_job_id && (
                        <Link to={`/analysis/${item.id}/${item.latest_job_id}`}>
                          <Button
                            size="sm"
                            variant="secondary"
                            className="dark:border-[#00FF6A]/30 dark:bg-[#0D130F] dark:text-zinc-100 dark:hover:border-[#00FF6A]/70 dark:hover:text-[#00FF6A]"
                          >
                            View <ArrowUpRight className="h-3.5 w-3.5 text-blue-600 dark:text-[#00FF6A]" />
                          </Button>
                        </Link>
                      )}
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={isDeleting}
                        onClick={() => onDelete(item.id)}
                        aria-label={`Delete ${item.original_filename}`}
                      >
                        <Trash2 className="h-4 w-4 text-rose-500 dark:text-rose-400" />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
