import { useEffect, useState } from "react";
import type { JobProgressEvent } from "@/types/api";

function buildWsUrl(jobId: string): string {
  const configured = import.meta.env.VITE_WS_BASE_URL;
  if (configured) {
    return `${configured.replace(/\/$/, "")}/jobs/${jobId}`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/jobs/${jobId}`;
}

export function useJobWebSocket(jobId: string | undefined, enabled: boolean) {
  const [progressEvent, setProgressEvent] = useState<JobProgressEvent | null>(null);

  useEffect(() => {
    if (!jobId || !enabled) return;

    const ws = new WebSocket(buildWsUrl(jobId));
    ws.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data) as JobProgressEvent;
        setProgressEvent(parsed);
      } catch {
        // ignore malformed frames
      }
    };

    return () => {
      ws.close();
    };
  }, [jobId, enabled]);

  return progressEvent;
}
