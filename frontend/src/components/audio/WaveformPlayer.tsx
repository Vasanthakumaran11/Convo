import { Pause, Play } from "lucide-react";
import { useEffect, useRef } from "react";
import WaveSurfer from "wavesurfer.js";
import { Button, Card } from "@/components/ui/primitives";
import { formatTimestamp } from "@/lib/formatters";
import { usePlayerStore } from "@/stores/playerStore";
import { useThemeStore } from "@/stores/themeStore";

interface WaveformPlayerProps {
  audioUrl: string;
  filename: string;
}

export function WaveformPlayer({ audioUrl, filename }: WaveformPlayerProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const wavesurferRef = useRef<WaveSurfer | null>(null);
  const theme = useThemeStore((s) => s.theme);

  const {
    currentTime,
    duration,
    isPlaying,
    seekTarget,
    setCurrentTime,
    setDuration,
    setIsPlaying,
    clearSeekTarget,
    reset,
  } = usePlayerStore();

  useEffect(() => {
    if (!containerRef.current) return;
    reset();

    const isDark = theme === "dark";
    const ws = WaveSurfer.create({
      container: containerRef.current,
      waveColor: isDark ? "#2C3B31" : "#BFDBFE",
      progressColor: isDark ? "#76E05E" : "#2563EB",
      cursorColor: isDark ? "#A9F596" : "#0284C7",
      barWidth: 2,
      barGap: 2,
      barRadius: 2,
      height: 76,
      normalize: true,
    });

    ws.load(audioUrl);
    ws.on("ready", () => setDuration(ws.getDuration()));
    ws.on("audioprocess", () => setCurrentTime(ws.getCurrentTime()));
    ws.on("seeking", () => setCurrentTime(ws.getCurrentTime()));
    ws.on("play", () => setIsPlaying(true));
    ws.on("pause", () => setIsPlaying(false));
    ws.on("finish", () => setIsPlaying(false));

    wavesurferRef.current = ws;
    return () => {
      ws.destroy();
      wavesurferRef.current = null;
    };
  }, [audioUrl, reset, setCurrentTime, setDuration, setIsPlaying]);

  // Update waveform colors live when user toggles theme
  useEffect(() => {
    if (!wavesurferRef.current) return;
    const isDark = theme === "dark";
    wavesurferRef.current.setOptions({
      waveColor: isDark ? "#2C3B31" : "#BFDBFE",
      progressColor: isDark ? "#76E05E" : "#2563EB",
      cursorColor: isDark ? "#A9F596" : "#0284C7",
    });
  }, [theme]);

  useEffect(() => {
    if (seekTarget !== null && wavesurferRef.current && duration > 0) {
      wavesurferRef.current.seekTo(Math.min(1, Math.max(0, seekTarget / duration)));
      clearSeekTarget();
    }
  }, [seekTarget, duration, clearSeekTarget]);

  const togglePlay = () => {
    wavesurferRef.current?.playPause();
  };

  return (
    <Card className="space-y-3">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-medium text-slate-900 dark:text-white">{filename}</h3>
          <p className="text-xs text-slate-500 dark:text-zinc-500">
            Click anywhere on the waveform or transcript segments to seek
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="font-mono text-xs text-slate-700 dark:text-zinc-300">
            {formatTimestamp(currentTime)} / {formatTimestamp(duration)}
          </span>
          <Button onClick={togglePlay} size="sm">
            {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {isPlaying ? "Pause" : "Play"}
          </Button>
        </div>
      </div>

      <div
        ref={containerRef}
        className="w-full rounded-md border border-blue-100 bg-[#F8FBFF] p-2.5 dark:border-[#17201A] dark:bg-[#060807]"
      />
    </Card>
  );
}
