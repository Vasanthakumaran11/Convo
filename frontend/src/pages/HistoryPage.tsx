import { HistoryTable } from "@/components/history/HistoryTable";
import { Card } from "@/components/ui/primitives";
import { useAudioListQuery, useDeleteAudioMutation } from "@/hooks/useAudioQueries";

export function HistoryPage() {
  const { data, isLoading } = useAudioListQuery();
  const deleteMutation = useDeleteAudioMutation();

  return (
    <div className="space-y-8 rounded-2xl p-1 sm:p-2 dark:bg-gradient-to-br dark:from-[#232825]/70 dark:via-[#1C211E]/60 dark:to-[#151816]/70">
      <div className="border-l-2 border-blue-600 pl-4 dark:border-[#00FF6A]">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
          Analysis <span className="text-blue-600 dark:text-[#00FF6A]">History</span>
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-zinc-300">
          Browse previously uploaded or recorded audio files and open their reports.
        </p>
      </div>

      {isLoading ? (
        <Card className="p-6 text-base text-slate-600 dark:border-[#00FF6A]/25 dark:bg-gradient-to-br dark:from-[#171E19] dark:to-[#101512] dark:text-zinc-300 dark:shadow-[0_0_24px_rgba(0,255,106,0.06)]">
          Loading recordings…
        </Card>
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
