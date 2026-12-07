# Báo cáo kỹ thuật — App báo cháy FireWatch (Bước 9, phần 1–3)

- **Ngày:** 02/10/2026
- **Spec:** `docs/superpowers/specs/2026-10-02-realtime-app-telegram-design.md` (bản 2)
- **Phạm vi đã làm:** lõi xử lý (Tier 0 → YOLO → bộ quyết định 3 mức), lưu SQLite + thư mục kết quả,
  web app (kiểm thử video, giám sát trực tiếp, lịch sử), nhập IP / tự dò camera.
- **Chưa làm:** Telegram (phần 4), Tier 2 (cắm sau qua `Decider`).

---

## 1. Cách chạy

```powershell
cd "D:\fpt\do an\FIRE_SMOKE_DETECT"
.\.venv\Scripts\python.exe scripts/run_app.py          # mở http://localhost:8000
.\.venv\Scripts\python.exe scripts/run_app.py --lan    # cho điện thoại cùng wifi (chỉ trong nhà)
```

Không cần mở app vẫn chạy được từ dòng lệnh (kết quả cũng vào SQLite và hiện trong tab Lịch sử):

```powershell
.\.venv\Scripts\python.exe scripts/run_pipeline.py --video experiment6_cat_vung1.mp4
.\.venv\Scripts\python.exe scripts/run_pipeline.py --camera-ip 192.168.1.11   # hoặc --camera-ip saved
```

Tắt app (Ctrl+C) **không** dừng lần chạy đang chạy. Muốn dừng thì bấm nút **Dừng** trong app.

## 2. Kiến trúc

```
Trình duyệt ──HTTP──► run_app.py (FastAPI, server/api.py)
                        │ tạo lần chạy trong SQLite → khởi động worker qua tiến trình trung gian
                        ▼
                  run_pipeline.py --run-id N   (worker, tiến trình riêng)
                        │ RtspClient (file / RTSP) → thu về rộng 640 px
                        │ → CascadePipeline: EdgeGate (mọi khung) → YoloDetector (khi gate báo)
                        │                    → Decider (simple | tier2 sau này)
                        │ → vẽ box → annotated.mp4, events/*.jpg, SQLite
                        ▼
          runs/detect/app/_live/  latest.jpg, status.json  ◄── server đọc
                                  control-*.json           ◄── server ghi (hàng đợi lệnh: dừng / đổi IP / xác nhận)
```

**Vì sao 2 tiến trình:** hệ thống an toàn không được để giao diện lỗi kéo sập phần giám sát.
Worker được khởi động qua một tiến trình trung gian rồi tiến trình đó thoát ngay, nên worker không
còn là "con" của web app: kể cả "End process tree" trên web app cũng không giết worker (đã thử thật,
mục 6). Web app khởi động lại sẽ đọc SQLite + `status.json` và nhận lại lần chạy đang dở.

**Vì sao giao tiếp qua file thay vì HTTP/socket:** đơn giản, không cần server sống thì worker mới
ghi được, và có thể mở `status.json` ra xem tay khi gỡ lỗi. Ghi file theo kiểu "ghi file tạm rồi đổi
tên" để bên đọc không bao giờ thấy file ghi dở.

## 3. Các module

