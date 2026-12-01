/**
 * Dev-only mock API (`npx vite --mode mock`): serves fixtures so every alert state can be
 * screenshotted without the backend. Lives in configureServer, so it never reaches the build.
 *   GET /__mock/scenario?name=<key of SCENARIOS>   switch the /api/status scenario
 *   GET /__mock/offline?on=1|0                     make /api/status answer 503
 * POST /api/runs {kind:"video"} switches to "video_running"; POST /api/runs/40/stop then back to "idle".
 * POST /api/record/start starts a fake recording (409 while a live session runs, as the backend); stop saves it.
 */
import { readFileSync } from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import type { RecordFile, RecordStatus, StatusResponse } from "../src/api/types";
import { SCENARIOS, camera, imageTestResult, models, recentEvents, record, runDetail, runs, videos } from "./fixtures.ts";

function send(res: ServerResponse, code: number, body: unknown) {
  res.statusCode = code;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(JSON.stringify(body));
}

function readBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve) => {
    let raw = "";
    req.on("data", (chunk) => (raw += chunk));
    req.on("end", () => resolve(raw));
    req.on("error", () => resolve(raw));
  });
}

/** Dev-only: make a running scenario's ratios and Tier 0 gate drift with the clock so live charts have a shape. */
function animated(resp: StatusResponse): StatusResponse {
  const st = resp.status;
  if (!resp.active || !st || st.state !== "running" || st.stale || st.fire_ratio == null || !st.frame) return resp;
  const t = Date.now() / 1000;
  const w = 0.5 + 0.5 * Math.sin(t / 7);
  const vary = (base: number, floor: number) => Math.round((base > 0 ? base * (0.75 + 0.25 * w) : floor * w) * 1000) / 1000;
  return {
    ...resp,
    status: {
      ...st, fire_ratio: vary(st.fire_ratio, 0.03), smoke_ratio: vary(st.smoke_ratio ?? 0, 0.05),
      frame: { ...st.frame, gate: Math.sin(t / 5) > -0.3, n_det: Math.round(w * 3) },
    },
  };
}

