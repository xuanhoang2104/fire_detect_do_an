import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { HistorySample } from "../../hooks/useStatusHistory";
import { LevelTimeline } from "./LevelTimeline";

const NOW = 1_800_000_000;
const sample = (t: number, level: HistorySample["level"]): HistorySample => ({
  t,
  runId: 1,
  level,
  observed: level,
  fire: 0,
  smoke: 0,
  frame: null,
});

describe("LevelTimeline", () => {
  it("renders an accessible image with aria-label describing total level durations", () => {
    const samples = [
      sample(NOW - 300, "safe"),
      sample(NOW - 200, "safe"),
      sample(NOW - 100, "suspicious"),
      sample(NOW, "danger"),
    ];
    render(<LevelTimeline samples={samples} now={NOW} windowSec={600} />);
    const img = screen.getByRole("img");
    expect(img).toHaveAttribute("aria-label");
    expect(img.getAttribute("aria-label")).toContain("10 phút");
    expect(screen.getByText("−10 phút")).toBeInTheDocument();
    expect(screen.getByText("bây giờ")).toBeInTheDocument();
    expect(screen.getByRole("table")).toHaveClass("sr-only");
  });

  it("empty state when no samples", () => {
    render(<LevelTimeline samples={[]} now={NOW} windowSec={600} />);
    expect(screen.getByText("Chưa có diễn biến mức cảnh báo")).toBeInTheDocument();
  });
});
