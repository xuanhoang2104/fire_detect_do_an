# Spec — Làm lại giao diện FireWatch (React + Tailwind) và chuẩn hóa cảnh báo

- **Ngày:** 11/11/2026
- **Nhánh:** `feature/ui-redesign` (tách từ `Hoang`)
- **Trạng thái:** đã duyệt (11/11/2026)
- **Phạm vi:** viết lại toàn bộ frontend (4 tab + tính năng mới), sửa lỗi logic cảnh báo ở backend
  `FIRE_SMOKE_DETECT`. **Không** sửa `firesmoke_deploy/` (gói v2 của nhóm).

---

## 1. Hiện trạng (đã kiểm chứng bằng sub-agent + đọc code)

| Hạng mục | Hiện tại |
|---|---|
| Stack | HTML/CSS/JS thuần, không build, không thư viện/CDN — `src/firesmoke/server/static/{index.html,app.css,app.js}` (880 dòng) |
| Server | FastAPI + uvicorn, `api.py:129` mount `/static`, `api.py:173` trả `index.html` ở `/`; chạy `scripts/run_app.py` → `127.0.0.1:8000` |
| Cập nhật | `GET /api/status` mỗi 1 s (setInterval, không chặn chồng lệnh, lỗi bị nuốt); video MJPEG `<img>` |
| Màn hình | 4 tab: Kiểm thử video · Giám sát trực tiếp · Lịch sử · Quay video |
| Test UI | Không có (chỉ test `/` trả 200) |

Lỗi cảnh báo và màu: xem §6 và §7.

## 2. Quyết định đã chốt với người dùng

| Câu hỏi | Chốt |
|---|---|
| Stack | **React + TypeScript + Tailwind CSS v4**, build bằng **Vite** |
| Bản build | **Commit** `dist` vào git → máy demo không cần Node, `1_MO_APP.bat` chạy như cũ |
| Phạm vi | **Đủ 4 tab + tính năng mới** (§5) |
| Bố cục | **Sidebar trái** + nội dung; điện thoại → thanh điều hướng dưới |
| Theme | **Sáng + tối**, mặc định theo hệ thống, có nút chuyển |
| Màu chủ đạo | **#94C7DC** |
| Lỗi cảnh báo backend | **Sửa trong nhánh này, TDD** |
| Skill thiết kế | **hallmark** (hướng/app-screen/data-viz) + **impeccable** (Operate mode: critique/audit/polish) — cài không hook |
| Kiểm thử trình duyệt | **Playwright MCP** |

## 3. Kiến trúc

```
FIRE_SMOKE_DETECT/
  web/ui/                      # MỚI — mã nguồn React (Vite + TS + Tailwind v4)
    src/
      api/        client.ts (fetch + lỗi FastAPI), types.ts (khớp hợp đồng §4)
      hooks/      usePoll (chống chồng lệnh, đếm lỗi, phát hiện stale), useTheme, useAlarm
      alert/      levels.ts (bảng mức → nhãn/màu/icon — NGUỒN DUY NHẤT), AlertBanner, LevelPill
      components/ Shell (Sidebar/BottomNav/StatusBar), Viewer (MJPEG + onerror), Readout, Skeleton, EmptyState, ...
      views/      Live, VideoTest, History, Record
    index.html, vite.config.ts, package.json (version ghim chính xác)
  src/firesmoke/server/static/
    app/                       # MỚI — bản build (commit vào git)
    legacy/                    # index.html/app.css/app.js cũ chuyển vào đây
```

- `api.py`: `/` trả `static/app/index.html`; mount `/app` (bundle Vite, `base: "/app/"`); giữ `/static` cho bản cũ
  và phục vụ bản cũ ở `/legacy`. Nếu thiếu bản build → `/` rơi về bản legacy (không chết app).
- **Offline:** font tự host (`@fontsource`), icon `lucide-react` — tất cả nằm trong bundle; không CDN.
- Không thêm thư viện quản lý state/router: 4 view + hash URL (`#live` ...), hook tự viết. Giữ nhỏ.
- **Hợp đồng API không đổi** (§4) → test backend hiện có giữ nguyên. Thêm trường mới chỉ khi §6 cần.

## 4. Hợp đồng API UI dùng (giữ nguyên)

