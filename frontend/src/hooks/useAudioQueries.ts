import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";

export function useHealthQuery() {
  return useQuery({
    queryKey: ["health"],
    queryFn: apiClient.getHealth,
    refetchInterval: 30_000,
  });
}

export function useModelsHealthQuery() {
  return useQuery({
    queryKey: ["health", "models"],
    queryFn: apiClient.getModelsHealth,
    refetchInterval: 15_000,
  });
}

export function useAudioListQuery() {
  return useQuery({
    queryKey: ["audio", "list"],
    queryFn: apiClient.listAudio,
  });
}

export function useJobQuery(jobId: string | undefined) {
  return useQuery({
    queryKey: ["job", jobId],
    queryFn: () => apiClient.getJob(jobId!),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (!status || status === "completed" || status === "failed" || status === "cancelled") {
        return false;
      }
      return 2000;
    },
  });
}

export function useReportQuery(jobId: string | undefined, jobStatus?: string) {
  return useQuery({
    queryKey: ["report", jobId],
    queryFn: () => apiClient.getReportByJob(jobId!),
    enabled: Boolean(jobId) && jobStatus === "completed",
  });
}

export function useDeleteAudioMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: apiClient.deleteAudio,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["audio", "list"] });
    },
  });
}
