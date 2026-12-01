/** Fixtures for the dev-only mock API (`npx vite --mode mock`). Shapes follow src/api/types.ts. */
import type {
  CameraInfo, ImageTestResponse, LevelName, ModelsResponse, RecordResponse, RecentEvent, Run, RunDetail, RunEvent,
  RunsResponse, Status, StatusResponse, VideosResponse,
} from "../src/api/types";

const NOW = Math.floor(Date.now() / 1000);
const MODEL = "yolo11n_fire_v3";

function run(id: number, over: Partial<Run> = {}): Run {
  return {
    id, kind: "live", source: "camera_192.168.1.64", model: MODEL, decider: "temporal", conf: 0.25,
    out_dir: `runs/detect/app/${id}_live`, status: "running", pid: 4242, started_at: NOW - 3600,
    ended_at: null, frames: 0, yolo_frames: 0, fps: null, mean_latency_ms: null, summary: {}, ...over,
  };
}

const ACTIVE = run(42, { started_at: NOW - 754 });

function status(over: Partial<Status> = {}): Status {
  return {
    run_id: 42, kind: "live", pid: 4242, state: "running", message: "", heartbeat: NOW - 0.4,
    t: 754.2, duration: null, progress: null, frames: 11310, fps: 15.0, yolo_ratio: 0.214,
    mean_latency_ms: 18.6, level: "safe", observed: "safe", latched: false, clear_for_sec: null,
    reason: "", fire_ratio: 0, smoke_ratio: 0, max_level: "safe", events: 1,
    camera_ip: "192.168.1.64", telegram: "on", heartbeat_age: 0.4, stale: false,
    frame: { gate: true, n_det: 1, tier0_ms: 1.2, tier1_ms: 17.4, tier2_ms: 0.6 }, ...over,
  };
}

const live = (s: Partial<Status>): StatusResponse => ({ active: ACTIVE, status: status(s) });

export const SCENARIOS: Record<string, StatusResponse> = {
  idle: { active: null, status: null },
  safe: live({}),
  suspicious: live({
    level: "suspicious", observed: "suspicious", reason: "Khói nhẹ 3/5 khung", smoke_ratio: 0.42, fire_ratio: 0.04,
    max_level: "suspicious", events: 2,
  }),
  danger: live({
    level: "danger", observed: "danger", reason: "Lửa liên tục 2.1 s", fire_ratio: 0.71, smoke_ratio: 0.55,
    max_level: "danger", events: 3,
  }),
  danger_latched: live({
    level: "danger", observed: "safe", latched: true, clear_for_sec: 34.5, reason: "Lửa liên tục 2.1 s",
    fire_ratio: 0, smoke_ratio: 0, max_level: "danger", events: 3,
  }),
  danger_camera_lost: live({
    state: "camera_lost", message: "Mất kết nối camera, đang thử lại", level: "danger", observed: null,
    latched: true, reason: "Lửa liên tục 2.1 s", fire_ratio: null, smoke_ratio: null, max_level: "danger", events: 4,
  }),
  pending: live({ level: null, observed: null, reason: "", fire_ratio: null, smoke_ratio: null, frames: 12, t: 0.8, frame: null }),
  stale: live({ heartbeat: NOW - 12, heartbeat_age: 12, stale: true }),
  // Worker.close("error", msg) writes state "error" + message; the run is no longer active, so
  // /api/status keeps returning the last status.json with stale=false.
  error: {
    active: null,
    status: status({ run_id: 41, state: "error", message: "Không mở được camera 192.168.1.64",
      heartbeat: NOW - 30, heartbeat_age: 30, stale: false }),
  },
  // Video test #40 a third of the way through (GET /api/runs/40 is its finished result).
  video_running: {
    active: run(40, {
      kind: "video", source: "DATA/eval/fire/kitchen_fire_01.mp4", out_dir: "runs/detect/app/40_video",
      started_at: NOW - 31,
    }),
    status: status({
      run_id: 40, kind: "video", t: 31.0, duration: 95.0, progress: 0.326, frames: 933, fps: 30.1,
      yolo_ratio: 0.224, mean_latency_ms: 21.4, level: "suspicious", observed: "suspicious",
      reason: "Khói nhẹ 3/5 khung", fire_ratio: 0.08, smoke_ratio: 0.35, max_level: "suspicious", events: 2,
      camera_ip: null, telegram: null,
    }),
  },
  v2_danger_unlatched: {
    active: { ...ACTIVE, model: "nhom_v2 (T_26n)", decider: "v2", conf: 0.03 },
    status: status({
      level: "danger", observed: "danger", latched: false, reason: "v2: lửa + ngữ cảnh bếp", fire_ratio: 0.38,
      smoke_ratio: 0.12, max_level: "danger", events: 2,
    }),
  },
};