`GET /api/models`, `/api/videos`, `/api/camera`, `/api/status`, `/api/runs?limit=`, `/api/runs/{id}`,
`/api/record?folder=`, `/api/files/{rel}`, `/api/stream.mjpg?run=`, `/api/record/stream.mjpg`;
`POST /api/camera/test`, `/api/camera/discover`, `/api/runs`, `/api/runs/{id}/{stop,camera,ack,open}`,
`/api/record/{start,stop}`. Chi tiết payload: `api.py` + `worker.py:298-324` (`/api/status`).
Kiểu TS trong `web/ui/src/api/types.ts` phải phản ánh đúng các payload này.

## 5. Thiết kế giao diện

### 5.1 Hệ màu (design tokens, khai báo ở `:root` / theme Tailwind)

**Thương hiệu — chỉ dùng cho giao diện chung, không bao giờ cho mức cảnh báo:**

| Token | Sáng | Tối | Dùng cho |
|---|---|---|---|
| `brand` | #94C7DC | #94C7DC | nền nút chính, mục đang chọn, logo, favicon |
| `brand-ink` | #1A1D21 | #0F1A24 | chữ trên nền `brand` (9.2:1) |
| `brand-strong` | #2F6F8A | #94C7DC | chữ/link/focus ring trên nền trung tính |
| `brand-soft` | #E8F3F8 | #16262E | nền mục được chọn, hover |

Nền/chữ trung tính: ánh xanh nhẹ theo `brand` (không xám thuần). Màu brand chiếm ít diện tích (điểm nhấn).

**Mức cảnh báo — bảng duy nhất trong `alert/levels.ts`:**

| Mức | Sáng (mạnh / nền nhạt / chữ) | Tối | Icon | Ngoài màu |
|---|---|---|---|---|
| An toàn | #0F766E / #E6F4EC / #0F766E | #4CC38A | `ShieldCheck` | — |
| Nghi ngờ | #F2A900 / #FFF4D6 / chữ #8A5A00 | #F5B83D | `TriangleAlert` | viền 1px đậm |
| Nguy hiểm | **khối đặc #B42318, chữ trắng** / #FDE7E5 | #FF6B5E | `Flame` | âm báo, nháy tiêu đề tab + favicon, `role="alert"` |
| Chưa kết luận | xám #5D6570 | #9AA3AD | `Loader` | chữ thống nhất "Chưa kết luận" (UI = Telegram) |
| Mất camera / offline / dữ liệu cũ | xám #5D6570, **viền nét đứt** | #9AA3AD | `CameraOff` / `WifiOff` | luôn kèm mức Nguy hiểm đang chốt nếu có |
| Lỗi hệ thống | chữ ink trên nền trung tính + icon `OctagonX` | — | | **không** dùng đỏ Nguy hiểm |

- Mọi chữ thường đạt **≥ 4.5:1**, chữ lớn ≥ 3:1, ở cả 2 theme (kiểm bằng script ở P8).
- Trạng thái không phải mức (Đang chạy, Đang quay, Đã xác nhận...) dùng màu trung tính/brand, không mượn màu mức.
- Box trên video (worker): lửa giữ đỏ, **khói đổi #28AAE6 → xám sáng #E0E0E0** (tránh trùng brand); dải
  mức trên khung: chữ đen trên nền vàng/xanh.

### 5.2 Chữ, khoảng cách, chuyển động

- 1 họ sans tự host: **Inter** (`@fontsource-variable/inter`, có subset tiếng Việt) + mono cho số liệu kỹ thuật; số dùng
  `tabular-nums`. Thang cỡ cố định tỉ lệ ~1.2, body 14–16px.
- Nhãn sentence case (không chữ hoa giãn cách — theo hallmark).
- Chuyển động chỉ để báo trạng thái, 120–250 ms, chỉ `transform`/`opacity`; tôn trọng `prefers-reduced-motion`.

### 5.3 Khung app

- **Sidebar trái** (thu gọn được): logo, 4 mục, nút theme; **thanh trạng thái** trên cùng: mức hiện tại
  của phiên đang chạy (thấy từ mọi tab), kết nối server, Telegram.
- Điện thoại (< 768px): sidebar → thanh dưới; **video lên trước form**.
- Mỗi vùng dữ liệu đủ 4 trạng thái: đang tải (skeleton) · rỗng · lỗi · có dữ liệu.

