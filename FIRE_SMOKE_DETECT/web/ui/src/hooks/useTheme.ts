import { useCallback, useEffect, useLayoutEffect, useState } from "react";

export type Theme = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";

const KEY = "fw.theme";
const QUERY = "(prefers-color-scheme: dark)";

function readStored(): Theme {
  try {
    const v = localStorage.getItem(KEY);
    if (v === "system" || v === "light" || v === "dark") return v;
  } catch {
    // storage blocked (private mode, policy): fall back to system
  }
  return "system";
}

const systemDark = () => typeof matchMedia === "function" && matchMedia(QUERY).matches;

/** Theme choice persisted in localStorage["fw.theme"]; <html data-theme> always holds the resolved theme. */
export function useTheme(): { theme: Theme; resolved: ResolvedTheme; setTheme: (t: Theme) => void } {
  const [theme, setThemeState] = useState<Theme>(readStored);
  const [sysDark, setSysDark] = useState<boolean>(systemDark);

  useEffect(() => {
    if (theme !== "system" || typeof matchMedia !== "function") return;
    const mq = matchMedia(QUERY);
    const onChange = (e: { matches: boolean }) => setSysDark(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [theme]);

  const resolved: ResolvedTheme = theme === "system" ? (sysDark ? "dark" : "light") : theme;

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = resolved;
  }, [resolved]);

  const setTheme = useCallback((t: Theme) => {
    // The system preference may have changed while we were not listening.
    if (t === "system") setSysDark(systemDark());
    setThemeState(t);
    try {
      localStorage.setItem(KEY, t);
    } catch {
      // not persisted; the choice still applies for this session
    }
  }, []);

  return { theme, resolved, setTheme };
}
