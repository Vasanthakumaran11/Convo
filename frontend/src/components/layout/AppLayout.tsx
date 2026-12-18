import { ArrowUpRight, Moon, Sun } from "lucide-react";
import type { ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/primitives";
import { useHealthQuery } from "@/hooks/useAudioQueries";
import { cn } from "@/lib/utils";
import { useThemeStore } from "@/stores/themeStore";

export function AppLayout({ children }: { children: ReactNode }) {
  const { data: health } = useHealthQuery();
  const { theme, toggleTheme } = useThemeStore();
  const navigate = useNavigate();
  const location = useLocation();

  const navItems = [
    { to: "/", label: "Workspace" },
    { to: "/history", label: "History" },
  ];

  const handleAnalyzeClick = () => {
    if (location.pathname !== "/") {
      navigate("/");
      return;
    }
    document.getElementById("upload-studio")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="min-h-screen bg-[#F5F9FF] bg-micro-grid text-slate-900 transition-colors duration-200 dark:bg-[#060807] dark:text-zinc-100">
      <header className="sticky top-0 z-30 border-b border-blue-100 bg-white/85 backdrop-blur-md transition-colors dark:border-[#161D18] dark:bg-[#060807]/90">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-8">
          <NavLink
            to="/"
            className="text-sm font-semibold tracking-[0.28em] text-slate-900 uppercase transition-opacity hover:opacity-85 dark:text-white"
          >
            CONVO <span className="text-blue-600 dark:text-[#76E05E]">AI</span>
          </NavLink>

          <nav className="hidden items-center gap-8 md:flex">
            {navItems.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  cn(
                    "text-xs font-medium tracking-wide transition-colors",
                    isActive
                      ? "text-blue-700 dark:text-white"
                      : "text-slate-500 hover:text-slate-900 dark:text-zinc-500 dark:hover:text-zinc-200"
                  )
                }
              >
                {label}
              </NavLink>
            ))}
            <a
              href="#models-status"
              onClick={(e) => {
                if (location.pathname !== "/") {
                  e.preventDefault();
                  navigate("/");
                }
              }}
              className="text-xs font-medium tracking-wide text-slate-500 transition-colors hover:text-slate-900 dark:text-zinc-500 dark:hover:text-zinc-200"
            >
              Models
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <div className="hidden items-center gap-2 rounded-sm border border-blue-100 bg-blue-50/70 px-2.5 py-1 text-[11px] text-slate-600 sm:flex dark:border-[#1B241E] dark:bg-[#0B0F0C] dark:text-zinc-400">
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  health?.database_ok
                    ? "bg-blue-600 dark:bg-[#76E05E]"
                    : "bg-amber-400"
                )}
              />
              <span>
                {health
                  ? health.cuda_available
                    ? `${health.gpu_name || "CUDA"}`
                    : "Local CPU"
                  : "Connecting"}
              </span>
            </div>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              className="inline-flex h-8 w-8 items-center justify-center rounded-sm border border-blue-200 bg-white text-slate-700 transition-colors hover:border-blue-400 hover:bg-blue-50 dark:border-[#222E26] dark:bg-[#0B0F0C] dark:text-zinc-300 dark:hover:border-[#76E05E]/60 dark:hover:text-[#76E05E]"
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
            </button>

            <Button variant="outline-accent" size="sm" onClick={handleAnalyzeClick}>
              Analyze audio
              <ArrowUpRight className="h-3.5 w-3.5 text-blue-600 dark:text-[#76E05E]" />
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-8">{children}</main>
    </div>
  );
}