export function mockApi(): Plugin {
  let scenario = "idle";
  let offline = false;
  let rec: RecordStatus = { ...record.status };
  const recFiles: RecordFile[] = [...record.files];

  /** The fake recorder: 15 fps from started_at, ends by itself after `seconds`. */
  const recStatus = (): RecordStatus => {
    if (rec.recording && rec.started_at != null) {
      const elapsed = Date.now() / 1000 - rec.started_at;
      if (rec.seconds && elapsed >= rec.seconds) return recStop();
      rec = { ...rec, elapsed: Math.round(elapsed * 10) / 10, frames: Math.floor(elapsed * 15), fps: elapsed > 1 ? 14.9 : 0 };
    }
    return rec;
  };
  const recStop = (): RecordStatus => {
    if (rec.recording) {
      rec = { ...rec, recording: false };
      recFiles.unshift({ name: rec.file ?? "", size_mb: Math.round((rec.frames ?? 0) / 15 * 4) / 10, mtime: Date.now() / 1000 });
    }
    return rec;
  };

  return {
    name: "mock-api",
    apply: "serve",
    configureServer(server) {
      const frame = readFileSync(fileURLToPath(new URL("./frame.jpg", import.meta.url)));

      server.middlewares.use(async (req, res, next) => {
        const url = new URL(req.url ?? "/", "http://localhost");
        const p = url.pathname;

        if (p === "/__mock/scenario") {
          const name = url.searchParams.get("name") ?? "";
          if (!(name in SCENARIOS)) {
            return send(res, 404, { detail: `unknown scenario '${name}'`, scenarios: Object.keys(SCENARIOS) });
          }
          scenario = name;
          return send(res, 200, { ok: true, scenario });
        }
        if (p === "/__mock/offline") {
          offline = url.searchParams.get("on") === "1";
          return send(res, 200, { ok: true, offline });
        }
        if (!p.startsWith("/api/")) return next();

        if (p === "/api/stream.mjpg" || p === "/api/record/stream.mjpg" || p.startsWith("/api/files/")) {
          res.statusCode = 200;
          res.setHeader("Content-Type", "image/jpeg");
          res.setHeader("Cache-Control", "no-store");
          return res.end(frame);
        }

        if (req.method === "POST") {
          const raw = await readBody(req);
          console.log(`[mock] POST ${p} ${raw}`);
          // A video test plays out: start → video_running (run #40), stop → idle, so the result panel shows.
          if (p === "/api/runs" && raw.includes('"kind":"video"')) {
            scenario = "video_running";
            return send(res, 200, SCENARIOS.video_running.active);
          }
          if (p === "/api/runs/40/stop" && scenario === "video_running") scenario = "idle";
          if (p === "/api/record/start") {
            const live = SCENARIOS[scenario].active;
            if (live?.kind === "live") {
              return send(res, 409, { detail: `Dang giam sat truc tiep (lan chay #${live.id}) - dung truoc khi quay` });
            }
            if (recStatus().recording) return send(res, 409, { detail: "Dang quay roi" });
            const body = JSON.parse(raw || "{}") as { label?: string; seconds?: number; folder?: string };
            const d = new Date();
            const stamp = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}_${String(d.getHours()).padStart(2, "0")}${String(d.getMinutes()).padStart(2, "0")}${String(d.getSeconds()).padStart(2, "0")}`;
            const file = `${body.label || "cam"}_${stamp}.mp4`;
            rec = { recording: true, file, dir: body.folder || record.default_folder, frames: 0, elapsed: 0,
              seconds: body.seconds || null, fps: 0, error: null, started_at: Date.now() / 1000 };
            return send(res, 200, { ok: true, file, status: rec });
          }
          if (p === "/api/record/stop") return send(res, 200, { ok: true, status: recStop() });
          if (p === "/api/image/test") {
            const body = JSON.parse((await readBody(req)) || "{}");
            const empty = { counts: { fire: 0, smoke: 0 }, detections: [] };
            // a tiny image (under ~1.5 KB) comes back with no boxes, to see the empty result
            return send(res, 200, {
              ...imageTestResult,
              ...(String(body.image_b64 ?? "").length < 2000 ? empty : {}),
              engine: body.engine ?? "",
              model: body.engine === "v2" ? "nhom_v2 (T_26n)" : body.model || imageTestResult.model,
              conf: body.conf ?? imageTestResult.conf,
            });
          }
          return send(res, 200, { ok: true });
        }

        if (p === "/api/status") {
          return offline ? send(res, 503, { detail: "mock offline" }) : send(res, 200, animated(SCENARIOS[scenario]));
        }
        if (p === "/api/events") {
          const limit = Number(url.searchParams.get("limit")) || recentEvents.events.length;
          const since = Number(url.searchParams.get("since")) || 0;
          return send(res, 200, { events: recentEvents.events.filter((e) => e.ts >= since).slice(0, limit) });
        }
        if (p === "/api/models") return send(res, 200, models);
        if (p === "/api/videos") return send(res, 200, videos);
        if (p === "/api/camera") return send(res, 200, camera);
        if (p === "/api/runs") return send(res, 200, runs);
        if (p === "/api/record") {
          const folder = url.searchParams.get("folder")?.trim() || record.default_folder;
          if (!folder.startsWith("DATA/")) return send(res, 400, { detail: `Thu muc phai nam trong DATA/: '${folder}'` });
          const files = folder === record.default_folder ? recFiles : [];
          return send(res, 200, { ...record, status: recStatus(), folder, files });
        }
        const m = /^\/api\/runs\/(\d+)$/.exec(p);
        if (m) {
          const run = runs.runs.find((r) => r.id === Number(m[1]));
          if (!run) return send(res, 404, { detail: "Khong co lan chay nay" });
          if (run.id === runDetail.run.id) return send(res, 200, runDetail);
          return send(res, 200, { ...runDetail, run, rel_dir: run.out_dir.split("/").pop() });
        }
        return send(res, 404, { detail: "Not Found" });
      });
    },
  };
}