### 5.4 Từng tab (chức năng giữ nguyên, thêm mục ★)

- **Giám sát trực tiếp:** banner mức lớn; viewer có overlay giờ/IP/trạng thái; ★ nút ack nổi bật khi
  chốt; ★ "Nguy hiểm (đã chốt) · Mất camera" hiện cùng lúc; dò camera bằng danh sách inline (bỏ `alert()`).
- **Kiểm thử video:** chọn video hoặc nhập đường dẫn (★ hiện rõ nguồn đang dùng); ★ biểu đồ theo phút có trục
  (SVG tự vẽ, không thư viện chart); lưới ảnh sự kiện.
- **Lịch sử:** ★ sắp xếp, lọc theo mức/loại, tự làm mới khi có phiên đang chạy.
- **Quay video:** như cũ, giao diện mới.

### 5.5 Tính năng mới (★)

1. Âm báo Nguy hiểm lặp đến khi ack (Web Audio, tắt được; trình duyệt chặn autoplay → nút "Bật âm báo").
2. `document.title` + favicon đổi theo mức.
3. Banner **mất kết nối** khi `/api/status` lỗi liên tiếp; nhãn **dữ liệu cũ** khi `heartbeat` quá 3 s.
4. Thay `confirm()`/`alert()` bằng hộp thoại/inline trong app.
5. Nút chuyển sáng/tối (lưu `localStorage`, bọc try/catch).

### 5.6 Hướng hình thức v2 — "sáng, đậm chất thương hiệu" (12/11/2026)

Người dùng thấy bản đầu nhìn giống UI cũ (bố cục, nền xám-trắng, màu brand gần như không thấy). Chốt lại
lớp hình thức (logic, API, màu/nhãn mức cảnh báo **giữ nguyên**):

- **Sidebar tô đặc `#94C7DC`**, chữ/icon `#1A1D21`; mục đang chọn = viên trắng bo tròn; logo biểu tượng trắng.
  Theme tối: sidebar xanh thép `#1F4252` (người dùng chốt sau bản thử; `#16262E` quá gần nền), mục chọn = viên `#94C7DC`.
- Nút Bắt đầu/Dừng nằm trong **thanh chân riêng** ghim đáy thẻ cấu hình (đường kẻ + vệt mờ ngắn); trên điện thoại banner
  mức đứng trước 4 thẻ chỉ số, máy tính thì thẻ chỉ số trước.
- Nền nội dung trắng ánh xanh (`#F4F9FB`); thẻ trắng bo 16px, bóng mềm, không viền (bóng **hoặc** viền).
- Header mỗi trang: tiêu đề 28px + dòng mô tả; thanh trạng thái gộp vào header.
- Hàng **4 thẻ chỉ số lớn** (FPS, % YOLO, độ trễ, sự kiện) ở tab Giám sát và Kiểm thử; số ~32px `tabular-nums`.
- Khung video bo góc lớn, nhãn phủ trên hình; nút chính nền brand, cao hơn, **ghim đáy cột cấu hình** (luôn thấy).
- Chữ thường 15–16px, tiêu đề mục 18–20px (hợp máy chiếu).
- **Lệch có chủ đích** khỏi khuyến nghị impeccable/hallmark "màu nhấn < 5% màn hình" — theo yêu cầu người dùng.
  Brand vẫn **không** dùng cho mức cảnh báo; mọi cặp chữ/nền vẫn ≥ 4.5:1.
- Cách làm: thử trên khung app + tab Giám sát → người dùng duyệt ảnh → áp cho 3 tab còn lại.

## 6. Sửa lỗi cảnh báo backend (TDD — test tái hiện trước, rồi sửa)

