import type { StatusResponse } from "../api/types";

/** What App hands every view: the shared /api/status poll and a way to refresh it after an action. */
export interface ViewProps {
  statusResp: StatusResponse | null;
  offline: boolean;
  refreshStatus: () => void;
  /** The video test that last ended (useEndedVideoRun); only the Video test view reads it. */
  endedVideoRun?: number | null;
}
