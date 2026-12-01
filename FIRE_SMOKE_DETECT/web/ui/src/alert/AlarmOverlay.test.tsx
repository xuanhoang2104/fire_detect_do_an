import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Status } from "../api/types";
import { AlarmOverlay } from "./AlarmOverlay";

const dangerStatus: Status = {
  run_id: 42,
  kind: "live",
  pid: 100,
  state: "running",
  message: "Khói và lửa trong nhà xe",
  heartbeat: 1000,
  t: 10,
  duration: null,
  progress: null,
  frames: 100,
  fps: 30,
  yolo_ratio: 0.5,
  mean_latency_ms: 20,
  level: "danger",
  observed: "danger",
  latched: true,
  clear_for_sec: 0,
  reason: "Lửa liên tục",
  fire_ratio: 0.8,
  smoke_ratio: 0.6,
  max_level: "danger",
  events: 1,
  camera_ip: null,
  telegram: null,
  heartbeat_age: 0.5,
  stale: false,
};

describe("AlarmOverlay", () => {
  it("renders modal with danger details and calls onAck on click", () => {
    const onAck = vi.fn();
    const onMinimize = vi.fn();
    render(
      <AlarmOverlay
        status={dangerStatus}
        open={true}
        onAck={onAck}
        onMinimize={onMinimize}
      />,
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("Nguy hiểm")).toBeInTheDocument();
    expect(screen.getByText(/Khói và lửa trong nhà xe/)).toBeInTheDocument();

    const ackBtn = screen.getByRole("button", { name: /Đã kiểm tra — an toàn/ });
    fireEvent.click(ackBtn);
    expect(onAck).toHaveBeenCalledTimes(1);
  });

  it("calls onMinimize when clicking Thu nhỏ or pressing Escape", () => {
    const onAck = vi.fn();
    const onMinimize = vi.fn();
    render(
      <AlarmOverlay
        status={dangerStatus}
        open={true}
        onAck={onAck}
        onMinimize={onMinimize}
      />,
    );
    const minBtn = screen.getByRole("button", { name: "Thu nhỏ" });
    fireEvent.click(minBtn);
    expect(onMinimize).toHaveBeenCalledTimes(1);

    fireEvent.keyDown(window, { key: "Escape" });
    expect(onMinimize).toHaveBeenCalledTimes(2);
  });

  it("does not render when open is false", () => {
    render(
      <AlarmOverlay
        status={dangerStatus}
        open={false}
        onAck={vi.fn()}
        onMinimize={vi.fn()}
      />,
    );
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
