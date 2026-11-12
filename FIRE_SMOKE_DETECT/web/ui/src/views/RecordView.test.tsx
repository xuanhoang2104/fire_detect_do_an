import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { camera, record, SCENARIOS } from "../../mock/fixtures";
import { api, ApiError } from "../api/client";
import type { RecordResponse, RecordStatus } from "../api/types";
import { RecordView } from "./RecordView";

vi.mock("../api/client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("../api/client")>();
  return { ...mod, api: vi.fn() };
});
const apiMock = vi.mocked(api);

type Init = { method?: string; body?: unknown };
type Handler = (init: Init) => unknown;

const STARTED = 1_800_000_000;
const RECORDING: RecordStatus = {
  recording: true, file: "bep_20261112_080000.mp4", dir: "D:/x/DATA/eval/nhieu_moi", frames: 300, elapsed: 20.4,
  seconds: 120, fps: 14.8, error: null, started_at: STARTED,
};

/** What GET /api/record answers next (tests change it between polls). */
let rec: RecordResponse;

function route(over: Record<string, Handler> = {}) {
  apiMock.mockImplementation(async (path: string, init: Init = {}) => {
    const key = `${init.method ?? "GET"} ${path.split("?")[0]}`;
    if (key in over) return over[key](init);
    if (key === "GET /api/camera") return camera;
    if (key === "GET /api/record") return { ...rec }; // a fresh object per answer, as fetch gives
    if (key === "POST /api/record/start") return { ok: true, file: RECORDING.file, status: RECORDING };
    if (key === "POST /api/record/stop") return { ok: true, status: rec.status };
    throw new ApiError("Not Found", 404);
  });
}

const calls = (method: string, path: string) =>
  apiMock.mock.calls.filter(([p, i]) => ((i as Init | undefined)?.method ?? "GET") === method && p.split("?")[0] === path);

function view(refresh = vi.fn()) {
  render(<RecordView statusResp={SCENARIOS.idle} offline={false} refreshStatus={refresh} />);
  return { refresh };
}

/** Let the 1 s record poll run once more. */
const tick = () => act(async () => {
  await vi.advanceTimersByTimeAsync(1000);
});

async function ready() {
  await waitFor(() => expect(screen.getByLabelText("Địa chỉ IP camera")).toHaveValue("192.168.1.64"));
  await waitFor(() => expect(screen.getByLabelText(/Thư mục lưu/)).toHaveValue("DATA/eval/nhieu_moi"));
}

beforeEach(() => {
  apiMock.mockReset();
  rec = structuredClone(record);
  route();
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["setTimeout", "clearTimeout"] });
});
afterEach(() => {
  vi.useRealTimers();
});

describe("RecordView — idle", () => {
  it("prefills the camera IP and default folder, and lists the folder's mp4 files", async () => {
    view();
    await ready();
    expect(screen.getByLabelText(/Thời lượng/)).toHaveValue(120);
    const files = screen.getByRole("table", { name: "Video trong thư mục DATA/eval/nhieu_moi" });
    const rows = within(files).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(2);
    expect(within(rows[0]).getByText("bep_20261110_201500.mp4")).toBeInTheDocument();
    expect(within(rows[0]).getByText("34.2 MB")).toBeInTheDocument();
    expect(within(rows[0]).getByText(/^\d\d\/\d\d \d\d:\d\d$/)).toBeInTheDocument();
    expect(screen.getByText("Chưa có hình")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Bắt đầu quay" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Dừng quay" })).toBeNull();
  });

  it("an empty folder says so; a bad folder shows the API error verbatim", async () => {
    rec.files = [];
    view();
    await ready();
    expect(screen.getByText("Chưa có video nào")).toBeInTheDocument();

    route({ "GET /api/record": () => { throw new ApiError("Thu muc phai nam trong DATA/: '../x'", 400); } });
    fireEvent.change(screen.getByLabelText(/Thư mục lưu/), { target: { value: "../x" } });
    fireEvent.blur(screen.getByLabelText(/Thư mục lưu/));
    expect(await screen.findByText("Thu muc phai nam trong DATA/: '../x'")).toBeInTheDocument();
    expect(calls("GET", "/api/record").at(-1)?.[0]).toBe("/api/record?folder=..%2Fx");
  });
});

