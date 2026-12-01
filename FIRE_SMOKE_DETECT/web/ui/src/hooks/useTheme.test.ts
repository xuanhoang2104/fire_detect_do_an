import { act, renderHook } from "@testing-library/react";
import { useTheme } from "./useTheme";

/** Controllable stand-in for matchMedia("(prefers-color-scheme: dark)"). */
function mockSystem(dark: boolean) {
  const listeners = new Set<(e: { matches: boolean }) => void>();
  const mq = {
    matches: dark,
    addEventListener: (_: string, fn: (e: { matches: boolean }) => void) => listeners.add(fn),
    removeEventListener: (_: string, fn: (e: { matches: boolean }) => void) => listeners.delete(fn),
  };
  vi.stubGlobal("matchMedia", vi.fn(() => mq));
  return {
    listeners,
    set(next: boolean) {
      mq.matches = next;
      act(() => listeners.forEach((fn) => fn({ matches: next })));
    },
  };
}

beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("useTheme", () => {
  it("defaults to system and writes the resolved theme to <html data-theme>", () => {
    mockSystem(true);
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe("system");
    expect(result.current.resolved).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("follows system changes only while theme is system", () => {
    const sys = mockSystem(false);
    const { result } = renderHook(() => useTheme());
    expect(document.documentElement.dataset.theme).toBe("light");
    sys.set(true);
    expect(result.current.resolved).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");

    act(() => result.current.setTheme("light"));
    expect(sys.listeners.size).toBe(0);
    sys.set(true);
    expect(result.current.resolved).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    sys.set(false); // missed while not listening

    act(() => result.current.setTheme("system"));
    expect(result.current.resolved).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("persists the choice and restores it", () => {
    mockSystem(false);
    const first = renderHook(() => useTheme());
    act(() => first.result.current.setTheme("dark"));
    expect(localStorage.getItem("fw.theme")).toBe("dark");
    first.unmount();
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe("dark");
    expect(result.current.resolved).toBe("dark");
  });

  it("ignores invalid stored values and survives a throwing localStorage", () => {
    mockSystem(false);
    localStorage.setItem("fw.theme", "purple");
    expect(renderHook(() => useTheme()).result.current.theme).toBe("system");

    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe("system");
    act(() => result.current.setTheme("dark"));
    expect(result.current.resolved).toBe("dark");
  });
});
