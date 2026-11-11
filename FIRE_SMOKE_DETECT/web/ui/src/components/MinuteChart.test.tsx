import { render, screen, within } from "@testing-library/react";
import { runDetail } from "../../mock/fixtures";
import { MinuteChart } from "./MinuteChart";

describe("MinuteChart", () => {
  it("8 minutes: 8 column groups, 0%/100% axis labels and an 8-row screen-reader table", () => {
    const { container } = render(<MinuteChart minutes={runDetail.minutes} />);
    expect(runDetail.minutes).toHaveLength(8);
    expect(container.querySelectorAll("svg g[data-minute]")).toHaveLength(8);
    const svg = container.querySelector("svg") as unknown as HTMLElement; // axis labels, not the table's "0%"
    expect(within(svg).getByText("0%")).toBeInTheDocument();
    expect(within(svg).getByText("100%")).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(table).toHaveClass("sr-only");
    expect(within(table).getAllByRole("row").slice(1)).toHaveLength(8);
  });

  it("each column group has a <title> with the minute and both percentages", () => {
    const { container } = render(<MinuteChart minutes={runDetail.minutes} />);
    // minute 2: fire 310/900 = 34%, smoke 400/900 = 44%
    const title = container.querySelector('g[data-minute="2"] > title');
    expect(title?.textContent).toBe("Phút 2: lửa 34%, khói 44%");
  });

  it("frames = 0 counts as 0%, never NaN", () => {
    render(<MinuteChart minutes={[{ minute: 0, frames: 0, fire_frames: 0, smoke_frames: 0 }]} />);
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("0%");
    expect(rows[1]).not.toHaveTextContent("NaN");
  });

  it("empty: shows the empty state instead of a chart", () => {
    const { container } = render(<MinuteChart minutes={[]} />);
    expect(screen.getByText("Chưa có dữ liệu theo phút")).toBeInTheDocument();
    expect(container.querySelector("svg g[data-minute]")).toBeNull();
  });
});