/** GET /api/events: 14 events over the last 24 h, newest first, all three levels (timestamps relative to now). */
const EV_PLAN: Array<[number, "safe" | "suspicious" | "danger", number, number, string | null]> = [
  [0.1, "danger", 0.71, 0.55, "Lửa liên tục 2.1 s"], [0.4, "suspicious", 0.08, 0.42, "Khói nhẹ 3/5 khung"],
  [1.2, "safe", 0, 0.02, null], [2.5, "danger", 0.66, 0.48, "Lửa liên tục 2.0 s"],
  [3.1, "suspicious", 0.12, 0.4, "Lửa giảm"], [5, "suspicious", 0.05, 0.37, "Khói nhẹ 3/5 khung"],
  [7, "safe", 0, 0, null], [9.5, "danger", 0.58, 0.61, "Lửa liên tục 2.4 s"],
  [12, "suspicious", 0.1, 0.33, "Khói nhẹ 4/5 khung"], [15, "safe", 0, 0.01, null],
  [17, "suspicious", 0.07, 0.45, "Khói nhẹ 3/5 khung"], [19.5, "danger", 0.8, 0.5, "Lửa liên tục 2.2 s"],
  [21, "safe", 0, 0, null], [23.5, "suspicious", 0.09, 0.39, "Khói nhẹ 3/5 khung"],
];
export const recentEvents: { events: RecentEvent[] } = {
  events: EV_PLAN.map(([hoursAgo, level, fire, smoke, note], i) => {
    const t = 30 + i * 7;
    return {
      id: 100 - i, run_id: i % 2 === 0 ? 42 : 40, t_video: i % 2 === 0 ? null : t, ts: NOW - hoursAgo * 3600,
      level, fire_ratio: fire, smoke_ratio: smoke, max_conf: fire > 0 ? 0.4 + fire / 2 : 0.31,
      snapshot_path: `events/${String(i).padStart(4, "0")}_${String(t).padStart(6, "0")}s_${level}.jpg`, latency_ms: 19.3, note,
      notified: level === "danger" ? 1 : 0, acked_at: null,
      run_kind: i % 2 === 0 ? "live" : "video",
      run_source: i % 2 === 0 ? "camera_192.168.1.64" : "DATA/eval/fire/kitchen_fire_01.mp4",
      rel_dir: i % 2 === 0 ? "42_live" : "40_video",
    };
  }),
};

export const models: ModelsResponse = {
  models: [
    { name: MODEL, path: `runs/detect/${MODEL}/weights/best.pt`, size_mb: 5.4, modified: NOW - 86400 * 5,
      recommended: true, metrics: { test_dfire: { mAP50: 0.712, recall_fire: 0.83, recall_smoke: 0.77 } } },
    { name: "yolo11s_fire_v2", path: "runs/detect/yolo11s_fire_v2/weights/best.pt", size_mb: 18.3,
      modified: NOW - 86400 * 20, recommended: false,
      metrics: { test_dfire: { mAP50: 0.735, recall_fire: 0.85, recall_smoke: 0.79 } } },
    { name: "yolov8n_baseline", path: "runs/detect/yolov8n_baseline/weights/best.pt", size_mb: 6.2,
      modified: NOW - 86400 * 60, recommended: false, metrics: {} },
  ],
  recommended: MODEL,
  reason: "Cân bằng tốc độ/độ chính xác trên CPU",
  engines: [
    { id: "", name: "Hệ thống FireWatch (temporal)", available: true },
    { id: "v2", name: "Hệ thống nhóm v2 (YOLO26n + ngữ cảnh đồ vật)", available: true, default_conf: 0.03 },
  ],
};

export const videos: VideosResponse = {
  videos: [
    { group: "DATA/eval/fire", name: "kitchen_fire_01.mp4", path: "DATA/eval/fire/kitchen_fire_01.mp4", size_mb: 12.4 },
    { group: "DATA/eval/fire", name: "warehouse_fire.mp4", path: "DATA/eval/fire/warehouse_fire.mp4", size_mb: 48.1 },
    { group: "DATA/eval/smoke", name: "corridor_smoke.mp4", path: "DATA/eval/smoke/corridor_smoke.mp4", size_mb: 22.0 },
    { group: "DATA/eval/nhieu_moi", name: "sunset_window.mp4", path: "DATA/eval/nhieu_moi/sunset_window.mp4", size_mb: 9.7 },
    { group: ".", name: "demo.mp4", path: "demo.mp4", size_mb: 3.1 },
  ],
};

export const camera: CameraInfo = { configured: true, ip: "192.168.1.64" };

function finished(id: number, kind: Run["kind"], state: Run["status"], max: LevelName, nEvents: number,
  hoursAgo: number): Run {
  const started = NOW - hoursAgo * 3600;
  const video = kind === "video";
  return run(id, {
    kind, status: state, n_events: nEvents, started_at: started, ended_at: started + (video ? 95 : 5400), pid: null,
    source: video ? `DATA/eval/fire/clip_${id}.mp4` : "camera_192.168.1.64",
    out_dir: `runs/detect/app/${id}_${kind}`, frames: video ? 2850 : 81000, yolo_frames: video ? 640 : 15200,
    fps: video ? 30.1 : 15.0, mean_latency_ms: video ? 21.4 : 18.9,
    summary: {
      max_level: max, first_alert_t: max === "safe" ? null : 12.4, frames: video ? 2850 : 81000,
      yolo_frames: video ? 640 : 15200, yolo_ratio: video ? 0.2246 : 0.1877, mean_tier0_ms: 1.2,
      mean_tier1_ms: 17.8, mean_latency_ms: 18.9, fps: video ? 30.1 : 15.0, duration_sec: video ? 95 : 5400,
      events: nEvents, ...(state === "error" ? { error: "Không mở được nguồn video" } : {}),
    },
  });
}

