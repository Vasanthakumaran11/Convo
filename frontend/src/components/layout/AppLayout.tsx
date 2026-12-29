import { Moon, Sun } from "lucide-react";
import type { ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { cn } from "@/lib/utils";
import { useThemeStore } from "@/stores/themeStore";

export function AppLayout({ children }: { children: ReactNode }) {
  const { theme, toggleTheme } = useThemeStore();
  const navigate = useNavigate();
  const location = useLocation();
  const isLanding = location.pathname === "/";

  const navItems = [
    { to: "/", label: "HOME", end: true },
    { to: "/studio", label: "STUDIO", end: false },
    { to: "/history", label: "HISTORY", end: false },
  ];

  return (
    <div className="min-h-screen bg-[#F5F9FF] text-slate-900 transition-colors duration-200 dark:bg-[#232524] dark:text-zinc-100">
      <header className="sticky top-0 z-30 border-b-2 border-blue-200/90 bg-white/95 shadow-sm backdrop-blur-md transition-colors dark:border-[#00FF6A]/20 dark:bg-[#121513]/95 dark:shadow-none">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-5 sm:px-8">
          <NavLink
            to="/"
            className="text-base font-bold tracking-[0.22em] text-slate-900 uppercase transition-opacity hover:opacity-85 sm:text-lg dark:text-white"
          >
            CONVO <span className="text-blue-600 dark:text-[#00FF6A]">AI</span>
          </NavLink>

          <nav className="hidden items-center gap-10 md:flex">
            {navItems.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  cn(
                    "text-sm font-semibold tracking-[0.16em] uppercase transition-colors",
                    isActive
                      ? "text-blue-700 dark:text-[#00FF6A]"
                      : "text-slate-600 hover:text-slate-900 dark:text-zinc-300 dark:hover:text-white"
                  )
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-3.5">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-blue-200 bg-white text-slate-700 transition-colors hover:border-blue-400 hover:bg-blue-50 dark:border-white/25 dark:bg-transparent dark:text-zinc-200 dark:hover:border-[#00FF6A] dark:hover:text-[#00FF6A]"
            >
              {theme === "dark" ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
            </button>

            <button
              type="button"
              onClick={() => navigate("/studio")}
              className="rounded-full border-2 border-blue-600 px-6 py-2 text-xs font-semibold tracking-[0.12em] text-blue-700 uppercase transition-all hover:bg-blue-600 hover:text-white sm:text-sm dark:border-white dark:text-white dark:hover:border-[#00FF6A] dark:hover:bg-[#00FF6A] dark:hover:text-[#050806]"
            >
              GET STARTED
            </button>
          </div>
        </div>
      </header>

      {isLanding ? (
        <main className="w-full">{children}</main>
      ) : (
        <main className="mx-auto max-w-7xl px-4 py-8 sm:px-8">{children}</main>
      )}
    </div>
  );
}
