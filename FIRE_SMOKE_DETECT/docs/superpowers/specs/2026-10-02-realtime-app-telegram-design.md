# Spec — App báo cháy: kiểm thử video, giám sát trực tiếp, Telegram (Bước 9)

- **Ngày:** 02/10/2026 · **Bản 2** (thay bản 1 cùng ngày: dashboard chỉ đọc → app điều khiển)
- **Trạng thái:** đã duyệt
- **Phạm vi:** ghép hệ thống chạy thật (camera/video → Tier 0 → Tier 1 → bộ quyết định 3 mức) + giao diện
  web trong wifi nhà + lưu kết quả. Telegram là **phần 4**, làm sau khi app chạy ổn. Tier 2 **chưa có** →
  bộ quyết định tạm, thay bằng Tier 2 sau mà không sửa app.

---

## 1. Quyết định đã chốt với người dùng

| Câu hỏi | Chốt |
|---|---|
| Loại app | **Web app** mở bằng trình duyệt (`http://localhost:8000`, hoặc điện thoại cùng wifi) |
| Chức năng | **Kiểm thử video** (chọn từ danh sách / dán đường dẫn hoặc link RTSP) và **giám sát trực tiếp** camera |
| Model | **Chọn được**, app **đề xuất model tốt nhất** hiện có (chưa train với video mới theo `docs/13`) |
| Camera | **Nhập IP** trong app + nút **Tự dò camera**; mất camera giữa chừng thì tự dò lại |
| Lưu kết quả | **`runs/detect/app/`** (video vẽ box, ảnh sự kiện) + **SQLite** |
| Giao diện | Hiện đại, gọn, không màu mè; màu chỉ dùng cho trạng thái |
| Thứ tự | App (phần 1–3) trước → **Telegram (phần 4)** → Tier 2 cắm sau |
| Truy cập | Chỉ trong wifi nhà |
| Kênh cảnh báo | Telegram thay Zalo OA (Zalo cần xác thực doanh nghiệp, chờ duyệt) — Zalo là hướng mở rộng |

## 2. Tiêu chí thành công

| # | Tiêu chí | Phần |
|---|---|---|
| A1 | Kiểm thử video trong app: chọn video + model → chạy → thấy tiến độ + khung hình xem trước → kết quả lưu ở `runs/detect/app/<lần chạy>/` và SQLite | 1–2 |
| A2 | Video cháy bếp `experiment6_cat_vung1.mp4` cho ít nhất 1 sự kiện ≥ **Nghi ngờ** trong phút 2–7 (có lửa) | 1 |
| A3 | Danh sách model hiện số đo của từng model; model đề xuất được chọn sẵn kèm lý do | 2 |
| A4 | Giám sát trực tiếp: nhập IP đúng → có hình; IP sai → báo lỗi + gợi ý IP dò được; nút **Tự dò** tìm ra camera thật | 3 |
| A5 | Tắt/khởi động lại web app khi đang giám sát → **tiến trình giám sát vẫn chạy** | 3 |
| A6 | Ghi **tỉ lệ khung chạy YOLO** và **độ trễ xử lý** mỗi lần chạy | 1 |
| A7 | (Phần 4) Telegram: ảnh khi Nghi ngờ; Nguy hiểm nhắc lại tới khi bấm "Đã xem"; báo "MẤT CAMERA" ≤ 2 phút | 4 |
| A8 | Thay model = chọn trong app / sửa model đề xuất; thay bộ quyết định = sửa 1 dòng config | 1–2 |

⚠️ Với bộ quyết định tạm, **đèn LED đỏ, nắng qua rèm, nhang vẫn gây Nghi ngờ** (YOLO báo nhầm 42–88%
khung — `docs/04`). Đó là việc của Tier 2, không phải lỗi app.

## 3. Kiến trúc

