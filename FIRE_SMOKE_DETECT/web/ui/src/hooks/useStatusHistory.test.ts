import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Run, StatusResponse } from "../api/types";
import { HISTORY_SIZE, useStatusHistory } from "./useStatusHistory";

const RUN = { id: 7, kind: "live" } as Run;
const resp = (over: { run?: number; stale?: boolean; active?: boolean; fire?: number } = {}): StatusResponse => ({
  active: over.active === false ? null : ({ ...RUN, id: over.run ?? 7 } as Run),
  status: {
    run_id: over.run ?? 7, kind: "live", state: "running", level: "safe", observed: "safe",
    fire_ratio: over.fire ?? 0.1, smoke_ratio: 0.2, stale: over.stale ?? false,
    frame: { gate: true, n_det: 1, tier0_ms: 1, tier1_ms: 2, tier2_ms: 3 },
  },
});

function setup(initial: StatusResponse | null, offline = false) {
  return renderHook(({ r, o }) => useStatusHistory(r, o), { initialProps: { r: initial, o: offline } });
}

describe("useStatusHistory", () => {
  it("adds one sample per new status object", () => {
    const { result, rerender } = setup(resp());
    expect(result.current).toHaveLength(1);
    expect(result.current[0]).toMatchObject({ runId: 7, level: "safe", fire: 0.1, smoke: 0.2 });
    expect(result.current[0].frame?.n_det).toBe(1);
    rerender({ r: resp(), o: false });
    expect(result.current).toHaveLength(2);
  });

  it("does not add when re-rendered with the same object", () => {
    const r = resp();
    const { result, rerender } = setup(r);
    rerender({ r, o: false });
    expect(result.current).toHaveLength(1);
  });

  it("keeps at most HISTORY_SIZE samples, dropping the oldest", () => {
    const { result, rerender } = setup(resp({ fire: 0 }));
    for (let i = 1; i < 605; i++) act(() => rerender({ r: resp({ fire: i / 1000 }), o: false }));
    expect(result.current).toHaveLength(HISTORY_SIZE);
    expect(result.current[0].fire).toBeCloseTo(5 / 1000);
  });

  it("resets when the run id changes", () => {
    const { result, rerender } = setup(resp());
    rerender({ r: resp(), o: false });
    rerender({ r: resp({ run: 8 }), o: false });
    expect(result.current).toHaveLength(1);
    expect(result.current[0].runId).toBe(8);
  });

  it("skips offline and stale polls", () => {
    const { result, rerender } = setup(resp());
    rerender({ r: resp(), o: true });
    rerender({ r: resp({ stale: true }), o: false });
    expect(result.current).toHaveLength(1);
  });

  it("keeps the buffer when there is no active run", () => {
    const { result, rerender } = setup(resp());
    rerender({ r: resp(), o: false });
    rerender({ r: resp({ active: false }), o: false });
    expect(result.current).toHaveLength(2);
    rerender({ r: null, o: false });
    expect(result.current).toHaveLength(2);
  });
});
