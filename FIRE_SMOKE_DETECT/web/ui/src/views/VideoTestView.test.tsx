import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { SCENARIOS, models, runDetail, videos } from "../../mock/fixtures";
import { api, ApiError } from "../api/client";
import type { StatusResponse } from "../api/types";
import { useEndedVideoRun } from "../hooks/useEndedVideoRun";
import { canOpenLocally } from "./VideoResult";
import { VideoTestView } from "./VideoTestView";

vi.mock("../api/client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("../api/client")>();
  return { ...mod, api: vi.fn() };
});
const apiMock = vi.mocked(api);

type Init = { method?: string; body?: unknown };
type Handler = (init: Init) => unknown;

const keyOf = (path: string, init: Init = {}) => `${init.method ?? (init.body === undefined ? "GET" : "POST")} ${path}`;

/** Route api() calls by "METHOD path"; a video start answers run #40 (as the mock server), other POSTs {ok:true}, unknown GETs 404. */
function route(over: Record<string, Handler> = {}) {
  apiMock.mockImplementation(async (path: string, init: Init = {}) => {
    const key = keyOf(path, init);
    if (key in over) return over[key](init);
    if (key === "GET /api/models") return models;
    if (key === "GET /api/videos") return videos;
    if (key === "GET /api/runs/40") return runDetail;
    if (key === "POST /api/runs") return SCENARIOS.video_running.active;
    if (key.startsWith("POST ")) return { ok: true };
    throw new ApiError("Not Found", 404);
  });
}

const calls = (key: string) => apiMock.mock.calls.filter(([p, i]) => keyOf(p, i as Init | undefined) === key);

interface HarnessProps { s: StatusResponse | null; refresh: () => void; offline: boolean; shown: boolean }

/** As App: the ended video run is tracked next to the poll, outside the view (which unmounts on a tab switch). */
function Harness({ s, refresh, offline, shown }: HarnessProps) {
  const ended = useEndedVideoRun(s);
  return shown ? <VideoTestView statusResp={s} offline={offline} refreshStatus={refresh} endedVideoRun={ended} /> : null;
}

function view(statusResp: StatusResponse | null, refresh = vi.fn(), offline = false) {
  const el = (s: StatusResponse | null, shown = true) => <Harness s={s} refresh={refresh} offline={offline} shown={shown} />;
  const utils = render(el(statusResp));
  return {
    ...utils,
    refresh,
    /** New poll result; `shown: false` = the user is on another tab. */
    update: (s: StatusResponse | null, shown = true) => utils.rerender(el(s, shown)),
  };
}

const RUN = "Chạy kiểm thử";
const ACK = "Đã kiểm tra — an toàn";
const RUNNING = SCENARIOS.video_running;
const LIST = "Chọn từ danh sách";
const PATH = "Đường dẫn / RTSP";

async function ready() {
  await waitFor(() => expect(screen.getByLabelText("Model")).toHaveValue("yolo11n_fire_v3"));
  await screen.findByRole("option", { name: "kitchen_fire_01.mp4 · 12.4 MB" });
}

beforeEach(() => {
  apiMock.mockReset();
  route();
});
afterEach(() => {
  vi.useRealTimers();
});

