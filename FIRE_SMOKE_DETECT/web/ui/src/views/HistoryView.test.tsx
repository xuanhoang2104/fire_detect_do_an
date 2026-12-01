import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { SCENARIOS, runDetail, runs } from "../../mock/fixtures";
import { api, ApiError } from "../api/client";
import type { RunsResponse, StatusResponse } from "../api/types";
import { HistoryView } from "./HistoryView";

vi.mock("../api/client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("../api/client")>();
  return { ...mod, api: vi.fn() };
});
const apiMock = vi.mocked(api);

const LIST = "/api/runs?limit=50";

/** GET /api/runs?limit=50 → `list()`, GET /api/runs/:id → the run's detail, anything else 404. */
function route(list: () => RunsResponse | Promise<RunsResponse> = () => runs) {
  apiMock.mockImplementation(async (path: string) => {
    if (path === LIST) return list();
    const m = /^\/api\/runs\/(\d+)$/.exec(path);
    const run = m && runs.runs.find((r) => r.id === Number(m[1]));
    if (run) return { ...runDetail, run };
    throw new ApiError("Not Found", 404);
  });
}

const listCalls = () => apiMock.mock.calls.filter(([p]) => p === LIST).length;

function view(statusResp: StatusResponse | null = SCENARIOS.idle) {
  const el = (s: StatusResponse | null) => <HistoryView statusResp={s} offline={false} refreshStatus={vi.fn()} />;
  const utils = render(el(statusResp));
  return { ...utils, update: (s: StatusResponse | null) => utils.rerender(el(s)) };
}

const table = () => screen.getByRole("table", { name: "Các lần chạy" });
const bodyRows = () => within(table()).getAllByRole("row").slice(1);
const ids = () => bodyRows().map((r) => Number(within(r).getAllByRole("cell")[0].textContent));

beforeEach(() => {
  apiMock.mockReset();
  route();
});
afterEach(() => {
  vi.useRealTimers();
});

describe("HistoryView — table", () => {
  it("lists GET /api/runs?limit=50 newest first, with short source and its full title", async () => {
    view();
    await screen.findByRole("table", { name: "Các lần chạy" });
    expect(ids()).toEqual([42, 41, 40, 39, 38, 37, 36, 35, 34, 33, 32, 31, 30]);
    const head = within(table()).getAllByRole("columnheader").map((h) => h.textContent);
    expect(head).toEqual(["#", "Bắt đầu", "Loại", "Nguồn", "Model", "Khung", "YOLO %", "Mức cao nhất", "Sự kiện", "Trạng thái"]);
    const row40 = bodyRows()[2];
    const src = within(row40).getByText("clip_40.mp4");
    expect(src).toHaveAttribute("title", "DATA/eval/fire/clip_40.mp4");
    expect(within(row40).getByText("Video")).toBeInTheDocument();
    expect(within(row40).getByText("Nguy hiểm")).toBeInTheDocument();
    expect(within(row40).getByText("Xong")).toBeInTheDocument();
    expect(within(row40).getByText("22%")).toBeInTheDocument();
    expect(within(row40).getByText(/^\d\d\/\d\d \d\d:\d\d$/)).toBeInTheDocument();
    expect(within(bodyRows()[0]).getByText("Đang chạy")).toBeInTheDocument();
    expect(within(table()).getByRole("columnheader", { name: "Bắt đầu" })).toHaveAttribute("aria-sort", "descending");
  });

  it("sorting by Sự kiện reverses on the second click and sets aria-sort", async () => {
    view();
    await screen.findByRole("table", { name: "Các lần chạy" });
    fireEvent.click(within(table()).getByRole("button", { name: "Sự kiện" }));
    const header = within(table()).getByRole("columnheader", { name: "Sự kiện" });
    expect(header).toHaveAttribute("aria-sort", "descending");
    const desc = ids();
    expect(desc.slice(0, 3)).toEqual([37, 30, 40]);
    expect(within(table()).getByRole("columnheader", { name: "Bắt đầu" })).not.toHaveAttribute("aria-sort");

    fireEvent.click(within(table()).getByRole("button", { name: "Sự kiện" }));
    expect(header).toHaveAttribute("aria-sort", "ascending");
    expect(ids()).toEqual([...desc].reverse());
  });

  it("filter Mức cao nhất = Nguy hiểm keeps only danger rows; with Loại = Trực tiếp only live ones", async () => {
    view();
    await screen.findByRole("table", { name: "Các lần chạy" });
    fireEvent.change(screen.getByLabelText("Mức cao nhất"), { target: { value: "danger" } });
    expect(ids()).toEqual([40, 37, 32, 30]);
    for (const r of bodyRows()) expect(within(r).getByText("Nguy hiểm")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Loại"), { target: { value: "live" } });
    expect(ids()).toEqual([37, 30]);
    expect(screen.getByText("2 / 13 lần chạy")).toBeInTheDocument();
  });

  it("a full page of 50 says they are the latest 50, not the total", async () => {
    const base = runs.runs[2];
    route(() => ({ runs: Array.from({ length: 50 }, (_, i) => ({ ...base, id: 100 - i })) }));
    view();
    await screen.findByRole("table", { name: "Các lần chạy" });
    expect(screen.getByText("50 lần chạy gần nhất")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Loại"), { target: { value: "video" } });
    expect(screen.getByText("50 / 50 lần chạy gần nhất")).toBeInTheDocument();
  });

  it("fewer than 50 runs is the total", async () => {
    view();
    await screen.findByRole("table", { name: "Các lần chạy" });
    expect(screen.getByText("13 lần chạy")).toBeInTheDocument();
  });

  it("a filter with no match says so and offers to clear the filters", async () => {
    route(() => ({ runs: runs.runs.filter((r) => r.kind === "video") }));
    view();
    await screen.findByRole("table", { name: "Các lần chạy" });
    fireEvent.change(screen.getByLabelText("Loại"), { target: { value: "live" } });
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.getByText("Không có lần chạy nào khớp bộ lọc")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Bỏ lọc" }));
    expect(screen.getByLabelText("Loại")).toHaveValue("all");
    expect(bodyRows().length).toBeGreaterThan(0);
  });
});

describe("HistoryView — states", () => {
  it("skeleton while loading, then an empty state when there are no runs", async () => {
    let resolve: (r: RunsResponse) => void = () => {};
    route(() => new Promise<RunsResponse>((r) => (resolve = r)));
    view();
    expect(screen.getByText("Đang tải…")).toBeInTheDocument();
    await act(async () => resolve({ runs: [] }));
    expect(screen.getByText("Chưa có lần chạy nào")).toBeInTheDocument();
  });

  it("a load error is shown verbatim with a retry", async () => {
    let fail = true;
    route(() => {
      if (fail) throw new ApiError("Khong doc duoc CSDL", 500);
      return runs;
    });
    view();
    expect(await screen.findByText("Khong doc duoc CSDL")).toBeInTheDocument();
    fail = false;
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    await screen.findByRole("table", { name: "Các lần chạy" });
  });
});

describe("HistoryView — refresh", () => {
  it("polls every 5 s only while a run is active, and once more when it ends", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["setTimeout", "clearTimeout"] });
    const { update } = view(SCENARIOS.safe);
    await waitFor(() => expect(listCalls()).toBe(1));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10000);
    });
    expect(listCalls()).toBe(3);
    update(SCENARIOS.idle);
    await waitFor(() => expect(listCalls()).toBe(4));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15000);
    });
    expect(listCalls()).toBe(4);
  });

  it("does not poll while nothing runs", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["setTimeout", "clearTimeout"] });
    const { update } = view(null);
    await waitFor(() => expect(listCalls()).toBe(1));
    update(SCENARIOS.idle);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15000);
    });
    expect(listCalls()).toBe(1);
  });
});

