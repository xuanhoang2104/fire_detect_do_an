import { fireEvent, render, screen } from "@testing-library/react";
import { runDetail } from "../../mock/fixtures";
import type { RunDetail } from "../api/types";
import { RunResult } from "./RunResult";

describe("RunResult", () => {
  it("summary line, six readouts, chart, events and out_dir", () => {
    render(<RunResult detail={runDetail} />);
    expect(screen.getByText("Cảnh báo đầu tiên")).toHaveTextContent("00:12");
    expect(screen.getByText("Khung chạy YOLO").nextSibling).toHaveTextContent("22.5%");
    expect(screen.getByText("Tier 0 / YOLO").nextSibling).toHaveTextContent("1.2 / 17.8 ms");
    expect(screen.getByText("Model · ngưỡng").nextSibling).toHaveTextContent("yolo11n_fire_v3 · 0.25");
    expect(screen.getByRole("table")).toHaveClass("sr-only");
    expect(screen.getAllByRole("img", { name: /^Ảnh lúc/ })).toHaveLength(6);
    expect(screen.getByText("runs/detect/app/40_video")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mở video trên máy chủ" })).toBeNull();
  });

  it("open-video button only when the view passes onOpenVideo", () => {
    const onOpenVideo = vi.fn();
    render(<RunResult detail={runDetail} onOpenVideo={onOpenVideo} />);
    fireEvent.click(screen.getByRole("button", { name: "Mở video trên máy chủ" }));
    expect(onOpenVideo).toHaveBeenCalledTimes(1);
  });

  it("error run: error text verbatim; safe run without alert says 'Không có'", () => {
    const d: RunDetail = {
      ...runDetail,
      run: { ...runDetail.run, summary: { max_level: "safe", first_alert_t: null, error: "Không mở được nguồn video" } },
    };
    render(<RunResult detail={d} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Không mở được nguồn video");
    expect(screen.getByText("Cảnh báo đầu tiên")).toHaveTextContent("Không có");
  });
});
