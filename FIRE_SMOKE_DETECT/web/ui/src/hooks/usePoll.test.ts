import { act, renderHook } from "@testing-library/react";
import { usePoll } from "./usePoll";

const flush = (ms = 0) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("usePoll", () => {
  it("never overlaps calls while the previous one is still pending", async () => {
    const fn = vi.fn(() => new Promise<number>(() => {}));
    renderHook(() => usePoll(fn, 1000));
    await flush(3999); // timeout = max(3 * 1000, 4000) = 4000 ms
    expect(fn).toHaveBeenCalledTimes(1);
  });

  it("times out a hung call, counts it as a failure and goes offline after offlineAfter timeouts", async () => {
    const signals: AbortSignal[] = [];
    const fn = vi.fn((s: AbortSignal) => { signals.push(s); return new Promise<number>(() => {}); });
    const { result } = renderHook(() => usePoll(fn, 1000));
    await flush();
    await flush(4000);
    expect(signals[0].aborted).toBe(true);
    expect(result.current.error).not.toBeNull();
    expect(result.current.offline).toBe(false);
    await flush(1000); // next call after the interval
    expect(fn).toHaveBeenCalledTimes(2);
    await flush(4000 + 1000 + 4000);
    expect(fn).toHaveBeenCalledTimes(3);
    expect(result.current.offline).toBe(true);
  });

  it("uses 3x the interval as timeout when that is longer than 4 s", async () => {
    const fn = vi.fn(() => new Promise<number>(() => {}));
    const { result } = renderHook(() => usePoll(fn, 2000, { offlineAfter: 1 }));
    await flush(5999);
    expect(result.current.offline).toBe(false);
    await flush(1);
    expect(result.current.offline).toBe(true);
  });

  it("does not count the unmount abort as a timeout failure", async () => {
    const fn = vi.fn((s: AbortSignal) => new Promise<number>((_, reject) => {
      s.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
    }));
    const { result, unmount } = renderHook(() => usePoll(fn, 1000, { offlineAfter: 1 }));
    await flush();
    unmount();
    await flush(10_000);
    expect(result.current.error).toBeNull();
    expect(result.current.offline).toBe(false);
    expect(fn).toHaveBeenCalledTimes(1);
  });

  it("schedules the next call only after the previous one finished", async () => {
    let n = 0;
    const fn = vi.fn(async () => ++n);
    const { result } = renderHook(() => usePoll(fn, 1000));
    await flush();
    expect(result.current.data).toBe(1);
    await flush(999);
    expect(fn).toHaveBeenCalledTimes(1);
    await flush(1);
    expect(fn).toHaveBeenCalledTimes(2);
    expect(result.current.data).toBe(2);
  });

  it("goes offline after offlineAfter consecutive failures and recovers on success", async () => {
    let fail = true;
    const fn = vi.fn(async () => { if (fail) throw new Error("down"); return "ok"; });
    const { result } = renderHook(() => usePoll(fn, 1000));
    await flush();
    expect(result.current.error?.message).toBe("down");
    expect(result.current.offline).toBe(false);
    await flush(1000);
    expect(result.current.offline).toBe(false);
    await flush(1000);
    expect(fn).toHaveBeenCalledTimes(3);
    expect(result.current.offline).toBe(true);
    fail = false;
    await flush(1000);
    expect(result.current.offline).toBe(false);
    expect(result.current.error).toBeNull();
    expect(result.current.data).toBe("ok");
  });

  it("honours a custom offlineAfter", async () => {
    const fn = vi.fn(async () => { throw new Error("x"); });
    const { result } = renderHook(() => usePoll(fn, 1000, { offlineAfter: 1 }));
    await flush();
    expect(result.current.offline).toBe(true);
  });

  it("aborts the in-flight call on unmount and stops polling", async () => {
    let signal: AbortSignal | undefined;
    const fn = vi.fn((s: AbortSignal) => { signal = s; return new Promise<number>(() => {}); });
    const { unmount } = renderHook(() => usePoll(fn, 1000));
    await flush();
    unmount();
    expect(signal?.aborted).toBe(true);
    await flush(5000);
    expect(fn).toHaveBeenCalledTimes(1);
  });

  it("does not call when enabled=false", async () => {
    const fn = vi.fn(async () => 1);
    renderHook(() => usePoll(fn, 1000, { enabled: false }));
    await flush(5000);
    expect(fn).not.toHaveBeenCalled();
  });

  it("refresh() calls immediately but is skipped while a call is in flight", async () => {
    let resolve: (v: number) => void = () => {};
    const fn = vi.fn(() => new Promise<number>((r) => { resolve = r; }));
    const { result } = renderHook(() => usePoll(fn, 10_000));
    await flush();
    act(() => result.current.refresh());
    expect(fn).toHaveBeenCalledTimes(1);
    await act(async () => { resolve(1); });
    act(() => result.current.refresh());
    expect(fn).toHaveBeenCalledTimes(2);
  });
});
