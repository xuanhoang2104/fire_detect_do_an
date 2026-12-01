# Spec — FireWatch: các phần mới cho giao diện (Tổng quan, trực quan hoá thời gian thực, báo động, trình chiếu, Mô hình)

- **Ngày:** 12/11/2026
- **Nhánh:** `feature/ui-redesign` (tiếp sau spec `2026-11-11-ui-redesign-design.md`, hình thức v2 §5.6)
- **Trạng thái:** đã duyệt thiết kế trong chat (12/11/2026)
- **Vùng code:** Chat B (`app/`, `server/`, `web/ui/`) theo `docs/CONTRACT.md`. **Không** đụng `decision/`,
  `cascade/`, Tier 2, `firesmoke_deploy/`.

## 1. Lý do

Người dùng thấy UI v2 vẫn "sơ sài, chưa bắt mắt": các màn chỉ có form + video + vài con số, không có gì kể chuyện bằng
hình. Bổ sung các phần trực quan dùng **dữ liệu thật** (không bịa số), phục vụ cả vận hành lẫn buổi bảo vệ đồ án.

## 2. Quyết định đã chốt

| Câu hỏi | Chốt |
|---|---|
| Phần làm | Tổng quan · dải mức 10 phút + biểu đồ lửa/khói trực tiếp · sơ đồ tầng xử lý · báo động toàn màn hình · chế độ trình chiếu · trang Mô hình |
| Trang mở đầu | **Tổng quan** (`#/overview`) |
| Báo động | Hiện ở **mọi tab**, thu nhỏ được, hiện lại ở mỗi lần Nguy hiểm mới |
| Dữ liệu 10 phút | **Trình duyệt tự gom** từ `/api/status` (mất khi tải lại trang); 24 giờ lấy từ CSDL |
| Trình chiếu | Nút ở tab Giám sát + link `#/tv`; Esc để thoát |

## 3. Backend (bổ sung, không đổi trường cũ — TDD)

### 3.1 `/api/status` thêm `frame`
Trong `app/worker.py` (`_Recorder.write_status`), thêm khối mô tả **khung xử lý gần nhất** (lấy từ `CascadeResult`
của lần `on_frame` cuối):

```json
"frame": {"gate": true, "n_det": 2, "tier0_ms": 1.2, "tier1_ms": 17.8, "tier2_ms": 0.6}
```
- `null` khi chưa xử lý khung nào. Số làm tròn 1 chữ số. Không đổi các trường đang có.

### 3.2 `GET /api/events?since=<epoch giây>&limit=<n>`
- `store.list_recent_events(since: float, limit: int)` — sự kiện của **mọi** lần chạy có `ts >= since`, mới nhất trước,
  kèm `run_kind`, `run_source` (đã ẩn mật khẩu như `run.source`), `rel_dir` (giống `GET /api/runs/{id}`).
- `limit` mặc định 200, tối đa 1000 (422 nếu ngoài khoảng); `since` mặc định = bây giờ − 24 h.
- Trả `{"events": [...]}`. Đường dẫn ảnh dùng như cũ: `/api/files/{rel_dir}/{snapshot_path}`.

## 4. Frontend

### 4.1 `useStatusHistory` (App)
Bộ đệm vòng 600 mẫu (~10 phút ở 1 Hz) gom từ lần poll `/api/status` hiện có (không thêm request):
`{t, runId, level, observed, fire, smoke, gate, n_det, tier0_ms, tier1_ms, tier2_ms}`. Xoá khi `run_id` đổi. Bỏ qua mẫu
khi offline/stale (không vẽ dữ liệu cũ như mới). Truyền xuống view qua props.

### 4.2 Tổng quan (`#/overview`, mặc định)
- **Thẻ trạng thái lớn:** mức hiện tại (dùng `displayLevels`, giữ quy tắc Nguy hiểm không bị che) hoặc "Không có phiên
  nào đang chạy"; "Lần cảnh báo gần nhất: N phút trước" (từ `/api/events`).
- **Ảnh camera thu nhỏ** (Viewer) khi có phiên giám sát; nếu không → EmptyState + nút "Bắt đầu giám sát".
- **4 thẻ "24 giờ qua":** số phiên (từ `/api/runs`, lọc `started_at` 24 h), số sự kiện Nghi ngờ, số sự kiện Nguy hiểm,
  thời điểm cảnh báo gần nhất.
- **Dải 24 giờ** (SVG tự vẽ): trục giờ, mỗi sự kiện là một chấm/khối màu theo mức; có bảng `sr-only`.
- **Sự kiện mới nhất:** 6 ảnh (EventGrid). Làm mới 30 s/lần và khi một phiên kết thúc.

