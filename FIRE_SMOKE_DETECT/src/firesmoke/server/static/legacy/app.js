// FireWatch - giao dien: goi API, hoi trang thai dinh ky, ve ket qua. Khong dung thu vien ngoai.
"use strict";

const $ = (id) => document.getElementById(id);
const LEVEL_TEXT = {
  safe: "An toàn", suspicious: "Nghi ngờ", danger: "Nguy hiểm",
  camera_lost: "Mất camera", camera_ip: "Đổi IP camera", ack: "Đã xác nhận", null: "Đang khởi động",
};
// Dang chot Nguy hiem ma hien tai khong con thay lua -> giai thich vi sao muc khong tu ha
const latchNote = (st) => (st?.latched && st.observed !== "danger"
  ? `Đã chốt — ${st.clear_for_sec != null ? `không còn thấy lửa/khói ${fmtT(st.clear_for_sec)}` : "đang chờ xác nhận"}. Kiểm tra hiện trường rồi bấm xác nhận.`
  : "");
const STATUS_TEXT = { running: "Đang chạy", done: "Xong", stopped: "Đã dừng", error: "Lỗi" };
const KIND_TEXT = { video: "Video", live: "Trực tiếp" };

const state = { models: [], recommended: null, reason: "", active: null, status: null, selectedRun: null };

// ---------------------------------------------------------------- tien ich
async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: opts.body ? { "Content-Type": "application/json" } : {},
    ...opts, body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch { /* khong phai JSON */ }
  if (!res.ok) {
    const d = data && data.detail;
    const msg = typeof d === "string" ? d : Array.isArray(d) ? d.map((x) => x.msg).join("; ") : res.statusText;
    throw new Error(msg);
  }
  return data;
}
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtT = (sec) => {
  if (sec == null) return "–";
  const s = Math.max(0, Math.round(sec)); const h = Math.floor(s / 3600);
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0"); const ss = String(s % 60).padStart(2, "0");
  return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
};
const pct = (x, d = 0) => (x == null ? "–" : `${(x * 100).toFixed(d)}%`);
const num = (x, d = 1) => (x == null ? "–" : Number(x).toFixed(d));
const when = (epoch) => (epoch ? new Date(epoch * 1000).toLocaleString("vi-VN", { hour12: false }) : "–");
const pill = (level, text) => `<span class="pill" data-level="${esc(level)}">${esc(text ?? LEVEL_TEXT[level] ?? level)}</span>`;
function msg(el, text, kind = "") { el.textContent = text || ""; el.className = `form-msg ${kind}`; }

// ---------------------------------------------------------------- tab
function showTab(name) {
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === name)));
  ["video", "live", "history", "record"].forEach((t) => { $(`view-${t}`).hidden = t !== name; });
  try { localStorage.setItem("fw.tab", name); } catch { /* bo qua */ }
  if (name === "history") loadRuns();
  if (name === "record") pollRecord();
}
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));

