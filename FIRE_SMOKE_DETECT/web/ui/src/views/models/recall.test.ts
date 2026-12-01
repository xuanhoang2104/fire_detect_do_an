import { describe, expect, it } from "vitest";
import { recallRows } from "./recall";

describe("recallRows", () => {
  it("maps known test set keys to friendly Vietnamese labels", () => {
    const metrics = {
      test_color: { recall_fire: 0.6895, recall_smoke: 0.7683, mAP50: 0.812 },
      test_gray: { recall_fire: 0.3123, recall_smoke: 0.695, mAP50: 0.568 },
      test_ir: { recall_fire: 0.1594, recall_smoke: 0.421, mAP50: 0.12 },
      test_dfire: { recall_fire: 0.83, recall_smoke: 0.77, mAP50: 0.712 },
    };
    const rows = recallRows(metrics);
    expect(rows).toHaveLength(4);
    expect(rows[0]).toEqual({
      set: "test_color",
      label: "Ảnh màu",
      fire: 0.6895,
      smoke: 0.7683,
    });
    expect(rows[1]).toEqual({
      set: "test_gray",
      label: "Ảnh xám",
      fire: 0.3123,
      smoke: 0.695,
    });
    expect(rows[2]).toEqual({
      set: "test_ir",
      label: "Hồng ngoại thật",
      fire: 0.1594,
      smoke: 0.421,
    });
    expect(rows[3]).toEqual({
      set: "test_dfire",
      label: "D-Fire",
      fire: 0.83,
      smoke: 0.77,
    });
  });

  it("handles unknown keys by keeping the original key name", () => {
    const metrics = {
      test_custom_set: { recall_fire: 0.9, recall_smoke: 0.85 },
    };
    const rows = recallRows(metrics);
    expect(rows[0]).toEqual({
      set: "test_custom_set",
      label: "test_custom_set",
      fire: 0.9,
      smoke: 0.85,
    });
  });

  it("returns null for missing metrics in a set", () => {
    const metrics = {
      test_color: { mAP50: 0.8 },
    };
    const rows = recallRows(metrics);
    expect(rows[0]).toEqual({
      set: "test_color",
      label: "Ảnh màu",
      fire: null,
      smoke: null,
    });
  });

  it("returns empty array for empty or undefined metrics", () => {
    expect(recallRows({})).toEqual([]);
    expect(recallRows(undefined as unknown as Record<string, Record<string, number>>)).toEqual([]);
  });
});
