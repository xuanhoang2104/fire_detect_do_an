import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Poll `fn` every `intervalMs` without overlap: the next call is scheduled only after the
 * previous one settled. Each call gets its own AbortSignal (aborted on unmount / disable).
 * `offline` turns true after `offlineAfter` consecutive failures and back on the next success.
 */
export function usePoll<T>(
  fn: (signal: AbortSignal) => Promise<T>,
  intervalMs: number,
  opts: { enabled?: boolean; offlineAfter?: number } = {},
): { data: T | null; error: Error | null; offline: boolean; refresh: () => void } {
  const { enabled = true, offlineAfter = 3 } = opts;
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [offline, setOffline] = useState(false);
  const fnRef = useRef(fn);
  const runRef = useRef<() => void>(() => {});

  useEffect(() => {
    fnRef.current = fn;
  });

  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    let inFlight = false;
    let failures = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let ctrl: AbortController | null = null;

    const tick = async () => {
      if (cancelled || inFlight) return;
      clearTimeout(timer);
      inFlight = true;
      ctrl = new AbortController();
      try {
        const value = await fnRef.current(ctrl.signal);
        if (cancelled) return;
        failures = 0;
        setData(value);
        setError(null);
        setOffline(false);
      } catch (e) {
        if (cancelled) return;
        failures += 1;
        setError(e instanceof Error ? e : new Error(String(e)));
        if (failures >= offlineAfter) setOffline(true);
      } finally {
        inFlight = false;
        if (!cancelled) timer = setTimeout(tick, intervalMs);
      }
    };

    runRef.current = () => void tick();
    void tick();
    return () => {
      cancelled = true;
      clearTimeout(timer);
      ctrl?.abort();
      runRef.current = () => {};
    };
  }, [enabled, intervalMs, offlineAfter]);

  const refresh = useCallback(() => runRef.current(), []);
  return { data, error, offline, refresh };
}