// ---------------------------------------------------------------- model
function modelInfoHtml(m) {
  if (!m) return "";
  const row = (label, set, key) => {
    const v = m.metrics?.[set]?.[key];
    return `<tr><td>${label}</td><td class="num">${v == null ? "–" : v.toFixed(3)}</td></tr>`;
  };
  const has = Object.keys(m.metrics || {}).length;
  return `${m.recommended ? '<span class="tag rec">Đề xuất</span> ' : ""}<span class="tag">${m.size_mb} MB</span>
    ${has ? `<table>
      ${row("Recall lửa · ảnh màu", "test_color", "recall_fire")}
      ${row("Recall khói · ảnh màu", "test_color", "recall_smoke")}
      ${row("Recall lửa · hồng ngoại thật", "test_ir", "recall_fire")}
      ${row("Recall khói · hồng ngoại thật", "test_ir", "recall_smoke")}
    </table>` : '<p class="reason">Chưa có số đo trong runs/eval/summary.json.</p>'}
    ${m.recommended && state.reason ? `<p class="reason">${esc(state.reason)}</p>` : ""}`;
}
function fillModels() {
  for (const [sel, info] of [["videoModel", "videoModelInfo"], ["liveModel", "liveModelInfo"]]) {
    const el = $(sel);
    el.innerHTML = state.models.map((m) =>
      `<option value="${esc(m.name)}">${esc(m.name)}${m.recommended ? " (đề xuất)" : ""}</option>`).join("");
    const update = () => { $(info).innerHTML = modelInfoHtml(state.models.find((m) => m.name === el.value)); };
    el.addEventListener("change", update);
    update();
  }
}
// He thong phat hien: FireWatch (model + nguong chon duoi) | he thong nhom v2 (mo hinh cua nhom + thanh nguong YOLO26n rieng)
const V2_HINT = "Hệ thống nhóm v2 dùng mô hình của nhóm (YOLO26n + ngữ cảnh đồ vật). Nhóm kiểm định với ngưỡng 0.03 (thấp có chủ đích); tăng lên thì bớt nhạy với điểm sáng nhưng dễ sót lửa. Lần đầu app tự khởi động máy chủ v2 — chờ 15–60 giây nạp mô hình.";
function fillEngines(engines) {
  const v2Engine = engines.find((e) => e.id === "v2");
  for (const p of ["video", "live"]) {
    const el = $(`${p}Engine`);
    el.innerHTML = engines.map((e) =>
      `<option value="${esc(e.id)}"${e.available ? "" : " disabled"}>${esc(e.name)}${e.available ? "" : " (chưa có gói)"}</option>`).join("");
    if (v2Engine && v2Engine.default_conf != null) {
      $(`${p}V2Conf`).value = v2Engine.default_conf;
      $(`${p}V2ConfOut`).textContent = Number($(`${p}V2Conf`).value).toFixed(2);
    }
    const update = () => {
      const v2 = el.value === "v2";
      $(`${p}ModelBox`).hidden = v2;
      $(`${p}V2Box`).hidden = !v2;
      $(`${p}EngineHint`).hidden = !v2;
      $(`${p}EngineHint`).textContent = v2 ? V2_HINT : "";
    };
    el.addEventListener("change", update);
    update();
  }
}
// nguong gui len khi tao lan chay: v2 -> thanh nguong YOLO26n cua nhom, con lai -> thanh nguong model FireWatch
const runConf = (p) => Number($($(`${p}Engine`).value === "v2" ? `${p}V2Conf` : `${p}Conf`).value);
for (const id of ["videoConf", "liveConf", "videoV2Conf", "liveV2Conf"]) {
  $(id).addEventListener("input", () => { $(`${id}Out`).textContent = Number($(id).value).toFixed(2); });
}

// ---------------------------------------------------------------- video
async function loadVideos() {
  const { videos } = await api("/api/videos");
  const groups = {};
  for (const v of videos) (groups[v.group] ||= []).push(v);
  $("videoSelect").innerHTML = '<option value="">— Chọn video —</option>' +
    Object.entries(groups).map(([g, vs]) => `<optgroup label="${esc(g === "." ? "Thư mục gốc dự án" : g)}">${
      vs.map((v) => `<option value="${esc(v.path)}">${esc(v.name)} · ${v.size_mb} MB</option>`).join("")}</optgroup>`).join("");
}
$("videoForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const source = $("videoPath").value.trim() || $("videoSelect").value;
  if (!source) return msg($("videoMsg"), "Chọn một video hoặc dán đường dẫn.", "error");
  try {
    $("videoStart").disabled = true;
    const run = await api("/api/runs", { method: "POST", body: {
      kind: "video", source, model: $("videoModel").value, conf: runConf("video"), engine: $("videoEngine").value } });
    msg($("videoMsg"), `Đã bắt đầu lần chạy #${run.id}. Đang nạp model…`);
    $("videoResult").innerHTML = "";
    await poll();
  } catch (err) {
    msg($("videoMsg"), err.message, "error");
  } finally { $("videoStart").disabled = false; }
});

