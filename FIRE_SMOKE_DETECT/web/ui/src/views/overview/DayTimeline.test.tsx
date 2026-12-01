import { render, screen, within } from "@testing-library/react";
import type { RecentEvent } from "../../api/types";
import { DayTimeline } from "./DayTimeline";

const NOW = 1_800_000_000;
const H = 3600;
const ev = (id: number, hoursAgo: number, level: string, note: string | null = null): RecentEvent => ({
  id, run_id: 1, t_video: null, ts: NOW - hoursAgo * H, level, note,
  run_kind: "live", run_source: "camera", rel_dir: "1_live", snapshot_path: null,
});

describe("DayTimeline", () => {
  it("places each event at its time, alert levels as blocks and safe as a thin neutral tick", () => {
    const { container } = render(
      <DayTimeline events={[ev(1, 12, "danger"), ev(2, 6, "suspicious"), ev(3, 18, "safe")]} now={NOW} />,
    );
    const mark = (id: number) => container.querySelector(`[data-event="${id}"]`);
    expect(mark(1)).toHaveAttribute("x", "50%");
    expect(mark(1)).toHaveAttribute("data-level", "danger");
    expect(mark(2)).toHaveAttribute("x", "75%");
    expect(mark(3)?.tagName).toBe("line");
    expect(mark(3)).toHaveAttribute("x1", "25%");
  });

  it("labels the axis every 6 hours", () => {
    render(<DayTimeline events={[ev(1, 1, "danger")]} now={NOW} />);
    for (const t of ["−24 giờ", "−18 giờ", "−12 giờ", "−6 giờ", "bây giờ"]) expect(screen.getByText(t)).toBeInTheDocument();
  });

  it("lists every event in a screen-reader table, newest first", () => {
    render(<DayTimeline events={[ev(1, 12, "danger", "Lửa liên tục"), ev(2, 6, "suspicious"), ev(3, 30, "danger")]} now={NOW} />);
    const table = screen.getByRole("table");
    expect(table).toHaveClass("sr-only");
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent("Nghi ngờ");
    expect(rows[1]).toHaveTextContent("Nguy hiểm");
    expect(rows[1]).toHaveTextContent("Lửa liên tục");
  });

  it("empty: says there was nothing in the last 24 hours", () => {
    const { container } = render(<DayTimeline events={[ev(1, 30, "danger"), ev(2, 1, "camera_ip")]} now={NOW} />);
    expect(screen.getByText("Không có sự kiện trong 24 giờ qua")).toBeInTheDocument();
    expect(container.querySelector("[data-event]")).toBeNull();
    expect(screen.queryByRole("table")).toBeNull();
  });
});