describe("VideoTestView — source", () => {
  it("lists /api/videos grouped by folder, '.' as Thư mục gốc, with sizes", async () => {
    view(SCENARIOS.idle);
    await ready();
    const select = screen.getByLabelText("Video trong dự án");
    const groups = [...select.querySelectorAll("optgroup")].map((g) => g.label);
    expect(groups).toEqual(["DATA/eval/fire", "DATA/eval/smoke", "DATA/eval/nhieu_moi", "Thư mục gốc"]);
    expect(within(select).getByRole("option", { name: "demo.mp4 · 3.1 MB" })).toBeInTheDocument();
    expect(select).toHaveValue("");
  });

  it("only the chosen source is sent: typed path in path mode, the selected video back in list mode", async () => {
    const { update } = view(SCENARIOS.idle);
    await ready();
    fireEvent.change(screen.getByLabelText("Video trong dự án"), { target: { value: "DATA/eval/fire/warehouse_fire.mp4" } });
    fireEvent.click(screen.getByRole("radio", { name: PATH }));
    expect(screen.queryByLabelText("Video trong dự án")).toBeNull();
    fireEvent.change(screen.getByLabelText("Đường dẫn file hoặc link RTSP"), { target: { value: "  D:\\video\\bep.mp4 " } });
    fireEvent.click(screen.getByRole("button", { name: RUN }));
    await waitFor(() => expect(calls("POST /api/runs")).toHaveLength(1));
    expect(calls("POST /api/runs")[0][1]).toEqual({
      method: "POST",
      body: { kind: "video", source: "D:\\video\\bep.mp4", model: "yolo11n_fire_v3", conf: 0.25, engine: "" },
    });

    // Run #40 never shows up: the button frees up after a few polls without it.
    await screen.findByText("Đã bắt đầu lần chạy #40. Đang nạp model…");
    for (let i = 0; i < 3; i++) update({ ...SCENARIOS.idle });
    fireEvent.click(screen.getByRole("radio", { name: LIST }));
    expect(screen.getByLabelText("Video trong dự án")).toHaveValue("DATA/eval/fire/warehouse_fire.mp4");
    fireEvent.click(screen.getByRole("button", { name: RUN }));
    await waitFor(() => expect(calls("POST /api/runs")).toHaveLength(2));
    expect((calls("POST /api/runs")[1][1] as Init).body).toMatchObject({ kind: "video", source: "DATA/eval/fire/warehouse_fire.mp4" });
  });

  it("an empty source is flagged on its field and nothing is posted", async () => {
    view(SCENARIOS.idle);
    await ready();
    fireEvent.click(screen.getByRole("button", { name: RUN }));
    expect(await screen.findByText("Chọn một video trong danh sách.")).toBeInTheDocument();
    expect(screen.getByLabelText("Video trong dự án")).toHaveAttribute("aria-invalid", "true");
    fireEvent.click(screen.getByRole("radio", { name: PATH }));
    fireEvent.change(screen.getByLabelText("Đường dẫn file hoặc link RTSP"), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: RUN }));
    expect(await screen.findByText("Nhập đường dẫn file video hoặc link rtsp://.")).toBeInTheDocument();
    expect(calls("POST /api/runs")).toHaveLength(0);
  });

  it("video list: error with retry, then an empty list offers the path mode", async () => {
    let fail = true;
    route({
      "GET /api/videos": () => {
        if (fail) throw new ApiError("Không kết nối được máy chủ", 0);
        return { videos: [] };
      },
    });
    view(SCENARIOS.idle);
    expect(await screen.findByText("Không kết nối được máy chủ")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: RUN }));
    expect(await screen.findByText("Chọn một video trong danh sách.")).toBeInTheDocument();
    fail = false;
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByText("Chưa có video trong dự án")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Nhập đường dẫn" }));
    expect(screen.getByRole("radio", { name: PATH })).toBeChecked();
    expect(screen.getByLabelText("Đường dẫn file hoặc link RTSP")).toBeInTheDocument();
  });
});