// ---------------------------------------------------------------- camera / live
async function loadCamera() {
  const cam = await api("/api/camera");
  if (cam.ip && !$("camIp").value) $("camIp").value = cam.ip;
  if (cam.ip && !$("recIp").value) $("recIp").value = cam.ip;
  if (!cam.configured) msg($("camMsg"), "Chưa cấu hình camera: tạo configs/camera.local.yaml (xem configs/camera.yaml).", "error");
}
$("camTest").addEventListener("click", async () => {
  const ip = $("camIp").value.trim();
  msg($("camMsg"), `Đang mở thử RTSP ở ${ip}…`);
  $("camTest").disabled = true;
  try {
    const r = await api("/api/camera/test", { method: "POST", body: { ip } });
    if (r.ok) {
      msg($("camMsg"), r.saved ? "Kết nối được, đã lưu IP." : "Kết nối được, nhưng không lưu được IP vào configs/camera.local.yaml.", r.saved ? "ok" : "error");
    } else {
      $("camTest").disabled = false;
      alert(`Không mở được camera ở ${ip}. App sẽ tự dò camera trong mạng để gợi ý IP đúng.`);
      $("camDiscover").click();  // IP sai -> tu do de goi y IP dung (spec A4)
      return;
    }
  } catch (err) { msg($("camMsg"), err.message, "error"); } finally { $("camTest").disabled = false; }
});
$("camDiscover").addEventListener("click", async () => {
  msg($("camMsg"), "Đang quét mạng và xác minh từng thiết bị (10–40 giây)…");
  $("camDiscover").disabled = true;
  $("camList").innerHTML = "";
  try {
    const { cameras } = await api("/api/camera/discover", { method: "POST" });
    if (!cameras.length) return msg($("camMsg"), "Không thấy thiết bị nào giống camera. Camera đã bật và cùng wifi chưa?", "error");
    $("camList").innerHTML = cameras.map((c) => `<li>
      <span class="ip">${esc(c.ip)}</span><span class="ports">cổng ${c.ports.join(", ")}</span>
      ${c.verified ? pill("safe", "Đã xác minh") : pill("idle", "Chưa xác minh")}
      <button type="button" class="btn small" data-ip="${esc(c.ip)}">Dùng</button></li>`).join("");
    const ok = cameras.filter((c) => c.verified).length;
    msg($("camMsg"), ok ? `Tìm thấy ${ok} camera mở được bằng mật khẩu đã lưu.` : "Có thiết bị mở cổng camera nhưng không mở được RTSP bằng mật khẩu đã lưu.", ok ? "ok" : "error");
  } catch (err) { msg($("camMsg"), err.message, "error"); } finally { $("camDiscover").disabled = false; }
});
$("camList").addEventListener("click", (e) => {
  const ip = e.target.dataset?.ip;
  if (ip) { $("camIp").value = ip; msg($("camMsg"), `Đã chọn ${ip}.`); }
});
$("liveForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    $("liveStart").disabled = true;
    const run = await api("/api/runs", { method: "POST", body: {
      kind: "live", ip: $("camIp").value.trim(), model: $("liveModel").value, conf: runConf("live"), engine: $("liveEngine").value } });
    msg($("liveMsg"), `Đã bắt đầu phiên giám sát #${run.id}. Đang nạp model và kết nối camera…`);
    await poll();
  } catch (err) { msg($("liveMsg"), err.message, "error"); } finally { $("liveStart").disabled = false; }
});
$("liveSwitch").addEventListener("click", async () => {
  if (!state.active) return;
  try {
    await api(`/api/runs/${state.active.id}/camera`, { method: "POST", body: { ip: $("camIp").value.trim() } });
    msg($("liveMsg"), "Đã gửi lệnh chuyển camera.", "ok");
  } catch (err) { msg($("liveMsg"), err.message, "error"); }
});