### 4.3 Tab Giám sát (và Kiểm thử video khi đang chạy)
- **`LevelTimeline`:** thanh ngang 10 phút, mỗi mẫu một ô màu theo mức (An toàn/Nghi ngờ/Nguy hiểm/Chưa kết luận),
  nhãn trục "−10 phút … bây giờ"; tooltip + bảng `sr-only` tóm tắt các đoạn.
- **`RatioChart`:** 2 đường `fire`/`smoke` (0–100%), 1 trục y, lưới 1px, không gradient; chú giải bằng chữ.
- **`PipelineDiagram`:** Camera → Tier 0 → YOLO → Tier 2 → Quyết định. Tầng hoạt động ở khung gần nhất sáng lên
  (Tier 0 luôn; YOLO khi `gate`; Tier 2 khi có `tier2_ms > 0`), kèm ms và số box; dưới sơ đồ: "% khung chạy YOLO"
  (`yolo_ratio`). Node Quyết định hiện `LevelPill` (màu mức). Chuyển trạng thái 150–200 ms, tắt khi reduced-motion.

### 4.4 Báo động toàn màn hình (`AlarmOverlay`, App)
- Mở khi phiên **đang chạy** chuyển **vào** Nguy hiểm (mỗi "đợt" = lần chuyển từ không-Nguy-hiểm sang Nguy hiểm).
- Nội dung: khung hình hiện tại (MJPEG), mức + lý do (`message` trước, rồi ghi chú chốt/`reason` — giống AlertBanner),
  nút "Đã kiểm tra — an toàn" (ack) và "Thu nhỏ". `<dialog>` modal, focus vào nút ack, Esc = Thu nhỏ.
- **Viền đỏ** quanh viewport suốt thời gian còn Nguy hiểm (kể cả khi đã thu nhỏ); nhấp nháy chậm, **đứng yên** khi
  `prefers-reduced-motion`. Không che thao tác (pointer-events: none).
- Không mở cho phiên đã kết thúc (giữ quy tắc active-run gating hiện có).

### 4.5 Trình chiếu (`#/tv`)
- Layout riêng không sidebar: video lớn, nhãn mức chữ rất to (icon + chữ), đồng hồ, IP camera, lý do.
- Nút "Trình chiếu" ở tab Giám sát: điều hướng `#/tv` + `requestFullscreen()` (nếu trình duyệt cho phép).
  Esc hoặc nút "Thoát" → về `#/live`. Không có phiên → thông báo + nút quay lại.
- Âm báo, viền đỏ, báo động vẫn hoạt động ở chế độ này.

### 4.6 Mô hình (`#/models`)
- Mỗi model một thẻ: tên, dung lượng, nhãn "Đề xuất", thanh ngang recall lửa/khói theo từng tập (màu, xám, hồng ngoại —
  theo `metrics` thật; thiếu thì "–"), lý do đề xuất (`reason`). Màu thanh: trung tính (không dùng màu mức).

### 4.7 Điều hướng
- Sidebar 6 mục: Tổng quan, Giám sát trực tiếp, Kiểm thử video, Lịch sử, Mô hình, Quay video.
- Điện thoại: thanh dưới 4 mục (Tổng quan, Giám sát, Kiểm thử, Lịch sử) + "Thêm" mở danh sách (Mô hình, Quay video).
- `#/` hoặc hash lạ → `#/overview`; tab đã nhớ (`fw.tab`) vẫn ưu tiên.

## 5. Ràng buộc chung
- Brand `#94C7DC` không dùng cho mức cảnh báo; mọi cặp chữ/nền ≥ 4.5:1 (thêm vào `contrast.test.ts`).
- Không bịa số: thiếu dữ liệu → "–" hoặc trạng thái rỗng. Biểu đồ SVG tự vẽ, không thêm thư viện chart.
- Không CDN; chuyển động chỉ báo trạng thái; tôn trọng reduced-motion; không cuộn ngang ở 390px.
- Bản build commit vào `static/app`.

## 6. Kiểm chứng
- pytest: test cho `frame` trong status và `/api/events` (khoảng thời gian, limit, ẩn mật khẩu, rel_dir).
- vitest: `useStatusHistory` (vòng 600, xoá khi đổi run, bỏ mẫu offline/stale), biến đổi dữ liệu cho dải/biểu đồ/24 h,
  `AlarmOverlay` (mở theo đợt, thu nhỏ, mở lại đợt mới, không mở cho phiên đã kết thúc), điều hướng mặc định.
- Playwright (mock): mọi phần mới × {1440, 390} × {sáng, tối}; kịch bản danger → overlay; `#/tv`.
- Review từng task + review toàn nhánh.

## 7. Thứ tự
1. Backend `frame` + `/api/events` · 2. `useStatusHistory` + mock fixtures · 3. Điều hướng 6 mục + Tổng quan ·
4. Dải 10 phút + biểu đồ + sơ đồ tầng · 5. Báo động + trình chiếu · 6. Mô hình · 7. QA + review.
