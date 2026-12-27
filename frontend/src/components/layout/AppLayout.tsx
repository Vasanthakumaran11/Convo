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
      <header className="sticky top-0 z-30 border-b border-blue-100/80 bg-white/85 backdrop-blur-md transition-colors dark:border-white/5 dark:bg-[#262827]/90">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-8">
          <NavLink
            to="/"
            className="text-sm font-bold tracking-[0.22em] text-slate-900 uppercase transition-opacity hover:opacity-85 dark:text-white"
          >
            CONVO <span className="text-blue-600 dark:text-[#00FF6A]">AI</span>
          </NavLink>

          <nav className="hidden items-center gap-8 md:flex">
            {navItems.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  cn(
                    "text-xs font-medium tracking-[0.16em] uppercase transition-colors",
                    isActive
                      ? "text-blue-700 dark:text-white"
                      : "text-slate-500 hover:text-slate-900 dark:text-zinc-400 dark:hover:text-white"
                  )
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-blue-200 bg-white text-slate-700 transition-colors hover:border-blue-400 hover:bg-blue-50 dark:border-white/25 dark:bg-transparent dark:text-zinc-200 dark:hover:border-[#00FF6A] dark:hover:text-[#00FF6A]"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <button
              type="button"
              onClick={() => navigate("/studio")}
              className="rounded-full border-2 border-blue-600 px-5 py-1.5 text-xs font-semibold tracking-[0.12em] text-blue-700 uppercase transition-all hover:bg-blue-600 hover:text-white dark:border-white dark:text-white dark:hover:border-[#00FF6A] dark:hover:bg-[#00FF6A] dark:hover:text-[#050806]"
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