async function stopActive(msgEl) {
  if (!state.active) return;
  const id = state.active.id;
  try {
    await api(`/api/runs/${id}/stop`, { method: "POST" });
    msg(msgEl, "Đang dừng… (worker ghi nốt kết quả)");
    setTimeout(async () => {  // worker treo (vd dang ket noi camera) -> cho buoc dung
      if (state.active && state.active.id === id && confirm("Tiến trình chưa dừng sau 15 giây. Buộc dừng?")) {
        await api(`/api/runs/${id}/stop?force=true`, { method: "POST" });
        poll();
      }
    }, 15000);
  } catch (err) { msg(msgEl, err.message, "error"); }
}
$("videoStop").addEventListener("click", () => stopActive($("videoMsg")));
async function ackActive(msgEl) {
  if (!state.active) return;
  try {
    await api(`/api/runs/${state.active.id}/ack`, { method: "POST" });
    msg(msgEl, "Đã xác nhận. Nếu vẫn còn lửa, hệ thống sẽ báo lại ngay.", "ok");
  } catch (err) { msg(msgEl, err.message, "error"); }
}
$("videoAck").addEventListener("click", () => ackActive($("videoMsg")));
$("liveAck").addEventListener("click", () => ackActive($("liveMsg")));
$("liveStop").addEventListener("click", () => stopActive($("liveMsg")));

// ---------------------------------------------------------------- trang thai
function readouts(items) {
  return items.map(([k, v]) => `<div class="readout"><div class="k">${esc(k)}</div><div class="v">${v}</div></div>`).join("");
}
function renderVideoStatus(st, active) {
  const running = active && active.kind === "video";
  $("videoStop").hidden = !running;
  $("videoStart").disabled = Boolean(active);
  $("videoProgressWrap").hidden = !(running && st?.progress != null);
  $("videoAck").hidden = !(running && st?.latched);
  if (running && st) {
    $("videoProgress").style.width = pct(st.progress ?? 0, 1);
    $("videoReadouts").innerHTML = readouts([
      ["Mức hiện tại", pill(st.level ?? "idle", st.state === "starting" ? "Đang nạp"
        : LEVEL_TEXT[st.level] + (st.latched && st.observed !== "danger" ? " (đã chốt)" : ""))],
      ["Thời điểm", `${fmtT(st.t)} / ${fmtT(st.duration)}`],
      ["Tốc độ", `${num(st.fps)} fps`],
      ["Khung chạy YOLO", pct(st.yolo_ratio)],
      ["Độ trễ TB", `${num(st.mean_latency_ms)} ms`],
      ["Sự kiện", st.events ?? 0],
    ]);
    if (st.state !== "starting") msg($("videoMsg"), latchNote(st) || `Lần chạy #${active.id} · ${pct(st.progress ?? 0)}`, latchNote(st) ? "error" : "");
  }
}
function renderLiveStatus(st, active) {
  const running = active && active.kind === "live";
  $("liveStop").hidden = !running;
  $("liveSwitch").hidden = !running;
  $("liveAck").hidden = !(running && st?.latched);
  $("liveStart").disabled = Boolean(active);
  const banner = $("liveBanner");
  if (!running) {
    banner.dataset.level = "idle";
    $("liveLevel").textContent = active ? "Đang có lần kiểm thử video" : "Chưa giám sát";
    $("liveLevelDetail").textContent = "";
    return;
  }
  const lv = st?.state === "camera_lost" ? "camera_lost" : (st?.level ?? "idle");
  banner.dataset.level = lv;
  const word = { starting: "Đang khởi động", connecting: "Đang kết nối", camera_lost: "MẤT CAMERA" }[st?.state];
  $("liveLevel").textContent = word ?? LEVEL_TEXT[st?.level] ?? "Đang khởi động";
  $("liveLevelDetail").textContent = st?.message || latchNote(st) || st?.reason || "";
  $("liveReadouts").innerHTML = readouts([
    ["Camera", esc(st?.camera_ip ?? "–")],
    ["Telegram", st?.telegram == null ? "tắt" : st.telegram === "on" ? "đang bật" : `<span title="${esc(st.telegram)}">lỗi gửi</span>`],
    ["Thời gian chạy", fmtT(st?.t)],
    ["Tốc độ", `${num(st?.fps)} fps`],
    ["Khung chạy YOLO", pct(st?.yolo_ratio)],
    ["Độ trễ TB", `${num(st?.mean_latency_ms)} ms`],
    ["Sự kiện", st?.events ?? 0],
  ]);
}
// Luong MJPEG: 1 ket noi, trinh duyet tu hien khung moi (muot hon hoi anh tung tam).
// Chi mo luong cho khung cua lan chay dang chay; dong (bo src) khi khong con chay.
function setFrames(active) {
  const want = active ? (active.kind === "live" ? "liveFrame" : "videoFrame") : null;
  for (const [img, empty] of [["videoFrame", "videoEmpty"], ["liveFrame", "liveEmpty"]]) {
    const el = $(img);
    if (img === want) {
      if (el.dataset.run !== String(active.id)) {
        el.dataset.run = String(active.id);
        el.onload = () => { $(empty).hidden = true; };
        el.src = `/api/stream.mjpg?run=${active.id}`;
      }
    } else if (el.hasAttribute("src")) {
      el.removeAttribute("src"); delete el.dataset.run; $(empty).hidden = false;
    }
  }
}

