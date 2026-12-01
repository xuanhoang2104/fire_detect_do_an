import { fireEvent, render, screen, within } from "@testing-library/react";
import { SCENARIOS } from "../../mock/fixtures";
import type { StatusResponse } from "../api/types";
import type { Tab } from "../hooks/useHashTab";
import { Shell } from "./Shell";
import type { Alarm } from "./StatusBar";

const alarm = (o: Partial<Alarm> = {}): Alarm => ({
  enabled: false, silenced: false, enable: vi.fn(), silence: vi.fn(), mute: vi.fn(), ...o,
});

function renderShell(
  statusResp: StatusResponse | null,
  o: { offline?: boolean; alarm?: Alarm; alarmActive?: boolean; tab?: Tab } = {},
) {
  return render(
    <Shell
      tab={o.tab ?? "history"}
      theme="system"
      setTheme={vi.fn()}
      statusResp={statusResp}
      offline={o.offline ?? false}
      alarm={o.alarm ?? alarm()}
      alarmActive={o.alarmActive ?? false}
    >
      <h1>Lịch sử</h1>
    </Shell>,
  );
}

beforeEach(() => localStorage.clear());

describe("Shell", () => {
  it("marks the current tab in both navs and offers a skip link to main", () => {
    renderShell(SCENARIOS.idle);
    const navs = screen.getAllByRole("navigation", { name: "Điều hướng chính" });
    expect(navs).toHaveLength(2);
    for (const nav of navs) {
      const current = within(nav).getByRole("link", { current: "page" });
      expect(current).toHaveAttribute("href", "#/history");
    }
    fireEvent.click(screen.getByRole("link", { name: "Bỏ qua tới nội dung" }));
    expect(document.activeElement).toBe(document.getElementById("main"));
  });

  it("the sidebar lists the seven destinations in order", () => {
    renderShell(SCENARIOS.idle);
    const [side] = screen.getAllByRole("navigation", { name: "Điều hướng chính" });
    expect(within(side).getAllByRole("link").map((a) => a.textContent)).toEqual([
      "Tổng quan", "Giám sát trực tiếp", "Kiểm thử video", "Kiểm tra ảnh", "Lịch sử", "Mô hình", "Quay video",
    ]);
  });

  it("phone nav: four links plus “Thêm”, which opens Mô hình / Quay video and closes on Esc", () => {
    renderShell(SCENARIOS.idle, { tab: "models" });
    const bottom = screen.getAllByRole("navigation", { name: "Điều hướng chính" })[1];
    expect(within(bottom).getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual([
      "#/overview", "#/live", "#/video", "#/history",
    ]);
    const more = within(bottom).getByRole("button", { name: /Thêm/ });
    expect(more).toHaveAttribute("aria-expanded", "false");
    expect(more).toHaveAttribute("data-current", "true"); // the current page sits behind it
    fireEvent.click(more);
    expect(more).toHaveAttribute("aria-expanded", "true");
    const menu = within(bottom).getByRole("list", { name: "Mục khác" });
    expect(within(menu).getByRole("link", { name: "Mô hình" })).toHaveAttribute("aria-current", "page");
    expect(within(menu).getByRole("link", { name: "Quay video" })).toHaveAttribute("href", "#/record");
    fireEvent.keyDown(menu, { key: "Escape" });
    expect(more).toHaveAttribute("aria-expanded", "false");
    expect(within(bottom).queryByRole("list", { name: "Mục khác" })).toBeNull();
    expect(document.activeElement).toBe(more);
  });

  it("phone nav: picking an item or clicking outside closes the menu", () => {
    renderShell(SCENARIOS.idle);
    const bottom = screen.getAllByRole("navigation", { name: "Điều hướng chính" })[1];
    const more = within(bottom).getByRole("button", { name: /Thêm/ });
    fireEvent.click(more);
    fireEvent.click(within(bottom).getByRole("link", { name: "Quay video" }));
    expect(more).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(more);
    fireEvent.pointerDown(document.body);
    expect(more).toHaveAttribute("aria-expanded", "false");
  });

  it("collapses the sidebar and remembers it", () => {
    renderShell(SCENARIOS.idle);
    fireEvent.click(screen.getByRole("button", { name: "Thu gọn thanh bên" }));
    expect(screen.getByRole("button", { name: "Mở rộng thanh bên" })).toBeInTheDocument();
    expect(localStorage.getItem("fw.sidebar")).toBe("collapsed");
  });
});

describe("StatusBar", () => {
  it("says when nothing runs", () => {
    renderShell(SCENARIOS.idle);
    expect(screen.getByText("Không có phiên nào đang chạy")).toBeInTheDocument();
  });

  it("shows every level, run, source and Telegram for the active session", () => {
    renderShell(SCENARIOS.danger_camera_lost);
    const bar = screen.getByRole("banner");
    expect(bar).toHaveTextContent("Nguy hiểm");
    expect(bar).toHaveTextContent("Mất camera");
    expect(bar).toHaveTextContent("#42");
    expect(bar).toHaveTextContent("Trực tiếp");
    expect(bar).toHaveTextContent("camera_192.168.1.64");
    expect(bar).toHaveTextContent("Telegram: bật");
  });

  it("reports a Telegram send error and hides Telegram when it is off", () => {
    const base = SCENARIOS.safe;
    const { unmount } = renderShell({ ...base, status: { ...base.status!, telegram: "loi: timeout" } });
    expect(screen.getByText("Telegram: lỗi gửi")).toBeInTheDocument();
    unmount();
    renderShell({ ...base, status: { ...base.status!, telegram: null } });
    expect(screen.queryByText(/Telegram/)).toBeNull();
  });

  it("shows the dashed offline strip", () => {
    renderShell(SCENARIOS.safe, { offline: true });
    expect(screen.getByText("Mất kết nối máy chủ, đang thử lại…")).toBeInTheDocument();
  });

  it("offers to enable sound, and to mute while the alarm sounds", () => {
    const a = alarm();
    const { unmount } = renderShell(SCENARIOS.danger, { alarm: a, alarmActive: true });
    fireEvent.click(screen.getByRole("button", { name: "Bật âm báo" }));
    expect(a.enable).toHaveBeenCalled();
    unmount();
    const b = alarm({ enabled: true });
    renderShell(SCENARIOS.danger, { alarm: b, alarmActive: true });
    fireEvent.click(screen.getByRole("button", { name: "Tắt tiếng" }));
    expect(b.silence).toHaveBeenCalled();
    expect(b.mute).not.toHaveBeenCalled(); // silencing an episode must not turn the alarm off for good
  });

  it("offers to resume a silenced episode, and a global off when nothing rings", () => {
    const a = alarm({ enabled: true, silenced: true });
    const { unmount } = renderShell(SCENARIOS.danger, { alarm: a, alarmActive: true });
    fireEvent.click(screen.getByRole("button", { name: "Bật lại tiếng" }));
    expect(a.enable).toHaveBeenCalled();
    unmount();
    const b = alarm({ enabled: true });
    renderShell(SCENARIOS.safe, { alarm: b, alarmActive: false });
    fireEvent.click(screen.getByRole("button", { name: "Tắt âm báo" }));
    expect(b.mute).toHaveBeenCalled();
  });
});