| File | Vai trò | Ghi chú thiết kế |
|---|---|---|
| `detection/yolo_detector.py` | Bọc Ultralytics: `detect()` → `Detection(cls_name, confidence, bbox_xyxy)`, `area_ratio`, `detect_best` | `verbose=False`; nhận `model=` giả để test không cần GPU |
| `decision/base.py` | `Level` (SAFE/SUSPICIOUS/DANGER), `Decision`, giao diện `Decider`, `make_decider(cfg)` | `backend: tier2` hiện báo `NotImplementedError` rõ ràng |
| `decision/simple.py` | Bộ quyết định tạm (mục 4) | Không phụ thuộc tốc độ khung: cửa sổ tính theo **giây** |
| `cascade/pipeline.py` | Điều phối tầng, đo ms từng tầng, `get_stats()` | Trả `decision=None` khi chưa đủ mẫu — **khác "an toàn"** |
| `camera/discovery.py` | Quét /24 (cổng 554/8000/9010), **xác minh bằng cách mở RTSP với mật khẩu đã lưu**, ghép URL theo IP, lưu IP | `scripts/find_camera.py` dùng lại module này |
| `app/store.py` | SQLite: `runs`, `events`, `minute_stats` | Chế độ WAL: worker ghi, web đọc cùng lúc |
| `app/catalog.py` | Liệt kê model (`runs/detect/*/weights/best.pt` + số đo từ `runs/eval/summary.json`) và video | Model đề xuất đứng đầu |
| `app/worker.py` | Vòng xử lý 1 lần chạy (video / trực tiếp), ghi kết quả, đọc lệnh | Phiên trực tiếp cắt video theo giờ |
| `server/api.py` + `server/static/` | REST API + giao diện (mới: React build sẵn ở `static/app`, mục 11; cũ: HTML/CSS/JS thuần ở `/legacy`) | Không tải gì từ internet |
| `configs/app.yaml` | Model đề xuất + lý do, thư mục video, ngưỡng bộ quyết định | Mọi ngưỡng nằm ở đây |

### Thay đổi so với khung code cũ

- `CascadePipeline.__init__` đổi từ `(cascade_cfg, edge_gate, yolo_detector, fuzzy_engine, ring_buffer, on_alert)`
  thành `(edge_gate, yolo_detector, decider, on_alert)`. Tier 2 sẽ là một `Decider`, không cần tham số
  `fuzzy_engine` riêng; `ring_buffer` chưa dùng (chưa có clip gửi Telegram).
- `CascadeResult` chứa `detections`, `gate_triggered`, `decision` thay cho `risk_score/risk_label/snapshot`.
- `process_frame` luôn trả `CascadeResult` (để vẽ box mọi khung); "chưa đủ thông tin" là `decision is None`.
- Khung Tier 0 **không** kích hoạt vẫn đưa vào bộ quyết định như "không thấy gì" — nếu bỏ qua, cửa sổ
  chỉ còn các khung đáng ngờ và tỉ lệ lửa/khói bị thổi phồng.

## 4. Bộ quyết định tạm (`SimpleDecider`)

| Mức | Điều kiện (mặc định trong `configs/app.yaml`) |
|---|---|
| Nghi ngờ | Trong 4 s gần nhất, khung có box lửa **hoặc** khói ≥ 30% |
| Nguy hiểm | Khung có lửa ≥ 60%, giữ liên tục thêm 1 cửa sổ (tổng ~8 s) |
| Hạ mức | Điều kiện mức hiện tại sai liên tục 2 cửa sổ (8 s) — chống nhảy mức |
| Chưa kết luận | Ít hơn 8 khung trong cửa sổ, hoặc thời gian chạy lùi (video mới) → làm lại từ đầu |

Lên mức ngay lập tức, xuống mức có trễ: với báo cháy, báo muộn nguy hiểm hơn báo lâu.

### Cập nhật 02/10 (chiều): chốt Nguy hiểm + 20 khung/giây

| Thay đổi | Chi tiết |
|---|---|
| **Chốt Nguy hiểm** (`decision/latch.py`) | Đã Nguy hiểm thì giữ, kể cả khi không còn thấy lửa hoặc mất camera, đến khi bấm **"Đã kiểm tra — an toàn"** (`POST /api/runs/{id}/ack`). Bấm mà vẫn còn lửa → báo lại ngay. Video và màn hình hiện "DANGER (LATCHED)" / "Đã chốt — không còn thấy lửa/khói X". Nghi ngờ không chốt, chỉ hạ sau 60 s không thấy box |
| **20 khung/giây** | `worker.target_fps: 20` (trước 10); `min_samples` 8 → 16 để giữ 0,8 s khởi động |
| **Xem trực tiếp mượt** | Trình duyệt nhận luồng MJPEG (`/api/stream.mjpg`, tới 20 khung/giây) thay vì lấy ảnh 3 lần/giây |