let liveEventsFor = null;
async function poll() {
  let data;
  try { data = await api("/api/status"); } catch { return; }
  const prev = state.active;
  state.active = data.active;
  state.status = data.status;
  const chip = $("activeChip");
  chip.hidden = !data.active;
  if (data.active) {
    const st = data.status?.state;
    $("activeText").textContent = `#${data.active.id} · ${KIND_TEXT[data.active.kind]} · ${
      st === "camera_lost" ? "mất camera" : st === "connecting" ? "đang kết nối" : (LEVEL_TEXT[data.status?.level] ?? "khởi động")}`;
  }
  renderVideoStatus(data.status, data.active);
  renderLiveStatus(data.status, data.active);
  setFrames(data.active);
  if (data.active?.kind === "live" && (data.status?.events ?? 0) !== liveEventsFor) {
    liveEventsFor = data.status?.events ?? 0;
    const detail = await api(`/api/runs/${data.active.id}`);
    $("liveEvents").innerHTML = eventsHtml(detail);
  }
  if (prev && (!data.active || data.active.id !== prev.id)) {
    // lan chay vua ket thuc -> hien ket qua
    const detail = await api(`/api/runs/${prev.id}`);
    if (prev.kind === "video") {
      $("videoResult").innerHTML = resultHtml(detail);
      const r = detail.run;
      msg($("videoMsg"), `Lần chạy #${r.id}: ${STATUS_TEXT[r.status]}${r.summary.error ? " — " + r.summary.error : ""}`, r.status === "error" ? "error" : "ok");
    } else {
      msg($("liveMsg"), `Phiên #${prev.id}: ${STATUS_TEXT[detail.run.status]}`, detail.run.status === "error" ? "error" : "");
    }
  }
}

