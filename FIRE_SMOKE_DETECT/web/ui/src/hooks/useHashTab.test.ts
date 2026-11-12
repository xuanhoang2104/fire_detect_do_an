import { act, renderHook, waitFor } from "@testing-library/react";
import { useHashTab } from "./useHashTab";

beforeEach(() => {
  localStorage.clear();
  history.replaceState(null, "", "/");
});
afterEach(() => vi.restoreAllMocks());

describe("useHashTab", () => {
  it("defaults to overview and writes it to the hash", () => {
    const { result } = renderHook(() => useHashTab());
    expect(result.current[0]).toBe("overview");
    expect(location.hash).toBe("#/overview");
  });

  it("a bare #/ or unknown hash opens overview unless a tab is remembered", () => {
    history.replaceState(null, "", "/#/");
    expect(renderHook(() => useHashTab()).result.current[0]).toBe("overview");
    history.replaceState(null, "", "/#/nope");
    localStorage.setItem("fw.tab", "live");
    expect(renderHook(() => useHashTab()).result.current[0]).toBe("live");
  });

  it("knows the overview and models tabs", () => {
    history.replaceState(null, "", "/#/models");
    expect(renderHook(() => useHashTab()).result.current[0]).toBe("models");
  });

  it("reads the tab from the hash", () => {
    history.replaceState(null, "", "/#/history");
    const { result } = renderHook(() => useHashTab());
    expect(result.current[0]).toBe("history");
  });

  it("falls back to the remembered tab when the hash is empty or unknown", () => {
    localStorage.setItem("fw.tab", "record");
    history.replaceState(null, "", "/#main");
    const { result } = renderHook(() => useHashTab());
    expect(result.current[0]).toBe("record");
  });

  it("ignores a remembered value that is not a tab", () => {
    localStorage.setItem("fw.tab", "settings");
    const { result } = renderHook(() => useHashTab());
    expect(result.current[0]).toBe("overview");
  });

  it("setTab updates state, hash and localStorage", () => {
    const { result } = renderHook(() => useHashTab());
    act(() => result.current[1]("video"));
    expect(result.current[0]).toBe("video");
    expect(location.hash).toBe("#/video");
    expect(localStorage.getItem("fw.tab")).toBe("video");
  });

  it("follows hash changes (links, back button) and remembers them", async () => {
    const { result } = renderHook(() => useHashTab());
    act(() => {
      location.hash = "#/history";
    });
    await waitFor(() => expect(result.current[0]).toBe("history"));
    expect(localStorage.getItem("fw.tab")).toBe("history");
  });

  it("keeps the current tab when the hash changes to a non-tab anchor", async () => {
    const { result } = renderHook(() => useHashTab());
    act(() => result.current[1]("record"));
    act(() => {
      location.hash = "#main";
      window.dispatchEvent(new HashChangeEvent("hashchange"));
    });
    await waitFor(() => expect(location.hash).toBe("#main"));
    expect(result.current[0]).toBe("record");
  });

  it("works when localStorage throws", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    const { result } = renderHook(() => useHashTab());
    expect(result.current[0]).toBe("overview");
    act(() => result.current[1]("history"));
    expect(result.current[0]).toBe("history");
  });
});
