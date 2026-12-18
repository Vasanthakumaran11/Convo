import { describe, expect, it } from "vitest";
import { formatConfidence, formatFileSize, formatTimestamp } from "@/lib/formatters";

describe("formatters", () => {
  it("formats timestamps accurately", () => {
    expect(formatTimestamp(0)).toBe("00:00");
    expect(formatTimestamp(65)).toBe("01:05");
    expect(formatTimestamp(3661)).toBe("01:01:01");
    expect(formatTimestamp(null)).toBe("00:00");
  });

  it("formats file sizes", () => {
    expect(formatFileSize(512)).toBe("512 B");
    expect(formatFileSize(2048)).toBe("2.0 KB");
    expect(formatFileSize(5 * 1024 * 1024)).toBe("5.00 MB");
  });

  it("formats confidence percentages", () => {
    expect(formatConfidence(0.923)).toBe("92%");
    expect(formatConfidence(null)).toBe("N/A");
  });
});
