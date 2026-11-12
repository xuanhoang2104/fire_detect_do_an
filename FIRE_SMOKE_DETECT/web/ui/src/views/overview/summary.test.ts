import type { RecentEvent, Run } from "../../api/types";
import { DAY, dayEvents, dayX, summarize24h } from "./summary";

const NOW = 1_800_000_000;
const H = 3600;

const ev = (id: number, hoursAgo: number, level: string): RecentEvent => ({
  id, run_id: 1, t_video: null, ts: NOW - hoursAgo * H, level,
  run_kind: "live", run_source: "camera", rel_dir: "1_live", snapshot_path: `e/${id}.jpg`,
});
const run = (id: number, hoursAgo: number): Run => ({
  id, kind: "live", source: "camera", model: "m", decider: "temporal", conf: 0.25, out_dir: "x",
  status: "done", started_at: NOW - hoursAgo * H, summary: {},
});

describe("summarize24h", () => {
  it("counts runs and alert events of the last 24 h only", () => {
    const events = [ev(1, 0.5, "danger"), ev(2, 1, "suspicious"), ev(3, 2, "safe"), ev(4, 3, "suspicious"), ev(5, 30, "danger")];
    const runs = [run(1, 1), run(2, 23.9), run(3, 24.5)];
    expect(summarize24h(events, runs, NOW)).toEqual({ runs: 2, suspicious: 2, danger: 1, lastAlertTs: NOW - 0.5 * H });
  });

  it("lastAlertTs ignores newer safe and non-level events", () => {
    const events = [ev(1, 0.1, "safe"), ev(2, 0.2, "camera_lost"), ev(3, 4, "suspicious")];
    expect(summarize24h(events, [], NOW).lastAlertTs).toBe(NOW - 4 * H);
  });

  it("no alert in the window: lastAlertTs is null", () => {
    expect(summarize24h([ev(1, 1, "safe"), ev(2, 25, "danger")], [], NOW)).toEqual({
      runs: 0, suspicious: 0, danger: 0, lastAlertTs: null,
    });
  });
});

describe("dayX", () => {
  it("maps the 24 h window onto 0–100 %, clamped", () => {
    expect(dayX(NOW - DAY, NOW)).toBe(0);
    expect(dayX(NOW - 12 * H, NOW)).toBe(50);
    expect(dayX(NOW - 6 * H, NOW)).toBe(75);
    expect(dayX(NOW, NOW)).toBe(100);
    expect(dayX(NOW - 2 * DAY, NOW)).toBe(0);
    expect(dayX(NOW + H, NOW)).toBe(100);
  });
});

describe("dayEvents", () => {
  it("keeps level events of the window, oldest first", () => {
    const out = dayEvents([ev(1, 1, "danger"), ev(2, 5, "safe"), ev(3, 2, "camera_ip"), ev(4, 30, "suspicious")], NOW);
    expect(out.map((e) => e.id)).toEqual([2, 1]);
  });
});
