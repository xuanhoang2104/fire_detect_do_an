import { renderHook, act } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Status } from "../api/types";
import { useAlarmEpisode } from "./useAlarmEpisode";

const st = (level: Status["level"]): Status => ({
  run_id: 1,
  kind: "live",
  pid: 100,
  state: "running",
  message: "",
  heartbeat: 1000,
  t: 10,
  duration: null,
  progress: null,
  frames: 100,
  fps: 30,
  yolo_ratio: 0.5,
  mean_latency_ms: 20,
  level,
  observed: level,
  latched: false,
  clear_for_sec: 0,
  reason: "",
  fire_ratio: 0.5,
  smoke_ratio: 0.5,
  max_level: level ?? "safe",
  events: 1,
  camera_ip: null,
  telegram: null,
  heartbeat_age: 0.5,
  stale: false,
});

describe("useAlarmEpisode", () => {
  it("opens overlay when entering danger", () => {
    const { result, rerender } = renderHook(({ s }) => useAlarmEpisode(s), {
      initialProps: { s: st("safe") },
    });
    expect(result.current.inDanger).toBe(false);
    expect(result.current.open).toBe(false);
    expect(result.current.episode).toBe(0);

    rerender({ s: st("danger") });
    expect(result.current.inDanger).toBe(true);
    expect(result.current.open).toBe(true);
    expect(result.current.episode).toBe(1);
  });

  it("can be minimized, and stays minimized while still in the same danger episode", () => {
    const { result, rerender } = renderHook(({ s }) => useAlarmEpisode(s), {
      initialProps: { s: st("danger") },
    });
    expect(result.current.open).toBe(true);

    act(() => {
      result.current.minimize();
    });
    expect(result.current.open).toBe(false);
    expect(result.current.inDanger).toBe(true);

    rerender({ s: st("danger") });
    expect(result.current.open).toBe(false);
  });

  it("re-opens on a new danger episode after going safe", () => {
    const { result, rerender } = renderHook(({ s }) => useAlarmEpisode(s), {
      initialProps: { s: st("danger") },
    });
    act(() => {
      result.current.minimize();
    });
    expect(result.current.open).toBe(false);

    rerender({ s: st("safe") });
    expect(result.current.inDanger).toBe(false);
    expect(result.current.open).toBe(false);

    rerender({ s: st("danger") });
    expect(result.current.inDanger).toBe(true);
    expect(result.current.open).toBe(true);
    expect(result.current.episode).toBe(2);
  });

  it("does not open when status is null (no active run)", () => {
    const { result } = renderHook(() => useAlarmEpisode(null));
    expect(result.current.inDanger).toBe(false);
    expect(result.current.open).toBe(false);
  });
});