const ERROR_RUN: Run = {
  ...finished(41, "live", "error", "safe", 0, 2),
  ended_at: NOW - 30, frames: 0, yolo_frames: 0, fps: 0,
  summary: { max_level: "safe", first_alert_t: null, error: "Không mở được camera 192.168.1.64" },
};

export const runs: RunsResponse = {
  runs: [
    { ...ACTIVE, n_events: 3 },
    ERROR_RUN,
    finished(40, "video", "done", "danger", 6, 3),
    finished(39, "video", "done", "suspicious", 3, 5),
    finished(38, "video", "done", "safe", 1, 8),
    finished(37, "live", "stopped", "danger", 9, 20),
    finished(36, "live", "stopped", "safe", 2, 30),
    finished(35, "video", "error", "safe", 0, 40),
    finished(34, "video", "stopped", "suspicious", 2, 50),
    finished(33, "live", "done", "suspicious", 4, 72),
    finished(32, "video", "done", "danger", 5, 96),
    finished(31, "video", "done", "safe", 1, 120),
    finished(30, "live", "stopped", "danger", 7, 150),
  ],
};

const DETAIL_RUN: Run = finished(40, "video", "done", "danger", 6, 3);
delete DETAIL_RUN.n_events; // /api/runs/:id has no n_events (store.get_run)

const pad = (n: number, w: number) => String(n).padStart(w, "0");
function ev(id: number, t: number, level: string, fire: number, smoke: number, note: string | null): RunEvent {
  return {
    id, run_id: 40, t_video: t, ts: DETAIL_RUN.started_at + t, level, fire_ratio: fire, smoke_ratio: smoke,
    max_conf: fire > 0 ? 0.4 + fire / 2 : null,
    snapshot_path: `events/${pad(id - 1, 4)}_${pad(Math.floor(t), 6)}s_${level}.jpg`,
    latency_ms: 19.3, note, notified: 0, acked_at: null,
  };
}

const FIRE = [0, 40, 310, 520, 180, 610, 90, 0];
const SMOKE = [5, 220, 400, 480, 300, 520, 160, 12];

export const runDetail: RunDetail = {
  run: DETAIL_RUN,
  events: [
    ev(1, 0.5, "safe", 0, 0, null),
    ev(2, 12.4, "suspicious", 0.08, 0.35, "Khói nhẹ 3/5 khung"),
    ev(3, 31.0, "danger", 0.66, 0.48, "Lửa liên tục 2.1 s"),
    ev(4, 58.2, "suspicious", 0.12, 0.4, "Lửa giảm"),
    ev(5, 77.9, "danger", 0.71, 0.52, "Lửa liên tục 2.0 s"),
    ev(6, 92.0, "safe", 0, 0.02, null),
  ],
  minutes: FIRE.map((fire, m) => ({ minute: m, frames: 900, fire_frames: fire, smoke_frames: SMOKE[m] })),
  video: "runs/detect/app/40_video/annotated.mp4",
  rel_dir: "40_video",
};

export const record: RecordResponse = {
  status: { recording: false, file: null, dir: null, frames: 0, elapsed: 0, seconds: null, fps: 0, error: null,
    started_at: null },
  folder: "DATA/eval/nhieu_moi",
  default_folder: "DATA/eval/nhieu_moi",
  files: [
    { name: "bep_20261110_201500.mp4", size_mb: 34.2, mtime: NOW - 86400 },
    { name: "hanh_lang_20261109_093000.mp4", size_mb: 12.8, mtime: NOW - 86400 * 2 },
  ],
};

export const imageTestResult: ImageTestResponse = {
  model: MODEL,
  engine: "",
  conf: 0.25,
  latency_ms: 14.8,
  width: 1280,
  height: 720,
  counts: { fire: 2, smoke: 1 },
  detections: [
    { cls_name: "fire", confidence: 0.862, bbox_xyxy: [120, 150, 420, 510], area_ratio: 0.117 },
    { cls_name: "fire", confidence: 0.745, bbox_xyxy: [440, 210, 600, 430], area_ratio: 0.038 },
    { cls_name: "smoke", confidence: 0.612, bbox_xyxy: [100, 60, 520, 230], area_ratio: 0.077 },
  ],
  annotated_url: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='640' height='360'><rect width='640' height='360' fill='%23222'/><rect x='60' y='75' width='150' height='180' fill='none' stroke='%23e62828' stroke-width='4'/><text x='64' y='70' fill='%23fff' font-size='16'>fire 86.2%</text></svg>",
};
