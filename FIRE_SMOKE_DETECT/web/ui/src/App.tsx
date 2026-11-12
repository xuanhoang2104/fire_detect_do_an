import { useCallback, type ComponentType } from "react";
import { api } from "./api/client";
import type { StatusResponse } from "./api/types";
import { canAck, displayLevels } from "./alert/levels";
import { useDocumentAlert } from "./alert/useDocumentAlert";
import { Shell } from "./components/Shell";
import { useAlarm } from "./hooks/useAlarm";
import { useEndedVideoRun } from "./hooks/useEndedVideoRun";
import { useStatusHistory } from "./hooks/useStatusHistory";
import { useHashTab, type Tab } from "./hooks/useHashTab";
import { usePoll } from "./hooks/usePoll";
import { useTheme } from "./hooks/useTheme";
import { HistoryView } from "./views/HistoryView";
import { LiveView } from "./views/LiveView";
import { RecordView } from "./views/RecordView";
import type { ViewProps } from "./views/types";
import { VideoTestView } from "./views/VideoTestView";

const VIEWS: Record<Tab, ComponentType<ViewProps>> = {
  live: LiveView,
  video: VideoTestView,
  history: HistoryView,
  record: RecordView,
};

export default function App() {
  const { theme, setTheme } = useTheme();
  const [tab] = useHashTab();
  const fetchStatus = useCallback((signal: AbortSignal) => api<StatusResponse>("/api/status", { signal }), []);
  const { data: statusResp, offline, refresh } = usePoll(fetchStatus, 1000);
  const endedVideoRun = useEndedVideoRun(statusResp);
  const history = useStatusHistory(statusResp, offline);

  // /api/status keeps returning the last status.json after a run ends; only a running session can alarm.
  const live = statusResp?.active ? statusResp.status : null;
  const alarmActive = canAck(live);
  const alarm = useAlarm(alarmActive);
  useDocumentAlert(live ? displayLevels(live, { offline })[0] : undefined);

  const View = VIEWS[tab];
  return (
    <Shell
      tab={tab}
      theme={theme}
      setTheme={setTheme}
      statusResp={statusResp}
      offline={offline}
      alarm={alarm}
      alarmActive={alarmActive}
    >
      <View statusResp={statusResp} offline={offline} refreshStatus={refresh} endedVideoRun={endedVideoRun} history={history} />
    </Shell>
  );
}