describe("HistoryView — detail", () => {
  it("the id button of a row opens that run's result next to the table (keyboard-reachable)", async () => {
    view();
    await screen.findByRole("table", { name: "Các lần chạy" });
    const row = bodyRows()[2];
    expect(row).not.toHaveAttribute("tabindex");
    const btn = within(row).getByRole("button", { name: "Xem lần chạy #40" });
    btn.focus();
    fireEvent.click(btn);
    const detail = await screen.findByRole("region", { name: "Lần chạy #40" });
    expect(await within(detail).findByRole("heading", { name: "Theo từng phút" })).toBeInTheDocument();
    expect(within(detail).getByText("DATA/eval/fire/clip_40.mp4")).toBeInTheDocument();
    expect(row).toHaveAttribute("aria-current", "true");
    expect(document.activeElement).toBe(btn);
  });

  it("a click selects too; a detail error offers a retry", async () => {
    let fail = true;
    apiMock.mockImplementation(async (path: string) => {
      if (path === LIST) return runs;
      if (fail) throw new ApiError("Khong co lan chay nay", 404);
      return { ...runDetail, run: runs.runs[1] };
    });
    view();
    await screen.findByRole("table", { name: "Các lần chạy" });
    fireEvent.click(within(bodyRows()[1]).getByText("Lỗi"));
    const detail = await screen.findByRole("region", { name: "Lần chạy #41" });
    expect(await within(detail).findByText("Khong co lan chay nay")).toBeInTheDocument();
    fail = false;
    fireEvent.click(within(detail).getByRole("button", { name: "Thử lại" }));
    expect(await within(detail).findAllByText("Không mở được camera 192.168.1.64")).not.toHaveLength(0);
  });

  it("phone list: a card opens the detail page, Quay lại returns focus to that card", async () => {
    view();
    const list = await screen.findByRole("list", { name: "Các lần chạy" });
    const card = within(list).getByRole("button", { name: /^#39/ });
    fireEvent.click(card);
    await screen.findByRole("region", { name: "Lần chạy #39" });
    const back = screen.getByRole("button", { name: "Quay lại" });
    await waitFor(() => expect(document.activeElement).toBe(back));
    fireEvent.click(back);
    expect(screen.queryByRole("region", { name: "Lần chạy #39" })).toBeNull();
    await waitFor(() => expect(document.activeElement).toBe(within(screen.getByRole("list", { name: "Các lần chạy" })).getByRole("button", { name: /^#39/ })));
  });
});
