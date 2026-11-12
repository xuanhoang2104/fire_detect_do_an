import { describe, expect, it } from "vitest";
import type { HistorySample } from "../../hooks/useStatusHistory";
import { formatLevelSummary, toSegments } from "./series";

const sample = (t: number, level: HistorySample["level"]): HistorySample => ({
  t,
  runId: 1,
  level,
  observed: level,
  fire: 0.1,
  smoke: 0.1,
  frame: null,
});

describe("toSegments", () => {
  it("merges consecutive samples of the same level", () => {
    const samples = [sample(10, "safe"), sample(11, "safe"), sample(12, "safe")];
    const segs = toSegments(samples);
    expect(segs).toHaveLength(1);
    expect(segs[0]).toMatchObject({ level: "safe", start: 10, end: 12 });
  });

  it("splits segments when level changes", () => {
    const samples = [sample(10, "safe"), sample(11, "safe"), sample(12, "suspicious"), sample(13, "danger")];
    const segs = toSegments(samples);
    expect(segs).toHaveLength(3);
    expect(segs[0]).toMatchObject({ level: "safe", start: 10, end: 11 });
    expect(segs[1]).toMatchObject({ level: "suspicious", start: 12, end: 12 });
    expect(segs[2]).toMatchObject({ level: "danger", start: 13, end: 13 });
  });

  it("splits segments on a gap > 3 seconds even with the same level", () => {
    const samples = [sample(10, "safe"), sample(11, "safe"), sample(16, "safe")];
    const segs = toSegments(samples);
    expect(segs).toHaveLength(2);
    expect(segs[0]).toMatchObject({ level: "safe", start: 10, end: 11 });
    expect(segs[1]).toMatchObject({ level: "safe", start: 16, end: 16 });
  });

  it("treats null level as pending", () => {
    const samples = [sample(10, null)];
    const segs = toSegments(samples);
    expect(segs[0]).toMatchObject({ level: "pending", start: 10, end: 10 });
  });
});

describe("formatLevelSummary", () => {
  it("formats total time per level in Vietnamese", () => {
    const segs = [
      { level: "safe" as const, start: 0, end: 120, durationSec: 120 },
      { level: "suspicious" as const, start: 120, end: 150, durationSec: 30 },
    ];
    const text = formatLevelSummary(segs);
    expect(text).toContain("An toàn");
    expect(text).toContain("Nghi ngờ");
  });
});