```
Trình duyệt ──HTTP──► run_app.py (FastAPI)            ┌── tiến trình xử lý (worker) ──────────────┐
  · tab Kiểm thử video                                 │ nguồn: file video | RTSP camera            │
  · tab Giám sát trực tiếp      ──khởi động──────────► │ Tier 0 (mọi khung) → Tier 1 (khi Tier 0 báo)│
  · tab Lịch sử                                        │ → Decider (simple | tier2) → 3 mức          │
          ▲                                            │ → vẽ box, ghi video, ảnh sự kiện            │
          └── đọc: SQLite, latest.jpg, status.json ◄── │ → SQLite + latest.jpg + status.json         │
               ghi: control.json (dừng, đổi IP) ─────► │ (phần 4: Telegram, còi dry_run)             │
                                                       └────────────────────────────────────────────┘
```

- **Worker là tiến trình riêng**, khởi động tách rời khỏi web app → web app lỗi/khởi động lại thì giám sát
  vẫn chạy (A5). Web app khi khởi động đọc lại lần chạy đang dở từ SQLite + `status.json`.
- **Mỗi lúc chỉ 1 worker** (GPU/RAM có hạn; máy từng hết RAM). Nút Chạy bị khoá khi đang có việc.
- Xử lý **20 khung/giây** (bổ sung 02/10; trước là 10) — video kết quả mượt hơn; Tier 2 đo nhấp nháy tới 10 Hz.
- Liên lạc qua file trong `runs/detect/app/_live/`: worker ghi `latest.jpg` (20 lần/giây, ghi đè nguyên tử; trình duyệt nhận qua luồng MJPEG `/api/stream.mjpg`)
  và `status.json`; web app ghi `control.json` (dừng / đổi IP camera).

## 4. Thành phần

| File | Việc |
|---|---|
| `detection/yolo_detector.py` | Lấp khung: nạp model, `detect()` → `Detection(cls_name, confidence, bbox_xyxy)`, `area_ratio`, `detect_best` |
| `decision/base.py` *(mới)* | `Level` (SAFE/SUSPICIOUS/DANGER), `Decision`, giao diện `Decider.update(t, detections) -> Decision` |
| `decision/simple.py` *(mới)* | Bộ quyết định tạm (mục 4.1) |
| `cascade/pipeline.py` | Lấp khung: Tier 0 mọi khung → Tier 1 khi Tier 0 kích hoạt → Decider; đo thời gian từng tầng; `get_stats()` (tỉ lệ khung chạy YOLO = bằng chứng lợi ích cascade) |
| `camera/discovery.py` *(mới)* | Lõi dò camera (chuyển từ `scripts/find_camera.py`) + **xác minh bằng cách mở RTSP với mật khẩu đã lưu** + ghép URL từ IP |
| `app/store.py` *(mới)* | SQLite: bảng `runs`, `events`, `minute_stats` |
| `app/catalog.py` *(mới)* | Liệt kê model (+ số đo từ `runs/eval/summary.json`, model đề xuất) và video có trong dự án |
| `app/worker.py` *(mới)* | Vòng xử lý của 1 lần chạy (video hoặc trực tiếp) |
| `server/api.py` + `server/static/` | Lấp khung: FastAPI + trang HTML/CSS/JS thuần |
| `scripts/run_app.py` *(mới)*, `scripts/run_pipeline.py` | Mở app; chạy worker từ dòng lệnh (`--video` / `--camera-ip`) |
| `configs/app.yaml` *(mới)* | Model đề xuất + lý do, thư mục kết quả, cổng web |
| `alert/*` | Phần 4 (Telegram); `zalo_client.py` giữ khung làm hướng mở rộng |

### 4.1 Bộ quyết định tạm (`decision.backend: simple`)

Cửa sổ trượt `window_sec = 4` s (đã có trong `cascade.yaml`), cần tối thiểu `min_samples` khung:

| Mức | Điều kiện |
|---|---|
| **Nghi ngờ** | Khung có box lửa **hoặc** khói ≥ 30% số khung trong cửa sổ |
| **Nguy hiểm** | Khung có box lửa ≥ 60%, **liên tục ≥ 2 cửa sổ** (8 s) |
| Hạ mức | Chỉ khi điều kiện mức hiện tại sai **liên tục ≥ 2 cửa sổ** (tránh mức nhảy qua lại) |

