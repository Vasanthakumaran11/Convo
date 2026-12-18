import { useThemeStore } from "@/stores/themeStore";

export function AcousticOrb() {
  const theme = useThemeStore((s) => s.theme);
  const isDark = theme === "dark";

  const accentPrimary = isDark ? "#76E05E" : "#2563EB";
  const accentSoft = isDark ? "#9EF285" : "#38BDF8";
  const accentMid = isDark ? "#4CAF50" : "#60A5FA";
  const coreBg = isDark ? "#060807" : "#F8FBFF";

  const outerRings = Array.from({ length: 14 }, (_, idx) => {
    const scale = 0.56 + idx * 0.032;
    const rotate = idx * 7.5;
    const opacity = 0.16 + (1 - Math.abs(idx - 6) / 8) * 0.3;
    return { scale, rotate, opacity };
  });

  const innerRings = Array.from({ length: 10 }, (_, idx) => {
    const rx = 68 + idx * 6;
    const ry = 46 + idx * 4.5;
    const rotate = -24 + idx * 5.2;
    const opacity = 0.18 + (1 - idx / 11) * 0.36;
    return { rx, ry, rotate, opacity };
  });

  return (
    <div
      className="relative flex h-[300px] w-[300px] items-center justify-center sm:h-[360px] sm:w-[360px]"
      aria-hidden="true"
    >
      <div
        className={
          isDark
            ? "pointer-events-none absolute inset-6 rounded-full bg-[radial-gradient(circle_at_center,rgba(118,224,94,0.22)_0%,rgba(45,140,55,0.09)_45%,transparent_72%)] blur-2xl"
            : "pointer-events-none absolute inset-6 rounded-full bg-[radial-gradient(circle_at_center,rgba(37,99,235,0.22)_0%,rgba(56,189,248,0.12)_45%,transparent_72%)] blur-2xl"
        }
      />

      <svg
        viewBox="0 0 400 400"
        className={
          isDark
            ? "h-full w-full overflow-visible drop-shadow-[0_0_25px_rgba(118,224,94,0.18)]"
            : "h-full w-full overflow-visible drop-shadow-[0_0_25px_rgba(37,99,235,0.18)]"
        }
      >
        <defs>
          <radialGradient id="convoOrbCore" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={accentPrimary} stopOpacity={isDark ? "0.45" : "0.28"} />
            <stop offset="48%" stopColor={accentMid} stopOpacity="0.14" />
            <stop offset="100%" stopColor={coreBg} stopOpacity="0" />
          </radialGradient>
          <linearGradient id="convoRingStroke" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor={accentSoft} stopOpacity="0.88" />
            <stop offset="50%" stopColor={accentMid} stopOpacity="0.42" />
            <stop offset="100%" stopColor={accentPrimary} stopOpacity="0.12" />
          </linearGradient>
        </defs>

        <circle cx="200" cy="200" r="118" fill="url(#convoOrbCore)" />

        <g className="animate-orb-slow origin-[200px_200px]">
          {outerRings.map((ring, idx) => (
            <ellipse
              key={`outer-${idx}`}
              cx="200"
              cy="200"
              rx={165 * ring.scale}
              ry={128 * ring.scale}
              fill="none"
              stroke="url(#convoRingStroke)"
              strokeWidth="0.95"
              strokeOpacity={ring.opacity}
              transform={`rotate(${ring.rotate} 200 200)`}
            />
          ))}
        </g>

        <g className="animate-orb-reverse origin-[200px_200px]">
          {innerRings.map((ring, idx) => (
            <ellipse
              key={`inner-${idx}`}
              cx="200"
              cy="200"
              rx={ring.rx}
              ry={ring.ry}
              fill="none"
              stroke={accentPrimary}
              strokeWidth="0.9"
              strokeOpacity={ring.opacity}
              transform={`rotate(${ring.rotate} 200 200)`}
            />
          ))}
        </g>

        <circle
          cx="200"
          cy="200"
          r="46"
          fill={coreBg}
          fillOpacity={isDark ? "0.72" : "0.85"}
          stroke={accentPrimary}
          strokeOpacity="0.55"
          strokeWidth="1.15"
        />
      </svg>
    </div>
  );
}