// ---------------------------------------------------------------- ket qua / lich su
function eventsHtml(detail) {
  const base = detail.rel_dir;
  return detail.events.map((e) => `<li class="event">
    ${e.snapshot_path && base ? `<a href="/api/files/${esc(base)}/${esc(e.snapshot_path)}" target="_blank" rel="noopener"><img loading="lazy" src="/api/files/${esc(base)}/${esc(e.snapshot_path)}" alt="Ảnh lúc ${fmtT(e.t_video)}"></a>` : ""}
    <div class="meta">${pill(e.level)}<span class="t">${fmtT(e.t_video)}</span></div>
    ${e.note ? `<div class="note">${esc(e.note)}</div>` :
      `<div class="note">lửa ${pct(e.fire_ratio)} · khói ${pct(e.smoke_ratio)} · conf ${num(e.max_conf, 2)}</div>`}
  </li>`).join("");
}
function minutesHtml(minutes) {
  if (!minutes.length) return "";
  const cols = minutes.map((m) => {
    const f = m.frames ? m.fire_frames / m.frames : 0; const s = m.frames ? m.smoke_frames / m.frames : 0;
    return `<div class="mcol" title="Phút ${m.minute}: lửa ${pct(f)}, khói ${pct(s)}">
      <span class="f" style="height:${(f * 100).toFixed(1)}%"></span><span class="s" style="height:${(s * 100).toFixed(1)}%"></span></div>`;
  }).join("");
  const last = minutes[minutes.length - 1].minute;
  return `<div class="minutes">
    <div class="legend"><span><i style="background:var(--danger)"></i>% khung có lửa</span><span><i style="background:var(--idle)"></i>% khung có khói</span><span>theo từng phút · cột cao = 100%</span></div>
    <div class="mchart">${cols}</div><div class="maxis"><span>phút 0</span><span>phút ${last}</span></div></div>`;
}
function resultHtml(detail) {
  const r = detail.run; const s = r.summary || {};
  return `<div class="summary-line">${pill(s.max_level ?? "idle", "Cao nhất: " + (LEVEL_TEXT[s.max_level] ?? "–"))}
      <span>Cảnh báo đầu tiên: <b>${fmtT(s.first_alert_t)}</b></span>
      ${detail.video ? `<button type="button" class="btn small" onclick="openVideo(${r.id})">Mở video kết quả</button>` : ""}</div>
    <div class="kv">
      <div><div class="k">Khung đã xử lý</div><div class="v">${r.frames ?? 0}</div></div>
      <div><div class="k">Khung chạy YOLO</div><div class="v">${pct(s.yolo_ratio, 1)}</div></div>
      <div><div class="k">Tốc độ</div><div class="v">${num(r.fps)} fps</div></div>
      <div><div class="k">Tier 0 / YOLO</div><div class="v">${num(s.mean_tier0_ms)} / ${num(s.mean_tier1_ms)} ms</div></div>
      <div><div class="k">Độ trễ TB / khung</div><div class="v">${num(r.mean_latency_ms)} ms</div></div>
      <div><div class="k">Model · ngưỡng</div><div class="v">${esc(r.model)} · ${r.conf}</div></div>
    </div>
    ${s.error ? `<p class="form-msg error">${esc(s.error)}</p>` : ""}
    ${minutesHtml(detail.minutes)}
    <h3 class="sub">Sự kiện (lúc mức thay đổi)</h3>
    <ul class="events">${eventsHtml(detail)}</ul>
    <p class="path">${esc(r.out_dir)}</p>`;
}
async function openVideo(id) {
  try { await api(`/api/runs/${id}/open`, { method: "POST" }); }
  catch (err) { alert(err.message); }
}
window.openVideo = openVideo;

