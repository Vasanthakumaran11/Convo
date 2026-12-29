import { Link } from "react-router-dom";
import { HexagonHeroBackdrop } from "@/components/audio/HexagonHeroBackdrop";

export function LandingPage() {
  return (
    <div className="relative w-full overflow-x-clip bg-gradient-to-br from-white via-[#F5FAFF] to-[#EBF3FF] text-slate-900 transition-colors dark:bg-[#232524] dark:from-[#2B2D2C] dark:via-[#262827] dark:to-[#1E201F] dark:text-zinc-100">
      {/* Full-page sticky hexagonal background spanning all landing page sections */}
      <div className="pointer-events-none fixed inset-0 z-0">
        <HexagonHeroBackdrop className="h-full w-full" />
      </div>

      {/* 1. Geometric Hexagon Hero */}
      <section className="relative z-10 flex min-h-[calc(100vh-65px)] w-full items-center">

        <div className="relative z-10 mx-auto w-full max-w-7xl px-6 py-16 sm:px-10">
          <div className="max-w-xl space-y-6">
            

            <h1 className="leading-[1.04] tracking-wide uppercase">
              <span className="block text-7xl font-light text-slate-800 sm:text-5xl lg:text-6xl dark:text-zinc-100">
                LOCAL AUDIO
              </span>
              <span className="block text-7xl font-extrabold text-slate-950 sm:text-5xl lg:text-6xl dark:text-white">
                INTELLIGENCE
              </span>
            </h1>

            <p className="max-w-md text-sm leading-relaxed text-slate-600 sm:text-base dark:text-zinc-300">
              Transcribe multilingual speech with Whisper Large V3 Turbo and distinguish
              multiple speakers with pyannote 3.1 — running privately on your own hardware.
            </p>

            <div className="flex flex-wrap items-center gap-4 pt-2">
              <Link
                to="/studio"
                className="rounded-full border-2 border-blue-600 bg-blue-600 px-8 py-3 text-xs font-semibold tracking-[0.14em] text-white uppercase transition-all hover:bg-blue-700 dark:border-[#00FF6A] dark:bg-[#00FF6A] dark:text-[#050806] dark:hover:bg-[#33FF88]"
              >
                OPEN STUDIO
              </Link>
              <a
                href="#capabilities"
                className="rounded-full border-2 border-blue-300 px-7 py-3 text-xs font-semibold tracking-[0.14em] text-blue-700 uppercase transition-all hover:border-blue-600 dark:border-white/70 dark:text-white dark:hover:border-[#00FF6A] dark:hover:text-[#00FF6A]"
              >
                LEARN MORE
              </a>
            </div>
          </div>
        </div>
      </section>


      
    </div>
  );
}
