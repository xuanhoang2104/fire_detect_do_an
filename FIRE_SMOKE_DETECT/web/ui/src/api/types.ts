/**
 * Backend payload types. Source of truth: server/api.py, app/worker.py write_status/close,
 * app/store.py (runs/events/minute_stats rows), app/catalog.py, app/recorder.py.
 */
export type LevelName = "safe" | "suspicious" | "danger";
export type RunKind = "video" | "live";
export type RunState = "running" | "done" | "stopped" | "error";

/** live/status.json written by the worker (+ heartbeat_age/stale added by /api/status).
 *  While a run starts, only run_id/kind/state("starting")/heartbeat_age/stale are present. */
export interface Status {
  run_id: number;
  kind: RunKind;
  state: string;
  pid?: number;
  message?: string;
  heartbeat?: number;
  t?: number;
  duration?: number | null;
  progress?: number | null;
  frames?: number;
  fps?: number;
  yolo_ratio?: number | null;
  mean_latency_ms?: number;
  level?: LevelName | null;
  observed?: LevelName | null;
  latched?: boolean;
  clear_for_sec?: number | null;
  reason?: string;
  fire_ratio?: number | null;
  smoke_ratio?: number | null;
  max_level?: LevelName;
  events?: number;
  camera_ip?: string | null;
  telegram?: string | null;
  heartbeat_age?: number | null;
  stale?: boolean;
  /** Last processed frame; null before the first frame. */
  frame?: FrameInfo | null;
}

/** Per-frame cascade info in /api/status (gate = Tier 0 let the frame through). */
export interface FrameInfo {
  gate: boolean;
  n_det: number;
  tier0_ms: number;
  tier1_ms: number;
  tier2_ms: number;
}

/** worker.close() summary; `{}` while the run is still running. */
export interface RunSummary {
  max_level?: LevelName;
  first_alert_t?: number | null;
  frames?: number;
  yolo_frames?: number;
  yolo_ratio?: number | null;
  mean_tier0_ms?: number;
  mean_tier1_ms?: number;
  mean_latency_ms?: number;
  fps?: number;
  duration_sec?: number;
  events?: number;
  error?: string;
}

export interface Run {
  id: number;
  kind: RunKind;
  source: string;
  model: string;
  decider: string;
  conf: number;
  out_dir: string;
  status: RunState;
  pid?: number | null;
  started_at: number;
  ended_at?: number | null;
  frames?: number | null;
  yolo_frames?: number | null;
  fps?: number | null;
  mean_latency_ms?: number | null;
  /** Only in /api/runs (list); absent from /api/status active and /api/runs/:id. */
  n_events?: number;
  summary: RunSummary;
}

export interface StatusResponse {
  active: Run | null;
  status: Status | null;
}

export interface RunEvent {
  id: number;
  run_id: number;
  t_video: number | null;
  ts: number;
  /** LevelName, or non-level events "camera_lost" / "camera_ip". */
  level: string;
  fire_ratio?: number | null;
  smoke_ratio?: number | null;
  max_conf?: number | null;
  /** Relative to the run's out_dir; image URL = `/api/files/${rel_dir}/${snapshot_path}`. */
  snapshot_path?: string | null;
  latency_ms?: number | null;
  note?: string | null;
  notified?: number;
  acked_at?: number | null;
}

/** GET /api/events: newest events across runs, with their run's kind/source and snapshot folder. */
export interface RecentEvent extends RunEvent {
  run_kind: RunKind;
  run_source: string;
  rel_dir: string | null;
}

export interface EventsResponse {
  events: RecentEvent[];
}

export interface MinuteStat {
  minute: number;
  frames: number;
  fire_frames: number;
  smoke_frames: number;
}

export interface RunDetail {
  run: Run;
  events: RunEvent[];
  minutes: MinuteStat[];
  video: string | null;
  /** out_dir relative to the app output root; null if outside it. */
  rel_dir: string | null;
}

export interface RunsResponse {
  runs: Run[];
}

export interface ModelInfo {
  name: string;
  path: string;
  size_mb: number;
  modified: number;
  recommended: boolean;
  /** {test_set: {mAP50, recall_fire, recall_smoke, ...}}; `{}` when not evaluated. */
  metrics: Record<string, Record<string, number>>;
}

export interface Engine {
  id: "" | "v2";
  name: string;
  available: boolean;
  default_conf?: number;
}

export interface ModelsResponse {
  models: ModelInfo[];
  recommended: string;
  reason: string;
  engines: Engine[];
}

export interface VideoItem {
  group: string;
  name: string;
  path: string;
  size_mb: number;
}

export interface VideosResponse {
  videos: VideoItem[];
}

export interface CameraInfo {
  configured: boolean;
  ip: string | null;
}

/** POST /api/camera/test. `message` is ASCII-only; the UI words its own result from ok/saved. */
export interface CameraTestResponse {
  ok: boolean;
  saved: boolean;
  ip: string;
  message: string;
}

/** One device from POST /api/camera/discover (camera/discovery.py: verified first). */
export interface CameraCandidate {
  ip: string;
  ports: number[];
  verified: boolean;
}

export interface DiscoverResponse {
  cameras: CameraCandidate[];
}

export interface RecordStatus {
  recording: boolean;
  file?: string | null;
  dir?: string | null;
  elapsed?: number;
  seconds?: number | null;
  frames?: number;
  fps?: number;
  error?: string | null;
  started_at?: number | null;
}

export interface RecordFile {
  name: string;
  size_mb: number;
  mtime: number;
}

export interface RecordResponse {
  status: RecordStatus;
  folder: string;
  default_folder: string;
  files: RecordFile[];
}

export interface ImageDetection {
  cls_name: string; // "fire" | "smoke"
  confidence: number;
  bbox_xyxy: [number, number, number, number];
  area_ratio: number;
}

/** POST /api/image/test: one still image through YOLO only (no alert level: that needs a sequence of frames). */
export interface ImageTestRequest {
  image_b64: string;
  model: string;
  conf: number;
  engine: "" | "v2";
}

export interface ImageTestResponse {
  model: string;
  engine: "" | "v2";
  conf: number;
  latency_ms: number;
  width: number;
  height: number;
  counts: { fire: number; smoke: number };
  /** Highest confidence first. */
  detections: ImageDetection[];
  /** JPEG data URL with the boxes drawn. */
  annotated_url: string;
}
