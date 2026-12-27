import { Link } from "react-router-dom";
import { HexagonHeroBackdrop } from "@/components/audio/HexagonHeroBackdrop";

export function LandingPage() {
  return (
    <div className="relative flex min-h-[calc(100vh-65px)] w-full items-center overflow-hidden bg-gradient-to-br from-white via-[#F5FAFF] to-[#EBF3FF] transition-colors dark:bg-[#232524] dark:from-[#2B2D2C] dark:via-[#262827] dark:to-[#1E201F]">
      <HexagonHeroBackdrop />

      <div className="relative z-10 mx-auto w-full max-w-7xl px-6 py-16 sm:px-10">
        <div className="max-w-xl space-y-6">
          <h1 className="leading-[1.04] tracking-wide uppercase">
            <span className="block text-4xl font-light text-slate-800 sm:text-5xl lg:text-6xl dark:text-zinc-100">
              LOCAL AUDIO
            </span>
            <span className="block text-4xl font-extrabold text-slate-950 sm:text-5xl lg:text-6xl dark:text-white">
              INTELLIGENCE
            </span>
          </h1>

          <p className="max-w-md text-sm leading-relaxed text-slate-600 sm:text-base dark:text-zinc-300">
            Transcribe multilingual speech with Whisper Large V3 Turbo, distinguish
            multiple speakers locally, and understand acoustic context with
            Eureka-Audio-Instruct on your own hardware.
          </p>

          <div className="flex flex-wrap items-center gap-4 pt-2">
            <Link
              to="/studio"
              className="rounded-full border-2 border-blue-600 px-8 py-3 text-xs font-semibold tracking-[0.14em] text-blue-700 uppercase transition-all hover:bg-blue-600 hover:text-white dark:border-white dark:text-white dark:hover:border-[#00FF6A] dark:hover:bg-[#00FF6A] dark:hover:text-[#050806]"
            >
              OPEN STUDIO
            </Link>
            <Link
              to="/history"
              className="rounded-full border border-blue-200 px-6 py-3 text-xs font-medium tracking-[0.14em] text-slate-600 uppercase transition-colors hover:border-blue-400 hover:text-slate-900 dark:border-white/20 dark:text-zinc-300 dark:hover:border-white/50 dark:hover:text-white"
            >
              VIEW HISTORY
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
