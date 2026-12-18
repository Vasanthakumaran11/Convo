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
    <Card className="overflow-hidden p-0">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-blue-100 bg-blue-50/70 text-[11px] tracking-wider text-slate-500 uppercase dark:border-[#1A221D] dark:bg-[#090D0A] dark:text-zinc-500">
            <tr>
              <th className="px-4 py-3">Recording</th>
              <th className="px-4 py-3">Source</th>
              <th className="px-4 py-3">Duration</th>
              <th className="px-4 py-3">Size</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-blue-50 dark:divide-[#151C17]">
            {items.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-500 dark:text-zinc-500">
                  No audio recordings uploaded yet.
                </td>
              </tr>
            ) : (
              items.map((item) => (
                <tr
                  key={item.id}
                  className="transition-colors hover:bg-blue-50/50 dark:hover:bg-[#0E1410]"
                >
                  <td className="px-4 py-3 font-medium text-slate-900 dark:text-white">
                    {item.original_filename}
                  </td>
                  <td className="px-4 py-3 capitalize text-slate-600 dark:text-zinc-400">
                    {item.source_type}
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-700 dark:text-zinc-300">
                    {formatTimestamp(item.duration_seconds)}
                  </td>
                  <td className="px-4 py-3 text-slate-500 dark:text-zinc-500">
                    {formatFileSize(item.file_size_bytes)}
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={statusTone(item.latest_job_status)}>
                      {item.latest_job_status || "uploaded"}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      {item.latest_job_id && (
                        <Link to={`/analysis/${item.id}/${item.latest_job_id}`}>
                          <Button size="sm" variant="secondary">
                            View <ArrowUpRight className="h-3.5 w-3.5 text-blue-600 dark:text-[#76E05E]" />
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