describe("RecordView — recording", () => {
  it("Bắt đầu quay posts the form, then shows the preview, readouts and Dừng quay", async () => {
    const { refresh } = view();
    await ready();
    fireEvent.change(screen.getByLabelText(/Tên cảnh/), { target: { value: " bep " } });
    fireEvent.change(screen.getByLabelText(/Thời lượng/), { target: { value: "0" } });
    rec.status = RECORDING;
    fireEvent.click(screen.getByRole("button", { name: "Bắt đầu quay" }));
    await waitFor(() => expect(calls("POST", "/api/record/start")).toHaveLength(1));
    expect(calls("POST", "/api/record/start")[0][1]).toEqual({
      method: "POST",
      body: { ip: "192.168.1.64", folder: "DATA/eval/nhieu_moi", label: "bep", seconds: 0 },
    });
    expect(await screen.findByText("Đang kết nối camera và quay vào bep_20261112_080000.mp4…")).toBeInTheDocument();
    expect(refresh).toHaveBeenCalled();

    await tick();
    const img = await screen.findByRole("img", { name: "Hình camera đang quay" });
    expect(img).toHaveAttribute("src", `/api/record/stream.mjpg?t=${STARTED}`);
    const readouts = screen.getByRole("region", { name: "Số liệu quay" });
    expect(within(readouts).getByText("Đang quay")).toBeInTheDocument();
    expect(within(readouts).getByText("bep_20261112_080000.mp4")).toBeInTheDocument();
    expect(within(readouts).getByText("00:20 / 02:00")).toBeInTheDocument();
    expect(within(readouts).getByText("300")).toBeInTheDocument();
    expect(within(readouts).getByText("14.8 fps")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Bắt đầu quay" })).toBeNull();
    expect(screen.getByLabelText("Địa chỉ IP camera")).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Dừng quay" }));
    await waitFor(() => expect(calls("POST", "/api/record/stop")).toHaveLength(1));
    expect(await screen.findByText("Đang dừng và lưu file…")).toBeInTheDocument();

    rec.status = { ...RECORDING, recording: false, frames: 310 };
    await tick();
    expect(await screen.findByText("Đã lưu bep_20261112_080000.mp4 (310 khung).")).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "Hình camera đang quay" })).toBeNull();
    expect(within(screen.getByRole("region", { name: "Số liệu quay" })).getByText("Đã dừng")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Bắt đầu quay" })).toBeEnabled();
  });

  it("a recording that ends with an error says Lỗi: …", async () => {
    rec.status = RECORDING;
    view();
    await screen.findByRole("button", { name: "Dừng quay" });
    rec.status = { ...RECORDING, recording: false, error: "khong mo duoc camera" };
    await tick();
    expect(await screen.findByText("Lỗi: khong mo duoc camera")).toBeInTheDocument();
  });

  it("a 409 (live monitoring running) is shown inline, verbatim", async () => {
    route({
      "POST /api/record/start": () => {
        throw new ApiError("Dang giam sat truc tiep (lan chay #42) - dung truoc khi quay", 409);
      },
    });
    view();
    await ready();
    fireEvent.click(screen.getByRole("button", { name: "Bắt đầu quay" }));
    expect(await screen.findByText("Dang giam sat truc tiep (lan chay #42) - dung truoc khi quay")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Bắt đầu quay" })).toBeEnabled();
  });

  it("a duration outside 0–3600 s is refused inline in Vietnamese, without a request; editing clears it", async () => {
    view();
    await ready();
    const field = screen.getByLabelText(/Thời lượng/);
    for (const bad of ["3601", "-5"]) {
      fireEvent.change(field, { target: { value: bad } });
      fireEvent.click(screen.getByRole("button", { name: "Bắt đầu quay" }));
      expect(await screen.findByText("Thời lượng phải từ 0 đến 3600 giây.")).toBeInTheDocument();
      expect(field).toHaveAttribute("aria-invalid", "true");
    }
    expect(calls("POST", "/api/record/start")).toHaveLength(0);

    fireEvent.change(field, { target: { value: "3600" } });
    expect(screen.queryByText("Thời lượng phải từ 0 đến 3600 giây.")).toBeNull();
    expect(field).not.toHaveAttribute("aria-invalid");
    fireEvent.click(screen.getByRole("button", { name: "Bắt đầu quay" }));
    await waitFor(() => expect(calls("POST", "/api/record/start")).toHaveLength(1));
    expect((calls("POST", "/api/record/start")[0][1] as Init).body).toMatchObject({ seconds: 3600 });
  });

  it("0 is accepted (boundary) and an empty duration records until Dừng, with no error", async () => {
    view();
    await ready();
    const field = screen.getByLabelText(/Thời lượng/);
    for (const ok of ["0", ""]) {
      fireEvent.change(field, { target: { value: ok } });
      fireEvent.click(screen.getByRole("button", { name: "Bắt đầu quay" }));
      await waitFor(() => expect(calls("POST", "/api/record/start").length).toBeGreaterThan(0));
      expect(screen.queryByText("Thời lượng phải từ 0 đến 3600 giây.")).toBeNull();
      expect(field).not.toHaveAttribute("aria-invalid");
      const last = calls("POST", "/api/record/start").at(-1)![1] as Init;
      expect(last.body).toMatchObject({ seconds: 0 });
    }
  });

  it("an older poll answer that lands after Start does not report a saved file", async () => {
    view();
    await ready();
    fireEvent.click(screen.getByRole("button", { name: "Bắt đầu quay" }));
    await screen.findByText(/Đang kết nối camera/);
    await tick(); // rec.status still says "not recording" (an earlier recording's leftovers)
    expect(screen.queryByText(/^Đã lưu/)).toBeNull();
  });
});
