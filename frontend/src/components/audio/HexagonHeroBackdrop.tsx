import { useThemeStore } from "@/stores/themeStore";

function hexPoints(cx: number, cy: number, r: number): string {
  // Flat-top hexagon vertices
  return Array.from({ length: 6 }, (_, i) => {
    const angle = (Math.PI / 180) * (60 * i);
    const x = cx + r * Math.cos(angle);
    const y = cy + r * Math.sin(angle);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
}

export function HexagonHeroBackdrop({ className = "absolute inset-0 h-full w-full" }: { className?: string }) {
  const theme = useThemeStore((s) => s.theme);
  const isDark = theme === "dark";

  const matteFill = isDark ? "#383A39" : "#E8F1FF";
  const matteSoft = isDark ? "#303231" : "#DCEBFF";
  const recessedFill = isDark ? "#171918" : "#CFE2FF";
  const neonStart = isDark ? "#00FF6A" : "#2563EB";
  const neonEnd = isDark ? "#00E1B4" : "#38BDF8";
  const gridStroke = isDark ? "rgba(0, 255, 106, 0.06)" : "rgba(37, 99, 235, 0.07)";

  return (
    <svg
      viewBox="0 0 900 520"
      preserveAspectRatio="xMidYMid slice"
      className={`pointer-events-none select-none ${className}`}
      aria-hidden="true"
    >
      <defs>
        <pattern id="hexTilePattern" width="60" height="52" patternUnits="userSpaceOnUse">
          <polygon
            points="15,1 45,1 59,26 45,51 15,51 1,26"
            fill="none"
            stroke={gridStroke}
            strokeWidth="0.8"
          />
        </pattern>

        <linearGradient id="hexNeonGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor={neonStart} />
          <stop offset="100%" stopColor={neonEnd} />
        </linearGradient>

        <linearGradient id="hexMatteGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={isDark ? "#434645" : "#F3F8FF"} />
          <stop offset="100%" stopColor={matteFill} />
        </linearGradient>

        <filter id="hexShadow" x="-25%" y="-25%" width="150%" height="150%">
          <feDropShadow
            dx="-6"
            dy="14"
            stdDeviation="12"
            floodColor={isDark ? "#000000" : "#1E40AF"}
            floodOpacity={isDark ? "0.55" : "0.14"}
          />
        </filter>

        <filter id="hexGlow" x="-40%" y="-40%" width="180%" height="180%">
          <feDropShadow
            dx="0"
            dy="0"
            stdDeviation="12"
            floodColor={neonStart}
            floodOpacity={isDark ? "0.55" : "0.35"}
          />
        </filter>
      </defs>

      {/* Subtle full-canvas hexagonal mesh */}
      <rect width="900" height="520" fill="url(#hexTilePattern)" />

      {/* Recessed dark background hexagons */}
      <polygon points={hexPoints(650, 95, 118)} fill={recessedFill} />
      <polygon points={hexPoints(460, 390, 95)} fill={recessedFill} />
      <polygon points={hexPoints(165, 455, 76)} fill={recessedFill} />

      {/* Large matte 3D-shadowed hexagons (right & center-right) */}
      <polygon
        points={hexPoints(815, 165, 148)}
        fill="url(#hexMatteGrad)"
        filter="url(#hexShadow)"
      />
      <polygon
        points={hexPoints(580, 305, 132)}
        fill="url(#hexMatteGrad)"
        filter="url(#hexShadow)"
      />
      <polygon
        points={hexPoints(800, 440, 128)}
        fill={matteSoft}
        filter="url(#hexShadow)"
      />
      <polygon
        points={hexPoints(385, 465, 108)}
        fill={matteSoft}
        filter="url(#hexShadow)"
      />

      {/* Smaller floating matte hexagons */}
      <polygon
        points={hexPoints(305, 45, 34)}
        fill="url(#hexMatteGrad)"
        filter="url(#hexShadow)"
      />
      <polygon
        points={hexPoints(435, 185, 48)}
        fill="url(#hexMatteGrad)"
        filter="url(#hexShadow)"
      />
      <polygon
        points={hexPoints(215, 375, 40)}
        fill={matteSoft}
        filter="url(#hexShadow)"
      />
      <polygon
        points={hexPoints(880, 385, 36)}
        fill={matteSoft}
        filter="url(#hexShadow)"
      />

      {/* Glowing neon hexagon outlines */}
      <polygon
        points={hexPoints(570, 95, 52)}
        fill="none"
        stroke="url(#hexNeonGrad)"
        strokeWidth="3"
        filter="url(#hexGlow)"
      />
      <polygon
        points={hexPoints(845, 255, 74)}
        fill="none"
        stroke="url(#hexNeonGrad)"
        strokeWidth="3.2"
        filter="url(#hexGlow)"
      />
      <polygon
        points={hexPoints(518, 435, 70)}
        fill="none"
        stroke="url(#hexNeonGrad)"
        strokeWidth="3.2"
        filter="url(#hexGlow)"
      />
      <polygon
        points={hexPoints(812, 485, 68)}
        fill="none"
        stroke="url(#hexNeonGrad)"
        strokeWidth="3"
        filter="url(#hexGlow)"
      />
      <polygon
        points={hexPoints(295, 515, 56)}
        fill="none"
        stroke="url(#hexNeonGrad)"
        strokeWidth="3"
        filter="url(#hexGlow)"
      />

      {/* Glowing solid neon hexagons */}
      <polygon
        points={hexPoints(818, 175, 36)}
        fill="url(#hexNeonGrad)"
        filter="url(#hexGlow)"
      />
      <polygon
        points={hexPoints(564, 372, 36)}
        fill="url(#hexNeonGrad)"
        filter="url(#hexGlow)"
      />
      <polygon
        points={hexPoints(334, 382, 36)}
        fill="url(#hexNeonGrad)"
        filter="url(#hexGlow)"
      />
      <polygon
        points={hexPoints(24, 468, 32)}
        fill="url(#hexNeonGrad)"
        filter="url(#hexGlow)"
      />
    </svg>
  );
}
