import { useCallback, useEffect, useState } from "react";

export type Tab = "overview" | "live" | "video" | "image" | "history" | "models" | "record" | "tv";
const TABS: readonly Tab[] = ["overview", "live", "video", "image", "history", "models", "record", "tv"];

const KEY = "fw.tab";

const asTab = (v: string | null | undefined): Tab | null => (TABS as readonly string[]).includes(v ?? "") ? (v as Tab) : null;
/** "#/history" (written by us) or "#history" (typed by hand). Anything else (e.g. "#main") is not a tab. */
const fromHash = () => asTab(location.hash.replace(/^#\/?/, ""));

function remembered(): Tab | null {
  try {
    return asTab(localStorage.getItem(KEY));
  } catch {
    return null;
  }
}

function remember(t: Tab) {
  try {
    localStorage.setItem(KEY, t);
  } catch {
    // storage blocked: the hash still carries the tab
  }
}

/** Current tab from `location.hash` (`#/live`), else localStorage["fw.tab"], else "overview" (also for "#/" or an unknown hash). */
export function useHashTab(): [Tab, (t: Tab) => void] {
  const [tab, setTabState] = useState<Tab>(() => fromHash() ?? remembered() ?? "overview");

  useEffect(() => {
    // Put the initial tab in the URL without adding a history entry.
    if (fromHash() !== tab) history.replaceState(history.state, "", `#/${tab}`);
    const onHash = () => {
      const t = fromHash();
      if (!t) return; // an in-page anchor such as #main: keep the current tab
      setTabState(t);
      remember(t);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
    // Only on mount: later changes go through the hash itself.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setTab = useCallback((t: Tab) => {
    setTabState(t);
    remember(t);
    if (fromHash() !== t) location.hash = `/${t}`;
  }, []);

  return [tab, setTab];
}
