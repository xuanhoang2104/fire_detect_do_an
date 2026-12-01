import { useCallback, useState, type ComponentType } from "react";
import { api } from "./api/client";
import type { StatusResponse } from "./api/types";
import { canAck, displayLevels } from "./alert/levels";
import { AlarmOverlay, DangerViewportBorder } from "./alert/AlarmOverlay";
import { useAlarmEpisode } from "./alert/useAlarmEpisode";
import { useDocumentAlert } from "./alert/useDocumentAlert";
import { Shell } from "./components/Shell";
import { useAlarm } from "./hooks/useAlarm";
import { useEndedVideoRun } from "./hooks/useEndedVideoRun";
import { useStatusHistory } from "./hooks/useStatusHistory";
import { useHashTab, type Tab } from "./hooks/useHashTab";
import { usePoll } from "./hooks/usePoll";
import { useTheme } from "./hooks/useTheme";
import { HistoryView } from "./views/HistoryView";
import { ImageView } from "./views/ImageView";
import { LiveView } from "./views/LiveView";
import { ModelsView } from "./views/ModelsView";
import { OverviewView } from "./views/OverviewView";
import { RecordView } from "./views/RecordView";
import { TvView } from "./views/TvView";
import type { ViewProps } from "./views/types";
import { VideoTestView } from "./views/VideoTestView";

const VIEWS: Partial<Record<Tab, ComponentType<ViewProps>>> = {
  overview: OverviewView,
  live: LiveView,
  video: VideoTestView,
  image: ImageView,
  history: HistoryView,
  models: ModelsView,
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
  const alarmEpisode = useAlarmEpisode(live);
  useDocumentAlert(live ? displayLevels(live, { offline })[0] : undefined);

  const [acking, setAcking] = useState(false);
  const onAck = useCallback(async () => {
    if (!live?.run_id) return;
    setAcking(true);
    try {
      await api(`/api/runs/${live.run_id}/ack`, { method: "POST" });
      refresh();
    } finally {
      setAcking(false);
    }
  }, [live?.run_id, refresh]);

  if (tab === "tv") {
    return (
      <>
        <TvView statusResp={statusResp} offline={offline} refreshStatus={refresh} history={history} />
        <AlarmOverlay
          status={live}
          open={alarmEpisode.open}
          onAck={onAck}
          onMinimize={alarmEpisode.minimize}
          acking={acking}
          offline={offline}
        />
        <DangerViewportBorder active={alarmEpisode.inDanger} />
      </>
    );
  }

  const View = VIEWS[tab] ?? OverviewView;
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
      <AlarmOverlay
        status={live}
        open={alarmEpisode.open}
        onAck={onAck}
        onMinimize={alarmEpisode.minimize}
        acking={acking}
        offline={offline}
      />
      <DangerViewportBorder active={alarmEpisode.inDanger} />
    </Shell>
  );
}
