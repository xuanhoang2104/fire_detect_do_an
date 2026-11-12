import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { SCENARIOS, camera, models, runDetail } from "../../mock/fixtures";
import { api, ApiError } from "../api/client";
import type { RunDetail, StatusResponse } from "../api/types";
import { LiveView } from "./LiveView";

vi.mock("../api/client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("../api/client")>();
  return { ...mod, api: vi.fn() };
});
const apiMock = vi.mocked(api);

type Init = { method?: string; body?: unknown };
type Handler = (init: Init) => unknown;

const LIVE_DETAIL: RunDetail = {
  ...runDetail,
  run: { ...runDetail.run, id: 42, kind: "live", status: "stopped" },
  rel_dir: "42_live",
};

/** Route api() calls by "METHOD path"; unknown POSTs answer {ok:true}, unknown GETs 404. */
function route(over: Record<string, Handler> = {}) {
  apiMock.mockImplementation(async (path: string, init: Init = {}) => {
    const key = `${init.method ?? (init.body === undefined ? "GET" : "POST")} ${path}`;
    if (key in over) return over[key](init);
    if (key === "GET /api/models") return models;
    if (key === "GET /api/camera") return camera;
    if (key === "GET /api/runs/42") return LIVE_DETAIL;
    if (key.startsWith("POST ")) return { ok: true };
    throw new ApiError("Not Found", 404);
  });
}

const calls = (key: string) =>
  apiMock.mock.calls.filter(([p, i]) => `${(i as Init | undefined)?.method ?? ((i as Init | undefined)?.body === undefined ? "GET" : "POST")} ${p}` === key);

function view(statusResp: StatusResponse | null, refresh = vi.fn(), offline = false) {
  const utils = render(<LiveView statusResp={statusResp} offline={offline} refreshStatus={refresh} />);
  return {
    ...utils,
    refresh,
    update: (s: StatusResponse | null) => utils.rerender(<LiveView statusResp={s} offline={offline} refreshStatus={refresh} />),
  };
}

const START = "Bắt đầu giám sát";
const ACK = "Đã kiểm tra — an toàn";

beforeEach(() => {
  apiMock.mockReset();
  route();
});
afterEach(() => {
  vi.useRealTimers();
});