async function loadRuns() {
  const { runs } = await api("/api/runs");
  $("runsBody").innerHTML = runs.map((r) => {
    const s = r.summary || {};
    const host = r.source.startsWith("rtsp://") ? r.source.match(/@?([\d.]+)(?::\d+)?\//)?.[1] : null;
    const src = host ? `camera ${host}` : r.source.split(/[\\/]/).pop();
    return `<tr data-id="${r.id}" class="${state.selectedRun === r.id ? "sel" : ""}">
      <td class="num">${r.id}</td><td>${when(r.started_at)}</td><td>${KIND_TEXT[r.kind] ?? r.kind}</td>
      <td class="src" title="${esc(r.source)}">${esc(src)}</td><td>${esc(r.model)}</td>
      <td class="num">${r.frames ?? 0}</td><td class="num">${pct(s.yolo_ratio)}</td>
      <td>${s.max_level ? pill(s.max_level) : "–"}</td><td class="num">${r.n_events}</td>
      <td>${pill(r.status === "error" ? "error" : r.status === "running" ? "suspicious" : "idle", STATUS_TEXT[r.status])}</td></tr>`;
  }).join("") || '<tr><td colspan="10">Chưa có lần chạy nào.</td></tr>';
}
$("runsBody").addEventListener("click", async (e) => {
  const tr = e.target.closest("tr[data-id]");
  if (!tr) return;
  state.selectedRun = Number(tr.dataset.id);
  document.querySelectorAll("#runsBody tr").forEach((x) => x.classList.toggle("sel", x === tr));
  const detail = await api(`/api/runs/${state.selectedRun}`);
  const r = detail.run;
  $("runDetail").hidden = false;
  $("runDetail").innerHTML = `<div class="detail-head"><h3>Lần chạy #${r.id}</h3>${pill(r.status === "error" ? "error" : "idle", STATUS_TEXT[r.status])}
    <span class="path">${esc(r.source)}</span></div>${resultHtml(detail)}`;
  $("runDetail").scrollIntoView({ behavior: "smooth", block: "start" });
});

// ---------------------------------------------------------------- quay video (chi ghi hinh goc)
let recWasRunning = false;
async function pollRecord() {
  let d;
  try { d = await api(`/api/record?folder=${encodeURIComponent($("recFolder").value.trim())}`); }
  catch (err) { return msg($("recMsg"), err.message, "error"); }
  if (!$("recFolder").value) $("recFolder").value = d.default_folder;
  const st = d.status;
  $("recStart").disabled = st.recording;
  $("recStop").hidden = !st.recording;
  $("recFolderName").textContent = d.folder;
  const img = $("recFrame");
  if (st.recording && !img.hasAttribute("src")) {
    img.onload = () => { $("recEmpty").hidden = true; };
    img.src = `/api/record/stream.mjpg?t=${Date.now()}`;
  } else if (!st.recording && img.hasAttribute("src")) {
    img.removeAttribute("src"); $("recEmpty").hidden = false;
  }
  $("recReadouts").innerHTML = st.file ? readouts([
    ["Trạng thái", st.recording ? pill("danger", "Đang quay") : pill("idle", "Đã dừng")],
    ["File", esc(st.file)],
    ["Đã quay", `${fmtT(st.elapsed)}${st.seconds ? ` / ${fmtT(st.seconds)}` : ""}`],
    ["Khung", st.frames],
    ["Tốc độ", `${num(st.fps)} fps`],
  ]) : "";
  if (recWasRunning && !st.recording) {
    msg($("recMsg"), st.error ? `Lỗi: ${st.error}` : `Đã lưu ${st.file} (${st.frames} khung).`, st.error ? "error" : "ok");
  }
  recWasRunning = st.recording;
  $("recFiles").innerHTML = d.files.map((f) => `<tr><td>${esc(f.name)}</td><td class="num">${f.size_mb} MB</td><td>${when(f.mtime)}</td></tr>`).join("")
    || '<tr><td colspan="3">Chưa có video nào.</td></tr>';
}
$("recForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    $("recStart").disabled = true;
    const r = await api("/api/record/start", { method: "POST", body: {
      ip: $("recIp").value.trim(), folder: $("recFolder").value.trim(), label: $("recLabel").value.trim(),
      seconds: Number($("recSeconds").value) || 0 } });
    msg($("recMsg"), `Đang kết nối camera và quay vào ${r.file}…`);
    recWasRunning = true;
    await pollRecord();
  } catch (err) { msg($("recMsg"), err.message, "error"); $("recStart").disabled = false; }
});
$("recStop").addEventListener("click", async () => {
  try { await api("/api/record/stop", { method: "POST" }); msg($("recMsg"), "Đang dừng và lưu file…"); }
  catch (err) { msg($("recMsg"), err.message, "error"); }
});
$("recFolder").addEventListener("change", pollRecord);

// ---------------------------------------------------------------- khoi dong
(async function init() {
  try {
    const m = await api("/api/models");
    state.models = m.models; state.recommended = m.recommended; state.reason = m.reason;
    fillModels();
    fillEngines(m.engines || [{ id: "", name: "Hệ thống FireWatch", available: true }]);
    await Promise.all([loadVideos(), loadCamera()]);
  } catch (err) { msg($("videoMsg"), `Không tải được dữ liệu: ${err.message}`, "error"); }
  let tab = "video";
  try { tab = localStorage.getItem("fw.tab") || "video"; } catch { /* bo qua */ }
  const fromHash = location.hash.slice(1);
  if (["video", "live", "history", "record"].includes(fromHash)) tab = fromHash;
  showTab(tab);
  await poll();
  setInterval(poll, 1000);
  setInterval(() => { if (!$("view-record").hidden) pollRecord(); }, 1000);
})();
