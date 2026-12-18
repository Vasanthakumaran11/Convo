import { HistoryTable } from "@/components/history/HistoryTable";
import { useAudioListQuery, useDeleteAudioMutation } from "@/hooks/useAudioQueries";

export function HistoryPage() {
  const { data, isLoading } = useAudioListQuery();
  const deleteMutation = useDeleteAudioMutation();

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
          Analysis History
        </h1>
        <p className="text-sm text-slate-600 dark:text-zinc-400">
          Browse previously uploaded or recorded audio files and open their reports.
        </p>
      </div>

      {isLoading ? (
        <p className="text-sm text-slate-500 dark:text-zinc-400">Loading recordings…</p>
      ) : (
        <HistoryTable
          items={data?.items || []}
          onDelete={(id) => deleteMutation.mutate(id)}
          isDeleting={deleteMutation.isPending}
        />
      )}
    </div>
  );
}
