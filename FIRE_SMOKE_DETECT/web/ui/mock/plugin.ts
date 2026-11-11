/**
 * Dev-only mock API (`npx vite --mode mock`): serves fixtures so every alert state can be
 * screenshotted without the backend. Lives in configureServer, so it never reaches the build.
 *   GET /__mock/scenario?name=<key of SCENARIOS>   switch the /api/status scenario
 *   GET /__mock/offline?on=1|0                     make /api/status answer 503
 */
import { readFileSync } from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { SCENARIOS, camera, models, record, runDetail, runs, videos } from "./fixtures.ts";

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

export function mockApi(): Plugin {
  let scenario = "idle";
  let offline = false;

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
          console.log(`[mock] POST ${p} ${await readBody(req)}`);
          return send(res, 200, { ok: true });
        }

        if (p === "/api/status") {
          return offline ? send(res, 503, { detail: "mock offline" }) : send(res, 200, SCENARIOS[scenario]);
        }
        if (p === "/api/models") return send(res, 200, models);
        if (p === "/api/videos") return send(res, 200, videos);
        if (p === "/api/camera") return send(res, 200, camera);
        if (p === "/api/runs") return send(res, 200, runs);
        if (p === "/api/record") return send(res, 200, record);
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