**Chốt báo động (bổ sung 02/10, người dùng duyệt):** `decision/latch.py` bọc ngoài mọi bộ quyết định
(kể cả Tier 2). **Nguy hiểm được chốt** đến khi người dùng bấm "Đã kiểm tra — an toàn" (lệnh `ack`); sau
khi bấm mà vẫn thấy lửa thì báo lại ngay. Lý do: không thấy lửa ≠ hết cháy (khói che camera, lửa ra ngoài
khung hình, camera chuyển hồng ngoại, mất hình do cháy). **Nghi ngờ không chốt** (tránh kẹt báo nhầm LED/nắng
khi chưa có Tier 2) nhưng chỉ hạ sau 60 s không thấy box nào. Mất camera không xoá chốt.

Cộng dồn theo thời gian vì box lửa/khói lúc có lúc mất (video cháy bếp: 29% khung có lửa dù cháy lớn).
Khung Tier 0 không kích hoạt được tính là "không thấy gì". Mọi ngưỡng nằm trong config.

## 5. Giao diện

| Tab | Nội dung |
|---|---|
| **Kiểm thử video** | Chọn video (danh sách tự quét `DATA/positives`, `DATA/hard_negatives`, video ở thư mục gốc) **hoặc** dán đường dẫn / link RTSP; chọn model (đề xuất chọn sẵn, hiện số đo); ngưỡng tin cậy; nút Chạy/Dừng; thanh tiến độ; khung hình xem trước có box; kết quả: mốc phát hiện đầu tiên, % khung lửa/khói theo phút, danh sách sự kiện có ảnh |
| **Giám sát trực tiếp** | Ô IP (điền sẵn IP đã lưu), nút **Kết nối thử** và **Tự dò camera** (hiện các camera tìm thấy, đã xác minh); chọn model; Bắt đầu/Dừng; video trực tiếp; **mức hiện tại**; fps; tỉ lệ khung chạy YOLO; đổi IP khi đang chạy |
| **Lịch sử** | Các lần chạy (SQLite): thời gian, nguồn, model, số sự kiện, mức cao nhất; mở chi tiết; nút mở video kết quả trên máy chủ |

Phong cách: nền trung tính, chữ rõ, bố cục lưới; màu **chỉ cho trạng thái** (An toàn xanh lá, Nghi ngờ
vàng, Nguy hiểm đỏ); hỗ trợ giao diện sáng/tối theo hệ thống; dùng được trên điện thoại.

## 6. Lưu kết quả

- Mỗi lần chạy: `runs/detect/app/<YYYYmmdd_HHMMSS>_<nguồn>/` gồm `annotated.mp4` (video vẽ box, 10 fps),
  `events/*.jpg` (ảnh lúc mức tăng), `summary.json`.
- SQLite `runs/detect/app/firewatch.db`:
  - `runs`: loại (video/live), nguồn, model, bộ quyết định, ngưỡng, giờ bắt đầu/kết thúc, trạng thái, thư
    mục kết quả, số khung, số khung chạy YOLO, fps, độ trễ xử lý trung bình, tóm tắt.
  - `events`: lần chạy, thời điểm (giây trong video / giờ thật), mức, tỉ lệ khung lửa/khói, conf cao nhất,
    ảnh, độ trễ, (phần 4) trạng thái gửi Telegram, đã xem.
  - `minute_stats`: theo phút — số khung, khung có lửa, khung có khói.
- **Mật khẩu camera không bao giờ ghi vào SQLite / log** (nguồn RTSP lưu dạng đã che mật khẩu).

## 7. Camera: nhập IP và tự dò

- Ô IP: kiểm định dạng IPv4 → mở thử RTSP (URL ghép từ `camera.local.yaml`, chỉ thay IP) → được thì lưu IP
  mới vào `camera.local.yaml` (giữ nguyên mật khẩu).
- **Tự dò**: quét dải /24 hiện tại theo cổng 554/8000/9010 (như `find_camera.py`) → **chỉ chấp nhận thiết bị
  mở được RTSP bằng mật khẩu đã lưu** (không nhầm sang camera/đầu ghi khác).