| # | Lỗi | Vị trí | Hướng sửa |
|---|---|---|---|
| B1 | Nghi ngờ kẹt vĩnh viễn: `_last_seen` cập nhật cả khi Tier 2 kết luận SAFE | `decision/latch.py:45-56` | chỉ làm mới thời gian giữ khi `observed ≥ SUSPICIOUS` |
| B2 | V2: `latched=False` khi đang Nguy hiểm → nút ack bị ẩn | `decision/v2_remote.py:~216` | hành vi có chủ đích (có test khẳng định) → **sửa ở UI**: nút ack hiện khi `level === "danger" \|\| latched` |
| B3 | V2: khung đầu sinh event "safe" thừa | `decision/v2_remote.py` (`_prev=None`) | không coi lần đầu SAFE là thay đổi |
| B4 | Ack và stop ghi đè cùng `control.json` → mất lệnh | `server/api.py`, `app/worker.py`, telegram | hàng đợi lệnh (ghi thêm, không đè) hoặc file theo lệnh |
| B5 | Không phát hiện worker treo / dữ liệu cũ | `worker.py` (`heartbeat`), `api.py:140` | `/api/status` thêm cờ `stale` (heartbeat > 3 s) |
| B6 | `notify_video_tests: true` trái comment | `configs/alert.yaml:69` | **giữ `true`** (người dùng chốt: gửi để demo), chỉ sửa comment cho khớp |
| B7 | Chữ không thống nhất "Đang khởi động" / "chưa kết luận" | `app.js:7` | Telegram đã dùng "chưa kết luận" → chỉ UI mới dùng "Chưa kết luận" |
| B8 | Box khói trùng màu brand | `worker.py:41` | đổi sang #E0E0E0 |

Ghi nhận, **không sửa** trong nhánh này (báo người dùng): `alert/manager.py` chỉ là khung
`NotImplementedError` → `notification_rules` trong `alert.yaml` không có tác dụng; Telegram không báo khi
Nghi ngờ hạ về An toàn.

## 7. Kiểm chứng

- **Backend:** toàn bộ `pytest` pass (trước tiên điều tra vì sao pytest treo — P0).
- **Frontend:** `vitest` cho `levels.ts`, `usePoll` (stale/offline), client API; `tsc --noEmit`; `eslint`.
- **Trình duyệt (Playwright MCP):** chạy app thật; giả lập `/api/status` cho từng trạng thái (safe,
  suspicious, danger, danger+latched, danger+camera_lost, chưa kết luận, offline, stale, error) → chụp ở
  390 / 768 / 1280 / 1920 px × sáng/tối; kiểm thao tác ack, chuyển tab, theme, âm báo.
- **Thiết kế:** `impeccable audit` + `critique`, `hallmark` sloplint (scope app); script tương phản WCAG cho mọi cặp màu.
- **Hồi quy:** `/legacy` vẫn chạy; `1_MO_APP.bat` mở được UI mới không cần Node.

## 8. Roadmap

| Pha | Nội dung | Kết thúc khi |
|---|---|---|
| P0 | Điều tra pytest treo; dựng `web/ui` (Vite/React/TS/Tailwind/ESLint/Vitest); `api.py` phục vụ bản build + `/legacy` | pytest có số pass/fail thật; trang "hello" build xong được FastAPI phục vụ |
| P1 | Design tokens 2 theme, `levels.ts`, font/icon, DESIGN.md (impeccable) | test `levels.ts` pass; script tương phản đạt |
| P2 | Khung app: sidebar/bottom nav, thanh trạng thái, `usePoll`, banner mất kết nối, âm báo, title/favicon | Playwright: chuyển tab, theme, offline banner |
| P3 | Tab Giám sát trực tiếp | đủ chức năng như bản cũ + ★ |
| P4 | Tab Kiểm thử video + kết quả + biểu đồ | như trên |
| P5 | Tab Lịch sử | như trên |
| P6 | Tab Quay video | như trên |
| P7 | Sửa B1–B8 (TDD) + UI dùng cờ `stale` | test tái hiện fail → pass; toàn bộ pytest pass |
| P8 | QA: Playwright ma trận trạng thái × kích thước × theme; impeccable/hallmark audit; sửa phát hiện | ảnh chụp + báo cáo audit không còn P0/P1 |
| P9 | Code review độc lập, build `dist` cuối, cập nhật docs/README, dọn dẹp | review sạch, `git status` sạch |

## 9. Rủi ro

- Tailwind/Vite cần Node khi phát triển (máy hiện có Node 24); máy demo dùng bản build đã commit.
- Bundle lớn hơn bản cũ (~vài trăm KB) — chấp nhận được trong LAN.
- B4 đụng giao thức worker ↔ app ↔ Telegram — làm cẩn thận, có test đồng thời.
- Font tiếng Việt: chọn font có đủ dấu, kiểm trên ảnh chụp.