describe("LiveView", () => {
  it("shows the ack button for a v2 danger that is not latched, and posts ack", async () => {
    const { refresh } = view(SCENARIOS.v2_danger_unlatched);
    fireEvent.click(screen.getByRole("button", { name: ACK }));
    await screen.findByText("Đã xác nhận. Nếu vẫn còn lửa, hệ thống sẽ báo lại ngay.");
    expect(apiMock).toHaveBeenCalledWith("/api/runs/42/ack", { method: "POST" });
    expect(refresh).toHaveBeenCalled();
  });

  it("Start sends kind/ip/model/conf/engine with the prefilled IP and recommended model", async () => {
    const { refresh } = view(SCENARIOS.idle);
    route({ "POST /api/runs": () => ({ ...LIVE_DETAIL.run, id: 43, status: "running" }) });
    await waitFor(() => expect(screen.getByLabelText("Địa chỉ IP camera")).toHaveValue("192.168.1.64"));
    await waitFor(() => expect(screen.getByLabelText("Model")).toHaveValue("yolo11n_fire_v3"));
    fireEvent.click(screen.getByRole("button", { name: START }));
    await screen.findByText("Đã bắt đầu phiên giám sát #43. Đang nạp model và kết nối camera…");
    expect(apiMock).toHaveBeenCalledWith("/api/runs", {
      method: "POST",
      body: { kind: "live", ip: "192.168.1.64", model: "yolo11n_fire_v3", conf: 0.25, engine: "" },
    });
    expect(refresh).toHaveBeenCalled();
  });

  it("after a successful Start the button stays disabled until the run shows up", async () => {
    route({ "POST /api/runs": () => ({ ...LIVE_DETAIL.run, id: 42, status: "running" }) });
    const { update } = view(SCENARIOS.idle);
    await waitFor(() => expect(screen.getByLabelText("Model")).toHaveValue("yolo11n_fire_v3"));
    fireEvent.click(screen.getByRole("button", { name: START }));
    const ok = "Đã bắt đầu phiên giám sát #42. Đang nạp model và kết nối camera…";
    await screen.findByText(ok);
    expect(screen.getByRole("button", { name: START })).toBeDisabled();
    fireEvent.submit(screen.getByRole("form", { name: "Cấu hình giám sát" }));
    expect(calls("POST /api/runs")).toHaveLength(1);
    update({ ...SCENARIOS.idle }); // a poll that does not show the run yet
    expect(screen.getByRole("button", { name: START })).toBeDisabled();
    update(SCENARIOS.safe); // run 42 is now active: own success message stays
    expect(screen.getByRole("button", { name: "Dừng" })).toBeEnabled();
    expect(screen.getByText(ok)).toBeInTheDocument();
  });

  it("a Start that never shows up releases the button after a few polls", async () => {
    route({ "POST /api/runs": () => ({ ...LIVE_DETAIL.run, id: 43, status: "running" }) });
    const { update } = view(SCENARIOS.idle);
    await waitFor(() => expect(screen.getByLabelText("Model")).toHaveValue("yolo11n_fire_v3"));
    fireEvent.click(screen.getByRole("button", { name: START }));
    await screen.findByText(/Đã bắt đầu phiên giám sát #43/);
    for (let i = 0; i < 3; i++) update({ ...SCENARIOS.idle });
    expect(screen.getByRole("button", { name: START })).toBeEnabled();
  });

  it("a session started elsewhere clears the previous session's end message", async () => {
    const { update } = view(SCENARIOS.safe);
    update(SCENARIOS.idle);
    await screen.findByText("Phiên #42: Đã dừng");
    update({ ...SCENARIOS.safe, active: { ...SCENARIOS.safe.active!, id: 43 }, status: { ...SCENARIOS.safe.status!, run_id: 43 } });
    expect(screen.queryByText("Phiên #42: Đã dừng")).toBeNull();
  });

  it("a 409 from Start is shown inline, verbatim", async () => {
    route({
      "POST /api/runs": () => {
        throw new ApiError("Dang co lan chay #40 (video) - dung no truoc", 409);
      },
    });
    view(SCENARIOS.idle);
    await waitFor(() => expect(screen.getByLabelText("Model")).toHaveValue("yolo11n_fire_v3"));
    fireEvent.click(screen.getByRole("button", { name: START }));
    const msg = await screen.findByText("Dang co lan chay #40 (video) - dung no truoc");
    expect(msg.closest("[role=status]")).not.toBeNull();
    expect(screen.getByRole("button", { name: START })).toBeEnabled();
  });

  it("danger latched + camera lost: both shown, ack offered, viewer streams the run", () => {
    view(SCENARIOS.danger_camera_lost);
    const live = screen.getByRole("alert");
    expect(live).toHaveTextContent("Nguy hiểm (đã chốt)");
    expect(live).toHaveTextContent("Mất camera");
    expect(screen.getByRole("button", { name: ACK })).toBeEnabled();
    expect(screen.getByRole("img", { name: "Hình trực tiếp từ camera" })).toHaveAttribute("src", "/api/stream.mjpg?run=42");
  });

  it("readouts follow the live status", () => {
    view(SCENARIOS.safe);
    const r = screen.getByRole("region", { name: "Số liệu phiên" });
    for (const t of ["15.0 fps", "21%", "18.6 ms"]) expect(r).toHaveTextContent(t);
    const d = screen.getByRole("region", { name: "Chi tiết phiên" });
    for (const t of ["192.168.1.64", "Đang bật", "12:34"]) {
      expect(within(d).getByText(t)).toBeInTheDocument();
    }
    expect(screen.getByText("Trực tiếp")).toBeInTheDocument();
  });

  it("a finished run's lingering status is not treated as live", () => {
    view(SCENARIOS.error);
    expect(screen.queryByRole("button", { name: ACK })).toBeNull();
    expect(screen.getByText("Chưa giám sát")).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "Hình trực tiếp từ camera" })).toBeNull();
    expect(screen.getByRole("button", { name: START })).toBeEnabled();
  });

  it("a running video test blocks Start and links to the Video tab; its status never reaches the banner", () => {
    const st = SCENARIOS.danger.status!;
    view({ active: { ...SCENARIOS.danger.active!, id: 40, kind: "video" }, status: { ...st, run_id: 40, kind: "video" } });
    expect(screen.getByText("Đang có phiên kiểm thử video #40. Dừng phiên đó để giám sát.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Kiểm thử video/ })).toHaveAttribute("href", "#/video");
    expect(screen.getByRole("button", { name: START })).toBeDisabled();
    expect(screen.getAllByText(/phiên kiểm thử video #40/)).toHaveLength(1);
    expect(screen.queryByRole("button", { name: ACK })).toBeNull();
  });

  it("fetches the session's events only when status.events changes", async () => {
    const { update } = view(SCENARIOS.safe);
    expect(screen.getByRole("heading", { name: "Sự kiện của phiên này" })).toBeInTheDocument();
    await waitFor(() => expect(calls("GET /api/runs/42")).toHaveLength(1));
    await screen.findAllByRole("button", { name: /Xem ảnh lớn/ });
    update({ ...SCENARIOS.safe, status: { ...SCENARIOS.safe.status!, t: 760 } });
    update({ ...SCENARIOS.safe, status: { ...SCENARIOS.safe.status!, t: 761 } });
    expect(calls("GET /api/runs/42")).toHaveLength(1);
    update({ ...SCENARIOS.safe, status: { ...SCENARIOS.safe.status!, events: 2 } });
    await waitFor(() => expect(calls("GET /api/runs/42")).toHaveLength(2));
  });

  it("events: an error is shown with a retry", async () => {
    let fail = true;
    route({
      "GET /api/runs/42": () => {
        if (fail) throw new ApiError("Khong co lan chay nay", 404);
        return LIVE_DETAIL;
      },
    });
    view(SCENARIOS.safe);
    expect(await screen.findByText("Khong co lan chay nay")).toBeInTheDocument();
    fail = false;
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    await screen.findAllByRole("button", { name: /Xem ảnh lớn/ });
  });

  it("Stop asks first, then offers Buộc dừng after 15 s while the run is still going", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["setTimeout", "clearTimeout"] });
    const { refresh } = view(SCENARIOS.safe);
    fireEvent.click(screen.getByRole("button", { name: "Dừng" }));
    const dialog = screen.getByRole("dialog", { name: "Dừng giám sát?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Dừng" }));
    await screen.findByText("Đang dừng… (worker ghi nốt kết quả)");
    expect(apiMock).toHaveBeenCalledWith("/api/runs/42/stop", { method: "POST" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("button", { name: "Buộc dừng" })).toBeNull();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(15000);
    });
    fireEvent.click(screen.getByRole("button", { name: "Buộc dừng" }));
    await waitFor(() => expect(apiMock).toHaveBeenCalledWith("/api/runs/42/stop?force=true", { method: "POST" }));
    expect(refresh).toHaveBeenCalled();
  });

  it("the force-stop timer is cancelled when the run stops and on unmount", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["setTimeout", "clearTimeout"] });
    const { update, unmount } = view(SCENARIOS.safe);
    fireEvent.click(screen.getByRole("button", { name: "Dừng" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dừng" }));
    await screen.findByText("Đang dừng… (worker ghi nốt kết quả)");
    expect(vi.getTimerCount()).toBe(1);

    update(SCENARIOS.idle);
    expect(vi.getTimerCount()).toBe(0);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(16000);
    });
    update(SCENARIOS.safe); // same run id visible again: a leaked timer would have armed Buộc dừng
    expect(screen.queryByRole("button", { name: "Buộc dừng" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Dừng" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dừng" }));
    await screen.findByText("Đang dừng… (worker ghi nốt kết quả)");
    expect(vi.getTimerCount()).toBe(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("says how the session ended once it is no longer active", async () => {
    const { update } = view(SCENARIOS.safe);
    update(SCENARIOS.idle);
    expect(await screen.findByText("Phiên #42: Đã dừng")).toBeInTheDocument();
  });

  it("Chuyển sang IP này posts the typed IP to the running session", async () => {
    view(SCENARIOS.safe);
    await waitFor(() => expect(screen.getByLabelText("Địa chỉ IP camera")).toHaveValue("192.168.1.64"));
    fireEvent.change(screen.getByLabelText("Địa chỉ IP camera"), { target: { value: " 192.168.1.70 " } });
    fireEvent.click(screen.getByRole("button", { name: "Chuyển sang IP này" }));
    await screen.findByText("Đã gửi lệnh chuyển camera.");
    expect(apiMock).toHaveBeenCalledWith("/api/runs/42/camera", { method: "POST", body: { ip: "192.168.1.70" } });
  });

  it("a failed camera test suggests discovery without starting it", async () => {
    route({ "POST /api/camera/test": () => ({ ok: false, saved: false, ip: "192.168.1.64", message: "x" }) });
    view(SCENARIOS.idle);
    await waitFor(() => expect(screen.getByLabelText("Địa chỉ IP camera")).toHaveValue("192.168.1.64"));
    fireEvent.click(screen.getByRole("button", { name: "Kết nối thử" }));
    await screen.findByText(/Không mở được camera ở 192\.168\.1\.64/);
    expect(apiMock).toHaveBeenCalledWith("/api/camera/test", { method: "POST", body: { ip: "192.168.1.64" } });
    expect(calls("POST /api/camera/discover")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Tự dò camera" }));
    await waitFor(() => expect(calls("POST /api/camera/discover")).toHaveLength(1));
  });

  it("editing the IP clears the camera test's result, which was about the old address", async () => {
    route({ "POST /api/camera/test": () => ({ ok: false, saved: false, ip: "192.168.1.64", message: "x" }) });
    view(SCENARIOS.idle);
    await waitFor(() => expect(screen.getByLabelText("Địa chỉ IP camera")).toHaveValue("192.168.1.64"));
    fireEvent.click(screen.getByRole("button", { name: "Kết nối thử" }));
    await screen.findByText(/Không mở được camera ở 192\.168\.1\.64/);
    fireEvent.change(screen.getByLabelText("Địa chỉ IP camera"), { target: { value: "192.168.1.70" } });
    expect(screen.queryByText(/Không mở được camera ở/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Tự dò camera" })).toBeNull();
  });

  it("a successful camera test says connected and saved", async () => {
    route({ "POST /api/camera/test": () => ({ ok: true, saved: true, ip: "192.168.1.64", message: "x" }) });
    view(SCENARIOS.idle);
    await waitFor(() => expect(screen.getByLabelText("Địa chỉ IP camera")).toHaveValue("192.168.1.64"));
    fireEvent.click(screen.getByRole("button", { name: "Kết nối thử" }));
    expect(await screen.findByText("Đã kết nối và đã lưu IP.")).toBeInTheDocument();
  });

  it("discovery shows a loading button, then a list whose Dùng fills the IP", async () => {
    let resolve: (v: unknown) => void = () => {};
    route({ "POST /api/camera/discover": () => new Promise((r) => (resolve = r)) });
    view(SCENARIOS.idle);
    await waitFor(() => expect(screen.getByLabelText("Địa chỉ IP camera")).toHaveValue("192.168.1.64"));
    fireEvent.click(screen.getByRole("button", { name: "Tự dò camera trong mạng" }));
    expect(screen.getByRole("button", { name: "Đang dò… có thể mất tới 40 giây" })).toBeDisabled();
    await act(async () => {
      resolve({ cameras: [{ ip: "192.168.1.70", ports: [554, 8000], verified: true }, { ip: "192.168.1.9", ports: [554], verified: false }] });
    });
    const list = screen.getByRole("list", { name: "Camera tìm thấy" });
    expect(within(list).getByText("cổng 554, 8000")).toBeInTheDocument();
    expect(within(list).getByText("Đã xác minh")).toBeInTheDocument();
    expect(within(list).getByText("Chưa xác minh")).toBeInTheDocument();
    fireEvent.click(within(list).getAllByRole("button", { name: /^Dùng/ })[0]);
    expect(screen.getByLabelText("Địa chỉ IP camera")).toHaveValue("192.168.1.70");
  });

  it("first load without status shows a placeholder; offline shows the offline state", () => {
    const { unmount } = view(null);
    expect(screen.getAllByText("Đang tải…").length).toBeGreaterThan(0);
    unmount();
    view(null, vi.fn(), true);
    expect(screen.getAllByText("Mất kết nối máy chủ").length).toBeGreaterThan(0);
  });
});
