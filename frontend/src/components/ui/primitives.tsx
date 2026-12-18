import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Card({
  className,
  children,
  ...props
}: HTMLAttributes<HTMLDivElement> & { children: ReactNode }) {
  return (
    <div
      className={cn(
        "rounded-lg border border-blue-100 bg-white/95 p-5 shadow-[0_6px_28px_rgba(37,99,235,0.06)] backdrop-blur-sm transition-colors dark:border-[#1B241E] dark:bg-[#0B0F0C]/90 dark:shadow-[0_0_40px_rgba(0,0,0,0.45)]",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "outline-accent" | "ghost" | "danger";
  size?: "sm" | "md";
}) {
  const variants = {
    primary:
      "bg-blue-600 text-white font-semibold hover:bg-blue-500 disabled:bg-blue-300 dark:bg-[#76E05E] dark:text-[#050806] dark:hover:bg-[#89EC72] dark:disabled:bg-[#76E05E]/40",
    secondary:
      "bg-blue-50 text-slate-800 hover:bg-blue-100 border border-blue-200 dark:bg-[#111713] dark:text-zinc-200 dark:hover:bg-[#17201A] dark:border-[#222E26]",
    "outline-accent":
      "bg-white text-slate-900 border border-blue-300 hover:border-blue-500 hover:bg-blue-50 dark:bg-transparent dark:text-zinc-100 dark:border-[#76E05E]/45 dark:hover:border-[#76E05E] dark:hover:bg-[#76E05E]/10",
    ghost:
      "bg-transparent text-slate-600 hover:bg-blue-50 hover:text-slate-900 dark:text-zinc-400 dark:hover:bg-[#121914] dark:hover:text-zinc-100",
    danger: "bg-rose-600 text-white hover:bg-rose-500",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs",
    md: "px-4 py-2.5 text-sm",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-sm font-medium tracking-tight transition-all disabled:cursor-not-allowed disabled:opacity-60",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function Badge({
  tone = "neutral",
  children,
  className,
}: {
  tone?: "neutral" | "success" | "warning" | "error" | "info";
  children: ReactNode;
  className?: string;
}) {
  const tones = {
    neutral:
      "bg-slate-100 text-slate-700 border-slate-200 dark:bg-[#111713] dark:text-zinc-400 dark:border-[#222E26]",
    success:
      "bg-blue-50 text-blue-700 border-blue-200 dark:bg-[#76E05E]/10 dark:text-[#76E05E] dark:border-[#76E05E]/30",
    warning:
      "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800/50",
    error:
      "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800/50",
    info: "bg-sky-50 text-sky-700 border-sky-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800/50",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-sm border px-2.5 py-0.5 text-[11px] font-medium tracking-wide",
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
}

export function ProgressBar({ value }: { value: number }) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-blue-100 dark:bg-[#151D17]">
      <div
        className="h-full rounded-full bg-gradient-to-r from-blue-600 to-sky-400 transition-all duration-300 dark:from-[#45A834] dark:to-[#76E05E] dark:shadow-[0_0_12px_rgba(118,224,94,0.5)]"
        style={{ width: `${clamped}%` }}
      />
    </div>
  );
}