- Đang giám sát mà mất hình > `stale_frame_timeout_sec` và kết nối lại cùng IP thất bại → worker tự dò lại;
  thấy IP mới thì kết nối và ghi sự kiện "camera đổi IP"; không thấy thì trạng thái **MẤT CAMERA** (đỏ) và
  thử lại mỗi 60 s. (Phần 4: báo qua Telegram.)
- **Chỉ nhập IP, không nhập mật khẩu** trong app — mật khẩu chỉ nằm trong `camera.local.yaml`.

## 8. Model đề xuất

App quét `runs/detect/*/weights/best.pt`, lấy số đo từ `runs/eval/summary.json` (recall lửa ảnh màu / hồng
ngoại). `configs/app.yaml` chỉ định model đề xuất + lý do:
**`yolov8n_640_ep50_aug-default-2`** — tốt nhất về lửa trên ảnh hồng ngoại thật (0,159) và video lạ (cháy bếp
29% khung), quyết định ngày 02/10 (`docs/04`, Nhận định 13–15). Khi có model mới thắng: đổi 1 dòng.

## 9. Phần 4 — Telegram (sau khi app ổn)

Giữ nguyên thiết kế bản 1: Nghi ngờ → ảnh có box (cooldown 120 s); Nguy hiểm → ảnh, nhắc lại mỗi 30 s tới khi
bấm "Đã xem"; lệnh `/status`, `/anh`, `/tamtat <phút>` (không bao giờ chặn Nguy hiểm), `/bat`, `/camera <IP>`;
chỉ nhận lệnh từ `chat_id` đã cấu hình; token trong `.env`; lỗi mạng thử lại 2/5/15 s. Người dùng tạo bot qua
@BotFather khi bắt đầu phần 4.

## 10. Kiểm thử

| Loại | Nội dung |
|---|---|
| Unit | Decider (lên mức, giữ mức, hạ mức có trễ, thiếu mẫu); pipeline với Tier 0/Tier 1 giả (YOLO chỉ chạy khi Tier 0 báo, đếm thống kê); store (tạo bảng, ghi/đọc); catalog (model + số đo + đề xuất, danh sách video); discovery (ghép URL, chọn ứng viên đã xác minh, che mật khẩu) |
| Tích hợp | Worker chạy trên video tổng hợp nhỏ với detector giả → có video kết quả, dòng SQLite, `status.json` "done"; API (FastAPI TestClient): danh sách model/video, tạo lần chạy, chặn chạy 2 việc cùng lúc, chặn đọc file ngoài `runs/detect/app` |
| Thật | Chạy app, kiểm thử `experiment6_cat_vung1.mp4` + `red.mp4` bằng model đề xuất; giám sát camera EZVIZ: IP đúng/sai, tự dò, tắt web app giữa chừng |

## 11. Ngoài phạm vi

Tier 2 (cắm sau qua `Decider`); Zalo OA; còi/van gas thật (dry_run); truy cập từ internet; nhiều camera;
nhiều worker cùng lúc; tải video lên qua trình duyệt (chỉ chọn file có trên máy chủ).

## 12. Rủi ro

| Rủi ro | Xử lý |
|---|---|
| Báo nhầm khi chưa có Tier 2 | Nêu rõ là hạn chế bộ quyết định tạm; Tier 2 là bước kế tiếp |
| RAM thấp | 1 worker/lúc; YOLO chỉ chạy khi Tier 0 báo; web app chỉ đọc file |
| Tier 0 kích hoạt gần 100% khung → YOLO chạy gần mọi khung | Chấp nhận ở bản đầu; số "tỉ lệ khung chạy YOLO" làm rõ — động lực sửa luật màu khói Tier 0 |
| Trình duyệt không phát được `annotated.mp4` (codec OpenCV) | Không nhúng video kết quả vào trang; nút "Mở video" mở bằng trình phát trên máy chủ |
| Đọc file tuỳ ý qua API | Endpoint ảnh chỉ phục vụ file nằm trong `runs/detect/app` (chặn `..`) |
