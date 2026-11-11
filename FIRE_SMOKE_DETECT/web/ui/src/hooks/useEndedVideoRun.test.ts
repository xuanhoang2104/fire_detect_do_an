import { renderHook } from "@testing-library/react";
import { SCENARIOS } from "../../mock/fixtures";
import type { StatusResponse } from "../api/types";
import { useEndedVideoRun } from "./useEndedVideoRun";

const VIDEO = SCENARIOS.video_running;
const video41: StatusResponse = { ...VIDEO, active: { ...VIDEO.active!, id: 41 } };

describe("useEndedVideoRun", () => {
  it("remembers the video run that ended until the next video run starts", () => {
    const { result, rerender } = renderHook((s: StatusResponse | null) => useEndedVideoRun(s), { initialProps: VIDEO });
    expect(result.current).toBeNull();
    rerender(SCENARIOS.idle);
    expect(result.current).toBe(40);
    rerender({ ...SCENARIOS.idle }); // later polls keep it
    expect(result.current).toBe(40);
    rerender(video41);
    expect(result.current).toBeNull();
  });

  it("ignores live sessions and the first load", () => {
    const { result, rerender } = renderHook((s: StatusResponse | null) => useEndedVideoRun(s), {
      initialProps: null as StatusResponse | null,
    });
    rerender(SCENARIOS.safe);
    rerender(SCENARIOS.idle);
    expect(result.current).toBeNull();
  });
});
