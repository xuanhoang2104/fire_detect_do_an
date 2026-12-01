import { act, renderHook } from "@testing-library/react";
import { useAlarm } from "./useAlarm";

/** Minimal Web Audio stand-in (jsdom has none). */
class FakeOsc {
  type = "sine";
  frequency = { value: 0, setValueAtTime: vi.fn((v: number) => { this.frequency.value = v; }) };
  connect = vi.fn();
  disconnect = vi.fn();
  start = vi.fn();
  stop = vi.fn();
}
let oscs: FakeOsc[] = [];
class FakeCtx {
  currentTime = 0;
  destination = {};
  resume = vi.fn(() => Promise.resolve());
  close = vi.fn(() => Promise.resolve());
  createOscillator() { const o = new FakeOsc(); oscs.push(o); return o; }
  createGain() { return { gain: { value: 1 }, connect: vi.fn(), disconnect: vi.fn() }; }
}

beforeEach(() => {
  oscs = [];
  localStorage.clear();
  vi.useFakeTimers();
  vi.stubGlobal("AudioContext", FakeCtx);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("useAlarm", () => {
  it("stays silent until enabled, even when active", () => {
    const { result } = renderHook(() => useAlarm(true));
    expect(result.current.enabled).toBe(false);
    expect(oscs).toHaveLength(0);
  });

  it("plays 880/660 Hz alternating every 0.4 s once enabled and active", () => {
    const { result } = renderHook(() => useAlarm(true));
    act(() => result.current.enable());
    expect(result.current.enabled).toBe(true);
    expect(localStorage.getItem("fw.sound")).toBe("1");
    expect(oscs).toHaveLength(1);
    const osc = oscs[0];
    expect(osc.start).toHaveBeenCalled();
    expect(osc.frequency.value).toBe(880);
    act(() => vi.advanceTimersByTime(400));
    expect(osc.frequency.value).toBe(660);
    act(() => vi.advanceTimersByTime(400));
    expect(osc.frequency.value).toBe(880);
  });

  it("stops when the alarm clears and when muted", () => {
    const { result, rerender } = renderHook(({ active }) => useAlarm(active), { initialProps: { active: true } });
    act(() => result.current.enable());
    rerender({ active: false });
    expect(oscs[0].stop).toHaveBeenCalled();

    rerender({ active: true });
    expect(oscs).toHaveLength(2);
    act(() => result.current.mute());
    expect(oscs[1].stop).toHaveBeenCalled();
    expect(result.current.enabled).toBe(false);
    expect(localStorage.getItem("fw.sound")).toBe("0");
  });

  it("silencing one episode keeps sound enabled; the next episode rings again", () => {
    const { result, rerender } = renderHook(({ active }) => useAlarm(active), { initialProps: { active: true } });
    act(() => result.current.enable());
    expect(oscs).toHaveLength(1);

    act(() => result.current.silence());
    expect(oscs[0].stop).toHaveBeenCalled();
    expect(result.current.silenced).toBe(true);
    expect(result.current.enabled).toBe(true);
    expect(localStorage.getItem("fw.sound")).toBe("1");

    rerender({ active: true }); // same episode: still silent
    expect(oscs).toHaveLength(1);

    rerender({ active: false }); // episode over
    expect(result.current.silenced).toBe(false);
    rerender({ active: true }); // new danger
    expect(oscs).toHaveLength(2);
    expect(oscs[1].start).toHaveBeenCalled();
  });

  it("enable() during a silenced episode makes it ring again", () => {
    const { result } = renderHook(() => useAlarm(true));
    act(() => result.current.enable());
    act(() => result.current.silence());
    act(() => result.current.enable());
    expect(result.current.silenced).toBe(false);
    expect(oscs).toHaveLength(2);
  });

  it("a remembered wish turns sound on at the first click anywhere", () => {
    localStorage.setItem("fw.sound", "1");
    const { result } = renderHook(() => useAlarm(false));
    expect(result.current.enabled).toBe(false);
    act(() => document.body.click());
    expect(result.current.enabled).toBe(true);
  });

  it("does not throw without Web Audio or storage", () => {
    vi.unstubAllGlobals();
    vi.stubGlobal("AudioContext", undefined);
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    const { result } = renderHook(() => useAlarm(true));
    act(() => result.current.enable());
    expect(result.current.enabled).toBe(true);
  });
});
