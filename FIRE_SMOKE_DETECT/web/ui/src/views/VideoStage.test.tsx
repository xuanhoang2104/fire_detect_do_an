import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { Status } from "../api/types";
import { VideoStage } from "./VideoStage";

const running: Status = {
  run_id: 7,
  kind: "video",
  state: "running",
  t: 10,
  duration: 120,
  progress: 10 / 120,
  level: "safe",
} as Status;

describe("VideoStage seek bar", () => {
  it("jumps to the released position and holds it until the status catches up", () => {
    const onSeek = vi.fn();
    const { rerender } = render(<VideoStage st={running} runId={7} liveRunning={false} onSeek={onSeek} />);
    const bar = screen.getByRole("slider", { name: "Tua video" });
    expect(bar).toHaveValue("10");
    expect(screen.queryByRole("progressbar")).toBeNull();

    fireEvent.change(bar, { target: { value: "75" } });
    expect(onSeek).not.toHaveBeenCalled(); // dragging alone does not seek
    fireEvent.pointerUp(bar);
    expect(onSeek).toHaveBeenCalledWith(75);

    // status still at the old position: the bar keeps the requested one
    rerender(<VideoStage st={{ ...running, t: 10.5 }} runId={7} liveRunning={false} onSeek={onSeek} />);
    expect(screen.getByRole("slider", { name: "Tua video" })).toHaveValue("75");
    // worker reports the new position, then playback moves on from there
    rerender(<VideoStage st={{ ...running, t: 75.2 }} runId={7} liveRunning={false} onSeek={onSeek} />);
    rerender(<VideoStage st={{ ...running, t: 80 }} runId={7} liveRunning={false} onSeek={onSeek} />);
    expect(screen.getByRole("slider", { name: "Tua video" })).toHaveValue("80");
  });

  it("lets go of the requested position when the request fails", async () => {
    const onSeek = vi.fn().mockRejectedValue(new Error("409"));
    render(<VideoStage st={running} runId={7} liveRunning={false} onSeek={onSeek} />);
    const bar = screen.getByRole("slider", { name: "Tua video" });
    fireEvent.change(bar, { target: { value: "60" } });
    fireEvent.keyUp(bar, { key: "ArrowRight" });
    expect(onSeek).toHaveBeenCalledWith(60);
    await waitFor(() => expect(bar).toHaveValue("10"));
  });

  it("shows the plain progress bar without a seek handler or a known duration", () => {
    const { rerender } = render(<VideoStage st={running} runId={7} liveRunning={false} />);
    expect(screen.getByRole("progressbar", { name: "Tiến độ xử lý video" })).toBeInTheDocument();
    expect(screen.queryByRole("slider")).toBeNull();
    rerender(<VideoStage st={{ ...running, duration: null, progress: null }} runId={7} liveRunning={false} onSeek={vi.fn()} />);
    expect(screen.queryByRole("slider")).toBeNull();
  });
});
