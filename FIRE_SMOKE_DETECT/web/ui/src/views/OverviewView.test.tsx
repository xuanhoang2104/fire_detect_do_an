import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { SCENARIOS, recentEvents, runs } from "../../mock/fixtures";
import { api, ApiError } from "../api/client";
import type { StatusResponse } from "../api/types";
import { OverviewView } from "./OverviewView";

vi.mock("../api/client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("../api/client")>();
  return { ...mod, api: vi.fn() };
});
const apiMock = vi.mocked(api);

/** /api/events and /api/runs answer `events` / `runList` (a function may throw or hang). */
function route(o: { events?: () => unknown; runs?: () => unknown } = {}) {
  apiMock.mockImplementation(async (path: string) => {
    if (path.startsWith("/api/events")) return (o.events ?? (() => recentEvents))();
    if (path.startsWith("/api/runs")) return (o.runs ?? (() => runs))();
    throw new ApiError("Not Found", 404);
  });
}

const view = (statusResp: StatusResponse | null, offline = false) =>
  render(<OverviewView statusResp={statusResp} offline={offline} refreshStatus={vi.fn()} />);

/** The StatCard whose label is `label`. */
const stat = (label: string) => screen.getByText(label).parentElement!.parentElement!;
const hero = () => screen.getByRole("region", { name: "Trạng thái hiện tại" });

beforeEach(() => {
  apiMock.mockReset();
  route();
});

describe("OverviewView", () => {
  it("asks for the last 24 h of events and the run list", async () => {
    view(SCENARIOS.idle);
    await waitFor(() => expect(apiMock).toHaveBeenCalledTimes(2));
    const paths = apiMock.mock.calls.map(([p]) => p);
    const since = Number(/since=(\d+)/.exec(paths.find((p) => p.startsWith("/api/events"))!)![1]);
    expect(Math.abs(Date.now() / 1000 - 86400 - since)).toBeLessThan(5);
    expect(paths).toContain("/api/runs?limit=50");
  });

  it("loading: placeholders, and no made-up figures", () => {
    route({ events: () => new Promise(() => {}), runs: () => new Promise(() => {}) });
    view(SCENARIOS.idle);
    expect(screen.getAllByText("Đang tải…").length).toBeGreaterThan(0);
    expect(stat("Lần chạy")).toHaveTextContent("–");
    expect(stat("Sự kiện Nguy hiểm")).toHaveTextContent("–");
  });

  it("data: counts of the last 24 h, the strip, and the six newest events with pictures", async () => {
    view(SCENARIOS.idle);
    await waitFor(() => expect(stat("Lần chạy")).toHaveTextContent("6"));
    expect(stat("Sự kiện Nghi ngờ")).toHaveTextContent("6");
    expect(stat("Sự kiện Nguy hiểm")).toHaveTextContent("4");
    expect(screen.getByRole("table")).toHaveClass("sr-only");
    const latest = screen.getByRole("region", { name: "Sự kiện mới nhất" });
    expect(within(latest).getAllByRole("listitem")).toHaveLength(6);
    expect(hero()).toHaveTextContent("Lần cảnh báo gần nhất: 6 phút trước");
  });

  it("empty: zeros, the empty strip, and no alert in 24 h", async () => {
    route({ events: () => ({ events: [] }), runs: () => ({ runs: [] }) });
    view(SCENARIOS.idle);
    await screen.findByText("Không có sự kiện trong 24 giờ qua");
    expect(stat("Lần chạy")).toHaveTextContent("0");
    expect(stat("Sự kiện Nguy hiểm")).toHaveTextContent("0");
    expect(stat("Cảnh báo gần nhất")).toHaveTextContent("–");
    expect(hero()).toHaveTextContent("Chưa có cảnh báo trong 24 giờ");
  });

  it("error: says so and retries", async () => {
    route({ events: () => { throw new ApiError("Không kết nối được máy chủ", 0); } });
    view(SCENARIOS.idle);
    await screen.findByText("Không tải được dữ liệu");
    expect(stat("Lần chạy")).toHaveTextContent("–");
    route();
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    await waitFor(() => expect(stat("Lần chạy")).toHaveTextContent("6"));
    expect(screen.queryByText("Không tải được dữ liệu")).toBeNull();
  });

  it("hero: no session → says so and offers to start one or test a video", async () => {
    view(SCENARIOS.idle);
    expect(hero()).toHaveTextContent("Không có phiên nào đang chạy");
    expect(within(hero()).getByRole("link", { name: "Bắt đầu giám sát" })).toHaveAttribute("href", "#/live");
    expect(within(hero()).getByRole("link", { name: "Kiểm thử video" })).toHaveAttribute("href", "#/video");
    expect(screen.getByText("Chưa có hình camera")).toBeInTheDocument();
    await waitFor(() => expect(apiMock).toHaveBeenCalled());
  });

  it("hero: camera lost never hides Nguy hiểm; the camera picture is shown", async () => {
    view(SCENARIOS.danger_camera_lost);
    expect(hero()).toHaveTextContent("Nguy hiểm");
    expect(hero()).toHaveTextContent("Mất camera");
    expect(hero()).toHaveClass("bg-danger-solid");
    expect(screen.getByRole("img", { name: "Hình trực tiếp từ camera" })).toHaveAttribute("src", "/api/stream.mjpg?run=42");
    await waitFor(() => expect(apiMock).toHaveBeenCalled());
  });

  it("hero: a finished run's leftover status is not shown as the current level", async () => {
    view(SCENARIOS.error);
    expect(hero()).toHaveTextContent("Không có phiên nào đang chạy");
    expect(hero()).not.toHaveTextContent("An toàn"); // the leftover status.json of run #41 says safe
    await waitFor(() => expect(apiMock).toHaveBeenCalled());
  });

  it("reloads when the active run changes", async () => {
    const { rerender } = view(SCENARIOS.safe);
    await waitFor(() => expect(apiMock).toHaveBeenCalledTimes(2));
    await screen.findByText("Sự kiện Nguy hiểm");
    await waitFor(() => expect(stat("Lần chạy")).toHaveTextContent("6"));
    rerender(<OverviewView statusResp={SCENARIOS.idle} offline={false} refreshStatus={vi.fn()} />);
    await waitFor(() => expect(apiMock).toHaveBeenCalledTimes(4));
  });
});
