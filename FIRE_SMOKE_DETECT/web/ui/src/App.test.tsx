import { render, screen, waitFor } from "@testing-library/react";
import { SCENARIOS, camera, models } from "../mock/fixtures";
import App from "./App";

/** /api/status answers `body`; the Live tab's own requests get their fixtures; anything else 404. */
function serve(body: unknown) {
  const reply = (data: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(data), { status }));
  vi.stubGlobal("fetch", vi.fn((url: string) => {
    if (url.startsWith("/api/status")) return reply(body);
    if (url.startsWith("/api/models")) return reply(models);
    if (url.startsWith("/api/camera")) return reply(camera);
    return reply({ detail: "Not Found" }, 404);
  }));
}

beforeEach(() => {
  localStorage.clear();
  history.replaceState(null, "", "/");
  document.title = "";
});
afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("routes by hash and raises the tab title for an active danger", async () => {
    history.replaceState(null, "", "/#/history");
    serve(SCENARIOS.danger);
    render(<App />);
    expect(screen.getByRole("heading", { level: 1, name: "Lịch sử" })).toBeInTheDocument();
    await waitFor(() => expect(document.title).toBe("🔥 NGUY HIỂM — FireWatch"));
    expect(screen.getByRole("button", { name: "Bật âm báo" })).toBeInTheDocument();
  });

  it("a finished run's leftover status does not alarm", async () => {
    serve(SCENARIOS.error);
    render(<App />);
    await screen.findAllByText("Không có phiên nào đang chạy");
    expect(document.title).toBe("FireWatch");
  });

  it("opens AlarmOverlay in any tab when active run is in danger", async () => {
    history.replaceState(null, "", "/#/history");
    serve(SCENARIOS.danger);
    render(<App />);
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Thu nhỏ" })).toBeInTheDocument();
  });

  it("renders TvView without Shell when hash is #/tv", async () => {
    history.replaceState(null, "", "/#/tv");
    serve(SCENARIOS.danger);
    render(<App />);
    expect(await screen.findByText("FireWatch · Trình chiếu giám sát")).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Điều hướng chính" })).toBeNull();
  });
});