Kết quả video cháy bếp ở cấu hình mới (lần chạy #12, 8 phút đầu): Nghi ngờ **0:32**, Nguy hiểm **2:04**
rồi **giữ nguyên** — 2 sự kiện thay vì 28 sự kiện nhảy mức như trước. Xử lý 45 fps (gấp 2,25 lần thời gian
thực), độ trễ 19,5 ms/khung. Cảnh báo sớm ở 0:01 trước đây không còn (do `min_samples` 16).

Lưu ý: ngưỡng Tier 0 (nhánh chuyển động, nhấp nháy) được tune ở 10 khung/giây (Bước 5). Ở 20 khung/giây
chênh lệch giữa 2 khung liền kề nhỏ hơn → nhánh chuyển động có thể kích hoạt ít hơn. Chưa đo lại recall Tier 0.

### Cập nhật 02/10 (tối): phần 4 — Telegram (`alert/telegram.py`)

Chạy **trong worker** (web app chết vẫn báo được); gửi ở luồng riêng nên mạng chậm không làm chậm xử lý khung.

| Sự kiện | Tin Telegram |
|---|---|
| Nghi ngờ | Ảnh có box; tối thiểu 2 phút/lần; `/tamtat <phút>` tắt được |
| Nguy hiểm | Ảnh + nút **[Đã xem] [An toàn — bỏ chốt]**; nhắc lại mỗi 30 s đến khi bấm "Đã xem"; `/tamtat` **không** chặn |
| Mất camera / có lại | Luôn gửi |
| Bắt đầu / ngừng giám sát | Luôn gửi (người dùng phải biết khi hệ thống không còn canh) |
| Lệnh | `/status`, `/anh`, `/tamtat`, `/bat`, `/camera <IP>` (chỉ IP mạng nhà), `/help` |

- Chỉ nhận lệnh/nút từ `TELEGRAM_CHAT_ID`; tin từ chat khác bị bỏ qua.
- Token chỉ ở `.env`; lỗi mạng được bọc lại chỉ còn tên loại lỗi (URL của Bot API chứa token).
- Thử lại 2/5/15 s khi lỗi mạng / HTTP 429 / 5xx; lỗi 4xx (sai chat_id) báo ngay.
- Lúc khởi động bỏ qua lệnh cũ còn tồn (tránh `/tamtat` từ hôm qua).
- Kiểm thử video không gửi Telegram (`notify_video_tests: false`).
- Cài đặt: `scripts/telegram_setup.py` (kiểm token, tìm chat_id, gửi tin thử).
- Test: `tests/test_telegram.py` (11, Bot API giả) + 1 test tích hợp worker ↔ bot.
- Hạn chế: bot chỉ trả lời lệnh **khi đang giám sát** (bot sống trong worker).

## 5. Dữ liệu ra

```
runs/detect/app/
├── firewatch.db                       SQLite (runs, events, minute_stats)
├── _live/                             latest.jpg, status.json, control-*.json (giao tiếp, hàng đợi lệnh)
└── 20261002_151228_experiment6_cat_vung1/
    ├── annotated.mp4                  video đã vẽ box + thanh mức (phiên trực tiếp: video/<giờ>.mp4)
    ├── events/0004_000124s_danger.jpg ảnh lúc mức thay đổi
    ├── summary.json                   mức cao nhất, cảnh báo đầu tiên, % khung chạy YOLO, độ trễ
    └── worker.log                     log của worker (chỉ khi chạy từ app)
```

`annotated.mp4` dùng codec mp4v — trình duyệt không phát được, nên nút **Mở video kết quả** mở bằng
trình phát trên máy chạy app (chỉ hoạt động khi truy cập từ chính máy đó).

## 6. Kiểm chứng

### Test tự động — 52 test, chạy trong ~3 s, không cần GPU/camera

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_app_core.py tests/test_app_store_worker.py tests/test_app_api.py -q
```

| File | Kiểm gì |
|---|---|
| `test_app_core.py` (25) | YoloDetector (đổi tên lớp, ngưỡng, rỗng); SimpleDecider (thiếu mẫu, lên/giữ/hạ mức, khoảng trống ngắn không hạ mức, thời gian lùi, mất hình lâu thì xoá bộ đếm cũ); che mật khẩu có `@` chưa mã hoá; pipeline (YOLO chỉ chạy khi gate báo, thống kê, `on_alert`); dò camera (ghép URL giữ mật khẩu, IP hợp lệ, chỉ nhận thiết bị đã xác minh) |
| `test_app_store_worker.py` (9) | SQLite (ghi/đọc, 2 kết nối); danh mục model/video; worker chạy hết video tổng hợp (sự kiện, ảnh, mp4, status, thống kê phút), dừng bằng control file, nguồn hỏng → `error`; **mất camera → tự dò → IP mới → chạy tiếp** |
| `test_app_api.py` (18) | Tạo lần chạy, chặn 2 lần chạy cùng lúc, worker chết → tự đánh dấu lỗi, kiểm tra đầu vào, **mật khẩu không xuất hiện trong API**, dừng êm / buộc dừng, nhập IP / tự dò, **chặn đọc file ngoài `runs/detect/app`**, chặn IP ngoài mạng nhà, khởi động worker lỗi/treo không khoá app |

Bộ test cũ vẫn pass: `test_night_pipeline` 52, `test_rtsp_client` 14, `test_ring_buffer` 8, `test_edge_gate` 6.
(`test_fuzzy`, `test_temporal` lỗi vì Tier 2 còn là khung; `test_gate_edgegate.py`,
`test_edge_gate_color_mask.py` là script thử tay mở webcam/cửa sổ ảnh, không phải test tự động.)

### Chạy thật (model đề xuất, RTX laptop)

| Lần chạy | Kết quả | Khung chạy YOLO | Tốc độ | Độ trễ TB/khung (Tier 0 / YOLO) |
|---|---|---|---|---|
| Đèn LED đỏ `red.mp4` (40 s) | **Nguy hiểm** từ 0:00 — báo nhầm, đúng hạn chế đã biết | 79% | 27 fps | 27 ms (4 / 29) |
| Cháy bếp `experiment6_cat_vung1.mp4` (15 phút) | Nghi ngờ **1:49**, Nguy hiểm **2:04** → đạt A2 | 99% | 50 fps | 18 ms (3 / 15) |

| Tiêu chí spec | Kết quả |
|---|---|
| A1 kiểm thử video trong app | Đạt — chạy qua API như giao diện: tạo lần chạy → tiến độ → kết quả trong SQLite + thư mục |
| A2 cháy bếp ≥ Nghi ngờ trong phút 2–7 | Đạt (1:49 Nghi ngờ, 2:04 Nguy hiểm) |
| A3 model + số đo + đề xuất | Đạt |
| A4 IP đúng/sai, tự dò | **Chỉ kiểm được một phần**: hôm nay camera không có trong mạng (dò 3 s, 0 thiết bị). Đã thử: IP sai → báo không mở được; mất camera → trạng thái MẤT CAMERA, tự dò, thử lại mỗi 60 s. Nhánh "thấy camera ở IP mới" mới kiểm bằng test giả |
| A5 tắt web app, giám sát vẫn chạy | Đạt — giết cả cây tiến trình web app, worker vẫn chạy tiếp (tiến độ 7,7% → 10%); mở lại app thấy lần chạy cũ |
| A6 tỉ lệ khung chạy YOLO + độ trễ | Đạt — lưu mỗi lần chạy |
| A8 thay model / bộ quyết định | Đạt — chọn trong app; `decision.backend` trong config |

### Review độc lập (sub-agent) và các sửa đổi

Không có lỗi nghiêm trọng (không đường nào lộ mật khẩu, không có XSS, chặn `..` đúng). 4 lỗi chính + 7 lỗi phụ, đã sửa hết:

| # | Lỗi | Sửa |
|---|---|---|
| 1 | Khởi động worker bị timeout → lần chạy kẹt "đang chạy" mãi, app không chạy được gì nữa | Bắt cả `SubprocessError`; lần chạy 2 phút chưa có pid → đánh dấu lỗi |
| 2 | 2 trình duyệt bấm Chạy cùng lúc → 2 worker | Khoá kiểm tra + tạo + khởi động thành 1 thao tác |
| 3 | Chế độ `--lan`: ai trong wifi gửi IP máy mình → app mở RTSP **kèm mật khẩu camera** tới đó | Chỉ nhận IP trong mạng /24 hiện tại |
| 4 | Mất camera rồi có lại: bộ đếm "Nguy hiểm" cũ còn → nhảy Nguy hiểm sau 0,8 s | Khoảng trống > 1 cửa sổ → làm lại từ đầu |
| 5 | URL không có `:cổng` → không lưu được IP nhưng vẫn báo "đã lưu" | Cổng không bắt buộc; API báo đúng |
| 6 | Mật khẩu chứa `@` chưa mã hoá bị che thiếu (`admin:***@ss@…`) | Che tới `@` cuối cùng |
| 7 | 1 kết nối SQLite dùng chung nhiều luồng không khoá | Khoá trong `Store` |
| 8 | Buộc dừng lỗi 500 nếu tiến trình vừa tự thoát | Bắt `psutil.Error` |
| 9 | Lưu pid của launcher `.venv\Scripts\python.exe` thay vì worker thật → buộc dừng giết nhầm | Server chỉ ghi pid khi worker chưa tự ghi (đã xác nhận thật: 15380 → 13968) |
| 10 | Lệnh dừng có thể bị xoá mất; ghi file lỗi trên Windows khi bên kia đang mở | Đổi tên file trước khi đọc; thử lại khi ghi |
| 11 | Giám sát 24/7: bảng phút ghi lại toàn bộ mỗi 10 s; lỗi `cv2` khi dò làm sập phiên; đổi độ phân giải mất khung | Chỉ ghi phút thay đổi; bắt mọi lỗi khi dò; mở lại `VideoWriter` |

Thêm theo spec A4: kết nối thử thất bại → app tự dò và gợi ý IP camera.

## 7. Phát hiện quan trọng cho báo cáo đồ án

**Tier 0 hiện gần như không tiết kiệm gì:** đánh thức YOLO ở 79–99% khung. Điều này xác nhận trên
toàn hệ thống đúng phát hiện ở Bước 5 (`docs/04`, "Tuning Risk Gate"): luật màu khói HSV khớp với ánh
sáng trong nhà nói chung (trung vị 0,46 diện tích trên video **không** có khói, ngưỡng 0,02). Nâng
`min_branches_triggered` lên 2 **không** phải cách sửa — Bước 5 đã đo: cả recall lẫn số lần đánh thức
đều tệ hơn. Hướng sửa thật: siết lại chính luật màu khói (`saturation_max`, `v_min`–`v_max`). App giờ đo
được "tỉ lệ khung phải chạy YOLO" (`docs/01`, tiêu chí Bước 10) cho mọi lần chạy, nên mỗi lần sửa luật
màu có thể đo lại ngay trên video thật.

## 8. Bảo mật

- App chỉ nhận **IP**, không nhận mật khẩu. Mật khẩu chỉ nằm trong `configs/camera.local.yaml`.
- URL RTSP đầy đủ chỉ truyền sang worker qua biến môi trường; SQLite, `status.json`, log và API chỉ chứa
  URL đã che (`rtsp://admin:***@…`). Có test kiểm tra API không trả mật khẩu.
- `/api/files` chỉ phục vụ ảnh/JSON nằm trong `runs/detect/app` (chặn `..`).
- Mặc định chỉ nghe `127.0.0.1`; `--lan` mở cho mạng nhà, không có đăng nhập → không mở ra internet.

## 9. Hạn chế và việc tiếp theo

| Hạn chế | Ghi chú |
|---|---|
| Báo nhầm LED đỏ / nắng / nhang | Việc của Tier 2 |
| Tier 0 đánh thức YOLO 79–99% khung | Siết luật màu khói HSV (mục 7) |
| Cảnh báo ở 0:01 video cháy bếp (khói 30%) | Chưa xác minh là khói thật hay báo nhầm — xem `events/` của lần chạy #2 |
| Video kết quả phiên trực tiếp ghi ở 20 fps; nếu camera chỉ phát < 20 fps thì video phát nhanh hơn thật | Chưa đo fps thật của camera |
| Chưa thử giám sát với camera thật | Camera không có trong mạng lúc kiểm; cần thử lại khi camera bật |
| Video phiên trực tiếp ~1–2 GB/ngày | Cắt theo giờ; chưa tự xoá file cũ |
| Không có đăng nhập | Chấp nhận vì chỉ trong LAN |

**Bước tiếp theo — phần 4 Telegram:** tạo bot qua @BotFather, đặt token và chat_id vào `.env`
(**không dán token vào chat**). Khung đã sẵn: bảng `events` có cột `notified`, `acked_at`; pipeline
gọi `on_alert` khi mức đổi.

## 10. Bổ sung 16/10/2026 — tab "Quay video" và hệ thống của nhóm (v2)

**Tab Quay video** (`app/recorder.py`, `/api/record*`): chỉ ghi hình gốc từ camera (15 khung/giây, khung 640×384 như video
đánh giá) vào thư mục trong `DATA/` (mặc định `DATA/eval/nhieu_moi`), có xem trước, tên cảnh, hẹn giờ. Không chạy Tier 0/YOLO/
Tier 2, không Telegram, không ghi Lịch sử; không quay được khi đang giám sát trực tiếp (1 kết nối RTSP).

**Hệ thống nhóm v2** (gói `D:\fpt\do an\firesmoke_deploy` = pipeline_v2: MOG2 → YOLO26n → vệt + logic mờ 4 mức → ngữ cảnh đồ
vật YOLOE + CLIP). Chọn ở ô **"Hệ thống"** (tab Kiểm thử video / Giám sát trực tiếp) hoặc `run_pipeline.py --decider v2`.

| Điểm | Cách làm |
|---|---|
| Không sửa gói | Gói và dự án cùng tên thư viện `firesmoke` → chạy **máy chủ của gói** (`server/app.py`, cổng 8001) trong môi trường riêng `D:\fpt\do an\.venv_firesmoke_v2` (torch 2.8.0 + CUDA 12.8 cho RTX 5060, ultralytics 8.4.170); FireWatch đẩy từng khung JPEG qua `POST /v1/cameras/{id}/frame` (`decision/v2_remote.py`). Kiểm tra: 39/39 file khớp SHA-256 trong `BUILD_INFO.json` |
| Tự khởi động | Máy chủ v2 chưa chạy → app tự bật (nạp mô hình 15–60 s), để chạy tiếp cho lần sau; log: `runs/detect/app/server_v2.log` |
| Quy đổi mức | 0 An toàn, **1 Theo dõi → An toàn** (im lặng, đúng thiết kế nhóm), 2 Nghi ngờ, 3 Nguy hiểm; gói **tự chốt** Nguy hiểm (không bọc `LatchingDecider`), nút "Đã kiểm tra" gọi `/xac_nhan` |
| Hiển thị | Box và câu cảnh báo của gói (vd "NGUY HIỂM: phát hiện lửa · cạnh nồi · vị trí chính giữa · 84đ R0, R6") lên app + Telegram; YOLOv8n của FireWatch không chạy |
| Cấu hình | `configs/app.yaml` → `decision.v2` (url, fps 15, auto_start, python, package_dir) |

Kiểm chứng: bộ test của gói 15/15 trên RTX 5060; qua FireWatch, 2 video mẫu của gói cho đúng kết quả nhóm công bố — giấy cháy
bếp **Nguy hiểm lúc 18,93 s** (README: 18,93 s), nến + nhang bàn thờ **An toàn**. Test FireWatch: 281/281.
**Cập nhật 19/10 — gói v2 bản 1.1** (thay tại chỗ trong `firesmoke_deploy`; nhóm đặt nhầm đường dẫn là repo cũ
`fire-smoke-detection-cascaded-edge-main` — repo đó là bản tháng 9, không có máy chủ/trọng số): Tier 3 gộp 3 mô hình đồ vật
(YOLOE + 2 mô hình học từ ảnh 3D), chậm hơn (230–870 ms/lần khi có sự kiện), GPU thêm ~0,3 GB. API, thư viện không đổi →
**FireWatch không phải sửa code**, chỉ tắt máy chủ v2 cũ để nạp bản mới. Kiểm tra: 41/41 file khớp SHA-256, test của gói
15/15, 2 video mẫu qua FireWatch như cũ (giấy cháy Nguy hiểm 18,93 s, bàn thờ An toàn); `/health` báo `phien_ban 1.1+20261019`.
⚠️ 49 video nhóm dùng để chỉnh v2 trùng nhiều với video của dự án → so v2 với Tier 2 trên lô tune/eval **không** phải test độc lập cho v2.

**Cập nhật 19/10 — Tier 3 của v2 quét đồ vật LIÊN TỤC (người dùng yêu cầu).** Nhóm kiểm định với bản đồ đồ vật cập nhật
mỗi 10 s khi cảnh yên (triển khai ~10 phút), mỗi 1 s khi có sự kiện. Nay FireWatch khởi động máy chủ v2 qua
`scripts/v2_server.py`: đọc cấu hình của gói, trộn `decision.v2.tier3_overrides` (`timing.refresh_s: 1.0`) vào bản sao
`runs/detect/app/v2_tier3_context.yaml`, **không sửa file nào trong gói** (bản cập nhật sau của nhóm không làm mất thiết lập);
ghi `runs/detect/app/v2_server_state.json` (pid, thiết lập) — đổi thiết lập thì lần chạy v2 sau tự khởi động lại máy chủ.
Đo trên 2 video mẫu: cảnh bàn thờ yên 66 s — Tier 3 chạy **7 → 66 lần**; video cháy 93 → 95 lần (đã 1 s khi có sự kiện);
mức cảnh báo không đổi. **Giá phải trả:** mỗi lần Tier 3 mất ~0,6–0,7 s (gộp 3 mô hình) và chặn khung đang xử lý → khi cảnh
yên, cứ mỗi giây có 1 khung trễ ~0,6 s (p95 thời gian/khung 33 → 644 ms), video trực tiếp giật nhẹ, số khung xử lý/giây giảm.
Muốn nhẹ hơn: `refresh_s: 2.0`–`5.0`; về nhịp nhóm: `tier3_overrides: {}`.

**Cập nhật 30/11 — lịch quét đồ vật theo loại nguồn (người dùng yêu cầu: video / camera bị giật).** Bỏ `refresh_s: 1.0`
(`tier3_overrides: {}`), thêm `decision.v2.tier3_schedule`: **video** quét đồ vật lần đầu ở giây 3 rồi **mỗi 60 s**;
**camera trực tiếp** 3 s sau khi bắt đầu rồi **mỗi 30 s** — kể cả khi đang có vệt lửa. Vệt ≥ Nghi ngờ vẫn được tính 4 biến
ngữ cảnh mỗi 1 s, nhưng trên bản đồ đồ vật đã có (hình học, không gọi lại YOLOE/CLIP); bộ xác minh học của Tier 2
(`track_verify`, CLIP ~65 ms) giữ nguyên. Cài đặt: `scripts/v2_server.py` thêm `POST /firewatch/tier3_lich` (lịch riêng
từng camera, thay `ContextModule.__call__` / `Camera.reset` trong tiến trình máy chủ — không sửa file trong gói);
`V2Decider` gửi lịch theo `kind` trước khung đầu; `FIREWATCH_API` 2 → 3 (máy chủ cũ tự khởi động lại). Chạy ngoài app
(`evaluate_system`, không có loại nguồn) giữ nguyên nhịp của gói.
Đo trên `mau/03_giay_chay_bep` (1093 khung, 15 khung/s, máy chủ thật, cách gửi khung như app):

| | Cũ (quét mỗi 1 s) | Mới (3 s, rồi 60 s) |
|---|---|---|
| Số lần quét đồ vật | 153 | 2 |
| Thời gian/khung trung vị · p95 · lớn nhất | 28,6 · 373 · 521 ms | 27,5 · 68 · 417 ms |
| Khung > 200 ms (khựng hình) | 151 (gần như mỗi giây) | 2 (giây 3 và giây 63) |
| Lên Nguy hiểm | 12,0 s | 12,0 s |

**Đánh đổi:** vật mới xuất hiện giữa 2 lần quét (vd rèm lộ ra khi lửa lan) chỉ vào bản đồ ở lần quét sau, nên câu
"lửa trên/cạnh vật gì" và luật C có thể trễ tới 60 s (video) / 30 s (camera). Nhóm kiểm định với cách cũ: quét mỗi 1 s khi
có sự kiện.

**Cùng ngày — video kiểm thử phát đúng tốc độ thật.** Hết bị Tier 3 chặn, file video xử lý ~36 khung/s (video 15 khung/s) nên
trông như tua nhanh ×2. Thêm `worker.video_realtime: true` (`Job.realtime`): `_stream` chờ tới đúng thời điểm của khung theo
đồng hồ (tính lại sau mỗi lần tua; xử lý chậm hơn thật > 1 s thì không chạy bù). Timestamp vẫn lấy theo video nên kết quả
không đổi; `false` = chạy nhanh nhất như cũ.

**Cập nhật 29/10 — thanh "Ngưỡng tin cậy YOLO26n (v2)" (người dùng yêu cầu).** Chọn hệ thống v2 ở tab Kiểm thử video /
Giám sát trực tiếp thì hiện thanh trượt riêng 0.01–0.30, giá trị đầu `decision.v2.default_conf` (0.03 = ngưỡng nhóm kiểm định).
Cách làm, **không sửa gói**: `Engine.detect` của gói đọc `s["tier1"]["conf"]` mỗi khung, nên `scripts/v2_server.py` gắn thêm
endpoint riêng `GET/POST /firewatch/tier1_conf` vào app FastAPI của gói; `V2Decider(tier1_conf=…)` đặt ngưỡng một lần trước khung
đầu — có hiệu lực ngay, không nạp lại mô hình. Không chọn (`evaluate_system.py`) → về ngưỡng gốc của máy chủ. Ngưỡng là của **cả
máy chủ**: đang có camera khác chạy ngưỡng khác thì lần chạy mới bị từ chối (không đổi ngầm ngưỡng của lần chạy kia). Máy chủ bật
từ launcher cũ (trạng thái thiếu `firewatch_api` = 2) tự khởi động lại; chỉ tắt tiến trình có dòng lệnh `v2_server.py` (PID cũ có
thể đã cấp cho tiến trình khác). Kiểm trên máy chủ thật (30 khung `den_cay_hong_ngoai2`): 0.10 → 0 box, 0.03 → 3 box. Nhắc lại
Nhận định 33: 0.10 trên lô đánh giá sót 1/14 đám cháy và không giảm báo nhầm.

## 11. Giao diện mới (React) — cập nhật 12/11/2026

Giao diện đã được thiết kế lại (mã nguồn `web/ui/`, hướng dẫn dev/mock/build ở `web/ui/README.md`; spec
`docs/superpowers/specs/2026-11-11-ui-redesign-design.md`). Bản build nằm ở `src/firesmoke/server/static/app`, phục vụ tại `/`;
máy demo không cần Node. Giao diện cũ vẫn truy cập được ở **`/legacy`** để so sánh / dự phòng.

- **Bố cục:** thanh bên trái (máy tính) / thanh dưới (điện thoại) với 4 tab: **Giám sát trực tiếp**, **Kiểm thử video**,
  **Lịch sử**, **Quay video** (hàng trong bảng có nút `#id` mở chi tiết, bàn phím dùng được). Sáng / tối theo hệ thống, đổi tay được.
- **Banner cảnh báo:** luôn hiện mức cao nhất đang có (An toàn / Nghi ngờ / Nguy hiểm), mỗi mức có màu + biểu tượng + chữ (không chỉ
  dựa vào màu). Nguy hiểm đã **chốt** vẫn hiện sau khi hết thấy lửa, kèm ghi chú chờ người xác nhận và nút
  **"Đã kiểm tra — an toàn"**. **Mất camera hiện cùng lúc** với mức chính (không che Nguy hiểm đang chốt).
- **Chuông báo:** phát khi vào Nguy hiểm (trình duyệt cần một lần bấm trước đó mới cho phát tiếng); nút tắt / bật tiếng.
- **Tiêu đề tab + favicon** đổi theo mức hiện tại, nên thấy cảnh báo cả khi đang ở tab trình duyệt khác.
- **Mất kết nối máy chủ / bộ xử lý không phản hồi (stale):** banner riêng, giữ nguyên mức cuối cùng đã biết thay vì báo "An toàn" giả.
- Màu mức cảnh báo và nhãn chỉ định nghĩa ở một nơi (`web/ui/src/alert/levels.ts` + biến màu trong `src/index.css`);
  màu vẽ lên video ở `app/worker.py` (`LEVEL_COLORS`) phải khớp tay.