describe("VideoTestView — running", () => {
  it("Start posts, says which run started, refreshes and stays disabled until the run shows up", async () => {
    route({ "POST /api/runs": () => RUNNING.active });
    const { refresh, update } = view(SCENARIOS.idle);
    await ready();
    fireEvent.change(screen.getByLabelText("Video trong dự án"), { target: { value: "DATA/eval/fire/kitchen_fire_01.mp4" } });
    fireEvent.click(screen.getByRole("button", { name: RUN }));
    const ok = "Đã bắt đầu lần chạy #40. Đang nạp model…";
    await screen.findByText(ok);
    expect(refresh).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: RUN })).toBeDisabled();
    fireEvent.submit(screen.getByRole("form", { name: "Cấu hình kiểm thử" }));
    expect(calls("POST /api/runs")).toHaveLength(1);
    update({ ...SCENARIOS.idle });
    expect(screen.getByRole("button", { name: RUN })).toBeDisabled();
    update(RUNNING);
    expect(screen.getByRole("button", { name: "Dừng" })).toBeEnabled();
    expect(screen.getByText(ok)).toBeInTheDocument();
  });

  it("a 409 from Start is shown inline, verbatim", async () => {
    route({
      "POST /api/runs": () => {
        throw new ApiError("Dang co lan chay #42 (live) - dung no truoc", 409);
      },
    });
    view(SCENARIOS.idle);
    await ready();
    fireEvent.change(screen.getByLabelText("Video trong dự án"), { target: { value: "demo.mp4" } });
    fireEvent.click(screen.getByRole("button", { name: RUN }));
    const msg = await screen.findByText("Dang co lan chay #42 (live) - dung no truoc");
    expect(msg.closest("[role=status]")).not.toBeNull();
    expect(screen.getByRole("button", { name: RUN })).toBeEnabled();
  });

  it("seek bar posts the released position to the running test", async () => {
    route();
    const refresh = vi.fn();
    view(RUNNING, refresh);
    const bar = screen.getByRole("slider", { name: "Tua video" });
    fireEvent.change(bar, { target: { value: "60" } });
    fireEvent.pointerUp(bar);
    await waitFor(() => expect(calls("POST /api/runs/40/seek")).toHaveLength(1));
    expect(calls("POST /api/runs/40/seek")[0][1]).toEqual({ method: "POST", body: { t: 60 } });
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("shows banner, frame stream, seek bar and readouts of the running video", async () => {
    view(RUNNING);
    expect(screen.getByRole("alert")).toHaveTextContent("Nghi ngờ");
    expect(screen.getByText("Khói nhẹ 3/5 khung")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Khung hình đang xử lý" })).toHaveAttribute("src", "/api/stream.mjpg?run=40");
    // a running file test shows its position on a seek bar (drag to jump) instead of the plain progress bar
    const bar = screen.getByRole("slider", { name: "Tua video" });
    expect(bar).toHaveValue("31");
    expect(bar).toHaveAttribute("aria-valuetext", "00:31 / 01:35");
    expect(screen.queryByRole("progressbar")).toBeNull();
    const r = screen.getByRole("region", { name: "Số liệu lần chạy" });
    for (const t of ["30.1 fps", "22%", "21.4 ms", "Sự kiện2"]) expect(r).toHaveTextContent(t);
    const d = screen.getByRole("region", { name: "Chi tiết lần chạy" });
    expect(within(d).getByText("00:31 / 01:35")).toBeInTheDocument();
    expect(within(d).getByText("Nghi ngờ")).toBeInTheDocument();
    expect(await screen.findByLabelText("Video trong dự án")).toBeDisabled();
    expect(screen.getByRole("radio", { name: PATH })).toBeDisabled();
  });

  it("without a duration (RTSP) there is no progress bar", () => {
    view({ ...RUNNING, status: { ...RUNNING.status!, progress: null, duration: null } });
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(within(screen.getByRole("region", { name: "Chi tiết lần chạy" })).getByText("00:31 / –")).toBeInTheDocument();
  });

  it("a danger offers the ack button, which posts ack and refreshes", async () => {
    const { refresh } = view({ ...RUNNING, status: { ...RUNNING.status!, level: "danger", observed: "danger" } });
    fireEvent.click(screen.getByRole("button", { name: ACK }));
    await screen.findByText("Đã xác nhận. Nếu vẫn còn lửa, hệ thống sẽ báo lại ngay.");
    expect(apiMock).toHaveBeenCalledWith("/api/runs/40/ack", { method: "POST" });
    expect(refresh).toHaveBeenCalled();
  });

  it("Stop asks first, then offers Buộc dừng after 15 s; the timer dies with the run", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["setTimeout", "clearTimeout"] });
    const { refresh, update, unmount } = view(RUNNING);
    fireEvent.click(screen.getByRole("button", { name: "Dừng" }));
    const dialog = screen.getByRole("dialog", { name: "Dừng kiểm thử?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Dừng" }));
    await screen.findByText("Đang dừng… (worker ghi nốt kết quả)");
    expect(apiMock).toHaveBeenCalledWith("/api/runs/40/stop", { method: "POST" });
    expect(vi.getTimerCount()).toBe(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15000);
    });
    fireEvent.click(screen.getByRole("button", { name: "Buộc dừng" }));
    await waitFor(() => expect(apiMock).toHaveBeenCalledWith("/api/runs/40/stop?force=true", { method: "POST" }));
    expect(refresh).toHaveBeenCalled();

    update(RUNNING);
    // Still "Đang dừng…" for this run: the button is disabled, no second timer.
    expect(screen.getByRole("button", { name: "Đang dừng…" })).toBeDisabled();
    update(SCENARIOS.idle);
    expect(vi.getTimerCount()).toBe(0);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("a running live session blocks Start, links to the Live tab, and its status is not shown", () => {
    view(SCENARIOS.danger);
    expect(screen.getByText("Đang có phiên giám sát trực tiếp #42. Dừng phiên đó để kiểm thử video.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Giám sát trực tiếp/ })).toHaveAttribute("href", "#/live");
    expect(screen.getByRole("button", { name: RUN })).toBeDisabled();
    expect(screen.queryByRole("button", { name: ACK })).toBeNull();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("first load shows a placeholder; offline shows the offline state", () => {
    const { unmount } = view(null);
    expect(screen.getAllByText("Đang tải…").length).toBeGreaterThan(0);
    unmount();
    view(null, vi.fn(), true);
    expect(screen.getAllByText("Mất kết nối máy chủ").length).toBeGreaterThan(0);
  });
});

describe("VideoTestView — result", () => {
  it("when the video run ends, loads its result with chart, events and Mở video trên máy chủ", async () => {
    const { update, refresh } = view(RUNNING);
    update(SCENARIOS.idle);
    expect(await screen.findByText("Lần chạy #40: Xong")).toBeInTheDocument();
    const result = await screen.findByRole("region", { name: "Kết quả lần chạy #40" });
    expect(within(result).getByRole("heading", { name: "Theo từng phút" })).toBeInTheDocument();
    expect(within(result).getAllByRole("button", { name: /Xem ảnh lớn/ }).length).toBe(6);
    fireEvent.click(within(result).getByRole("button", { name: "Mở video trên máy chủ" }));
    await within(result).findByText("Đã mở video trên máy chủ.");
    expect(apiMock).toHaveBeenCalledWith("/api/runs/40/open", { method: "POST" });
    expect(refresh).not.toHaveBeenCalled();
  });

  it("a run that ends while the user is on another tab still shows its result on return", async () => {
    const { update } = view(RUNNING);
    update(RUNNING, false); // switch tab: the view unmounts
    update(SCENARIOS.idle, false); // the run ends meanwhile
    expect(calls("GET /api/runs/40")).toHaveLength(0);
    update(SCENARIOS.idle, true); // back to Kiểm thử video
    const result = await screen.findByRole("region", { name: "Kết quả lần chạy #40" });
    expect(await within(result).findByRole("heading", { name: "Theo từng phút" })).toBeInTheDocument();
    expect(await screen.findByText("Lần chạy #40: Xong")).toBeInTheDocument();
  });

  it("an open error is shown verbatim", async () => {
    route({
      "POST /api/runs/40/open": () => {
        throw new ApiError("Chi mo duoc tu chinh may chay app", 403);
      },
    });
    const { update } = view(RUNNING);
    update(SCENARIOS.idle);
    const result = await screen.findByRole("region", { name: "Kết quả lần chạy #40" });
    fireEvent.click(await within(result).findByRole("button", { name: "Mở video trên máy chủ" }));
    expect(await within(result).findByText("Chi mo duoc tu chinh may chay app")).toBeInTheDocument();
  });

  it("no annotated video file → no open button", async () => {
    route({ "GET /api/runs/40": () => ({ ...runDetail, video: null }) });
    const { update } = view(RUNNING);
    update(SCENARIOS.idle);
    const result = await screen.findByRole("region", { name: "Kết quả lần chạy #40" });
    await within(result).findByRole("heading", { name: "Theo từng phút" });
    expect(within(result).queryByRole("button", { name: "Mở video trên máy chủ" })).toBeNull();
  });

  it("result: an error is shown with a retry", async () => {
    let fail = true;
    route({
      "GET /api/runs/40": () => {
        if (fail) throw new ApiError("Khong co lan chay nay", 404);
        return runDetail;
      },
    });
    const { update } = view(RUNNING);
    update(SCENARIOS.idle);
    expect(await screen.findByText("Khong co lan chay nay")).toBeInTheDocument();
    fail = false;
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByRole("heading", { name: "Theo từng phút" })).toBeInTheDocument();
  });

  it("an error run says so; a new Start clears the old result", async () => {
    route({
      "GET /api/runs/40": () => ({ ...runDetail, run: { ...runDetail.run, status: "error", summary: { error: "Không mở được nguồn video" } } }),
      "POST /api/runs": () => ({ ...RUNNING.active, id: 41 }),
    });
    const { update } = view(RUNNING);
    update(SCENARIOS.idle);
    expect(await screen.findByText("Lần chạy #40: Lỗi (Không mở được nguồn video)")).toBeInTheDocument();
    await screen.findByRole("region", { name: "Kết quả lần chạy #40" });
    await ready();
    fireEvent.change(screen.getByLabelText("Video trong dự án"), { target: { value: "demo.mp4" } });
    fireEvent.click(screen.getByRole("button", { name: RUN }));
    await screen.findByText("Đã bắt đầu lần chạy #41. Đang nạp model…");
    expect(screen.queryByRole("region", { name: "Kết quả lần chạy #40" })).toBeNull();
  });

  it("a live session ending does not load a video result", async () => {
    const { update } = view(SCENARIOS.safe);
    update(SCENARIOS.idle);
    await waitFor(() => expect(calls("GET /api/videos")).toHaveLength(1));
    expect(calls("GET /api/runs/42")).toHaveLength(0);
    expect(screen.queryByRole("region", { name: /Kết quả lần chạy/ })).toBeNull();
  });

  it("the open button is for this machine only", () => {
    expect(canOpenLocally("localhost")).toBe(true);
    expect(canOpenLocally("127.0.0.1")).toBe(true);
    expect(canOpenLocally("[::1]")).toBe(true);
    expect(canOpenLocally("192.168.1.20")).toBe(false);
    expect(canOpenLocally("firewatch.local")).toBe(false);
  });
});
