import { useState } from "react";
import type { StatusResponse } from "../api/types";

/**
 * Id of the video test that last stopped being active, kept where the status poll lives (App) so the
 * Kiểm thử video tab can show its result even if it was not on screen when the run ended (as the old UI,
 * which wrote the result into the hidden tab). Cleared when the next video test starts.
 */
export function useEndedVideoRun(statusResp: StatusResponse | null): number | null {
  const active = statusResp?.active ?? null;
  const videoId = active?.kind === "video" ? active.id : null;
  const [seen, setSeen] = useState(videoId);
  const [ended, setEnded] = useState<number | null>(null);
  // Adjusted while rendering: the result is known in the same render the run disappears.
  if (seen !== videoId) {
    setSeen(videoId);
    setEnded(videoId == null ? seen : null);
  }
  return ended;
}
