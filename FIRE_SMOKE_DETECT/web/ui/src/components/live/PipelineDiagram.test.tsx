import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { FrameInfo } from "../../api/types";
import { PipelineDiagram } from "./PipelineDiagram";

describe("PipelineDiagram", () => {
  it("shows all 5 nodes and lights up active nodes when frame gate is true", () => {
    const frame: FrameInfo = {
      gate: true,
      n_det: 3,
      tier0_ms: 1.2,
      tier1_ms: 18.5,
      tier2_ms: 2.1,
    };
    render(<PipelineDiagram frame={frame} yoloRatio={0.45} level="danger" />);
    expect(screen.getByText("Camera")).toBeInTheDocument();
    expect(screen.getByText("Tier 0")).toBeInTheDocument();
    expect(screen.getByText("YOLO")).toBeInTheDocument();
    expect(screen.getByText("Tier 2")).toBeInTheDocument();
    expect(screen.getByText("Quyết định")).toBeInTheDocument();
    expect(screen.getByText(/3 box/)).toBeInTheDocument();
    expect(screen.getByText(/45%/)).toBeInTheDocument();
  });

  it("gate false turns YOLO node to inactive state", () => {
    const frame: FrameInfo = {
      gate: false,
      n_det: 0,
      tier0_ms: 1.1,
      tier1_ms: 0,
      tier2_ms: 0,
    };
    render(<PipelineDiagram frame={frame} yoloRatio={0.1} level="safe" />);
    const yoloNode = screen.getByTestId("node-yolo");
    expect(yoloNode).toHaveAttribute("data-active", "false");
  });

  it("handles null frame gracefully", () => {
    render(<PipelineDiagram frame={null} yoloRatio={null} level={null} />);
    expect(screen.getByText("Chưa có khung hình")).toBeInTheDocument();
  });
});
