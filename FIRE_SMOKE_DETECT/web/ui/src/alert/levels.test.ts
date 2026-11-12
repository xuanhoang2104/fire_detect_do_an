import type { Status } from "../api/types";
import { displayLevels, levelLabel, levelStyle, canAck, isLatchedNote } from "./levels";
const st = (o: object) => ({ run_id: 1, kind: "live", state: "running", ...o }) as Status;

test("labels", () => {
  expect(levelLabel("safe")).toBe("An toàn");
  expect(levelLabel(null)).toBe("Chưa kết luận");
  expect(levelLabel("weird")).toBe("Chưa kết luận");
  expect(levelStyle("stale").label).toBe("Dữ liệu cũ");
});
test("danger latched and camera lost are both shown, danger first", () => {
  expect(displayLevels(st({ level: "danger", latched: true, state: "camera_lost" }), { offline: false }))
    .toEqual(["danger", "camera_lost"]);
});
test("offline and stale are flagged next to last level", () => {
  expect(displayLevels(st({ level: "suspicious" }), { offline: true })).toEqual(["suspicious", "offline"]);
  expect(displayLevels(st({ level: "safe", stale: true }), { offline: false })).toEqual(["safe", "stale"]);
});
test("pending when level null", () => {
  expect(displayLevels(st({ level: null }), { offline: false })).toEqual(["pending"]);
  expect(displayLevels(null, { offline: false })).toEqual([]);
});
test("ack available whenever danger (v2 reports latched=false while it still sees fire)", () => {
  expect(canAck(st({ level: "danger", latched: false }))).toBe(true);
  expect(canAck(st({ level: "suspicious", latched: false }))).toBe(false);
  expect(isLatchedNote(st({ level: "danger", latched: true, observed: "safe" }))).toBe(true);
  expect(isLatchedNote(st({ level: "danger", latched: true, observed: "danger" }))).toBe(false);
});
