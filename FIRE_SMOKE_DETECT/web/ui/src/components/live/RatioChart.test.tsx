import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { HistorySample } from "../../hooks/useStatusHistory";
import { RatioChart } from "./RatioChart";

const NOW = 1_800_000_000;
const sample = (t: number, fire: number | null, smoke: number | null): HistorySample => ({
  t,
  runId: 1,
  level: "safe",
  observed: "safe",
  fire,
  smoke,
  frame: null,
});

describe("RatioChart", () => {
  it("renders an SVG with fire and smoke ratio lines and y-axis marks", () => {
    const samples = [
      sample(NOW - 300, 0.1, 0.2),
      sample(NOW - 200, 0.4, 0.3),
      sample(NOW - 100, 0.8, 0.5),
      sample(NOW, 0.2, 0.1),
    ];
    render(<RatioChart samples={samples} now={NOW} windowSec={600} />);
    expect(screen.getByText("Tỉ lệ khung có lửa")).toBeInTheDocument();
    expect(screen.getByText("Tỉ lệ khung có khói")).toBeInTheDocument();
    expect(screen.getByText("100%")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByText("0%")).toBeInTheDocument();
    const svg = document.querySelector("svg");
    expect(svg).toBeInTheDocument();
  });

  it("empty state when no samples", () => {
    render(<RatioChart samples={[]} now={NOW} windowSec={600} />);
    expect(screen.getByText("Chưa có dữ liệu tỉ lệ")).toBeInTheDocument();
  });
});
