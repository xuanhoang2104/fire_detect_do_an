import { fireEvent, render, screen } from "@testing-library/react";
import { runDetail } from "../../mock/fixtures";
import { EventGrid } from "./EventGrid";

describe("EventGrid", () => {
  it("snapshot URL matches the legacy UI: /api/files/<rel_dir>/<snapshot_path>", () => {
    render(<EventGrid events={runDetail.events} relDir="40_video" />);
    const img = screen.getByRole("img", { name: "Ảnh lúc 00:31" });
    expect(img).toHaveAttribute("src", "/api/files/40_video/events/0002_000031s_danger.jpg");
  });

  it("events across runs: each event's own rel_dir, and the wall-clock time with `clock`", () => {
    const ts = new Date(2026, 10, 12, 9, 7).getTime() / 1000;
    const e = { ...runDetail.events[0], ts, t_video: null, rel_dir: "42_live" };
    render(<EventGrid events={[e]} relDir={null} clock />);
    const img = screen.getByRole("img", { name: "Ảnh lúc 12/11 09:07" });
    expect(img.getAttribute("src")).toMatch(/^\/api\/files\/42_live\//);
  });

  it("encodes each path segment but keeps the slashes", () => {
    const e = { ...runDetail.events[0], snapshot_path: "events/a b#1.jpg" };
    render(<EventGrid events={[e]} relDir="41 live" />);
    expect(screen.getByRole("img")).toHaveAttribute("src", "/api/files/41%20live/events/a%20b%231.jpg");
  });

  it("no image without rel_dir; level label, time and note are shown", () => {
    render(<EventGrid events={runDetail.events} relDir={null} />);
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getAllByText("Nguy hiểm")).toHaveLength(2);
    expect(screen.getByText("Khói nhẹ 3/5 khung")).toBeInTheDocument();
    expect(screen.getByText("00:12")).toBeInTheDocument();
  });

  it("without a note shows the ratios; non-level events get their own label", () => {
    const camIp = { ...runDetail.events[0], id: 99, level: "camera_ip", note: "Camera → 192.168.1.70", snapshot_path: null };
    render(<EventGrid events={[runDetail.events[0], camIp]} relDir="40_video" />);
    expect(screen.getByText("lửa 0% · khói 0% · conf –")).toBeInTheDocument();
    expect(screen.getByText("Đổi IP camera")).toBeInTheDocument();
  });

  it("opens the large image in a dialog", () => {
    render(<EventGrid events={runDetail.events} relDir="40_video" />);
    fireEvent.click(screen.getByRole("button", { name: "Xem ảnh lớn lúc 00:31" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("open");
    expect(dialog.querySelector("img")).toHaveAttribute("src", "/api/files/40_video/events/0002_000031s_danger.jpg");
  });

  it("each tile puts the time on its own line under the level pill", () => {
    render(<EventGrid events={runDetail.events} relDir="40_video" />);
    const time = screen.getByText("00:31");
    expect(time.tagName).toBe("P");
    expect(time.previousElementSibling).toHaveTextContent("Nguy hiểm");
  });

  it("empty: empty state", () => {
    render(<EventGrid events={[]} relDir="40_video" />);
    expect(screen.getByText("Chưa có sự kiện")).toBeInTheDocument();
  });
});
