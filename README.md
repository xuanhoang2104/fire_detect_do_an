# fire_detect_do_an — Hệ thống cảnh báo cháy/khói cho hộ gia đình (FireWatch)

Đồ án tốt nghiệp FPT. Hệ thống đọc hình ảnh từ camera trong nhà (EZVIZ CS-H1c qua RTSP, cả chế độ màu ban ngày và hồng
ngoại ban đêm), phát hiện lửa/khói và xếp vào **3 mức: An toàn / Nghi ngờ / Nguy hiểm**. Khi có Nguy hiểm, hệ thống gửi
cảnh báo kèm ảnh qua **Telegram**. Mục tiêu chính là **không báo nhầm** các nguồn sáng/khói quen thuộc trong nhà:
nến và nhang bàn thờ, đèn LED, nắng, khói bếp, hơi nước.

Nhánh này (`Hoang`) chứa code nghiên cứu và app FireWatch. Báo cáo kỹ thuật đầy đủ (kiến trúc, số liệu, phân tích) nằm
trong [FIRE_SMOKE_DETECT/README.md](FIRE_SMOKE_DETECT/README.md).

---

## 1. Hệ thống làm gì

```
Camera RTSP / file video ─► Tier 0 EdgeGate ─► Tier 1 YOLOv8n ─► Tier 2 vệt + logic mờ ─► Chốt mức ─► Web FireWatch
   (15 fps, thu về 640)     (có thay đổi?)     (box lửa/khói)     (An toàn/Nghi ngờ/Nguy hiểm)          + Telegram
```

| Tầng | Làm gì | Code |
|---|---|---|
| Tier 0 — EdgeGate | Chỉ đánh thức YOLO khi khung có chuyển động, màu lửa/khói, nhấp nháy hoặc CNN nhỏ (MobileNetV3) nghi ngờ | `src/firesmoke/edge_gate/` |
| Tier 1 — YOLOv8n | Khoanh box `fire` / `smoke` (train trên 24.621 ảnh, conf 0,25) | `src/firesmoke/detection/` |
| Tier 2 — đóng góp chính | Nối box qua các khung thành **vệt**, đo 4 đặc trưng hành vi trong 4 s (kích thước, đổi hình dạng, lớn lên, dao động sáng cả cảnh), suy luận bằng **logic mờ Mamdani 15 luật**; ảnh hồng ngoại dùng thang riêng | `src/firesmoke/temporal/`, `src/firesmoke/fuzzy/`, `configs/tier2_fuzzy.yaml` |
| Chốt | Nguy hiểm phải giữ 2 s mới báo, rồi **chốt** đến khi người dùng xác nhận "An toàn" | `src/firesmoke/decision/` |
| App FireWatch | Web (FastAPI + React) và tiến trình worker riêng; lưu lịch sử vào SQLite | `src/firesmoke/app/`, `src/firesmoke/server/`, `web/ui/` |
| Cảnh báo | Telegram: ảnh, nút xác nhận, nhắc lại, lệnh `/status` | `src/firesmoke/alert/telegram.py` |

**Kết quả trên lô đánh giá** (23 video hệ thống chưa thấy khi chỉnh: 14 lửa, 9 nhiễu): Tier 2 bắt Nguy hiểm **14/14**
video lửa, báo nhầm Nguy hiểm **3/9** video nhiễu, F1 **0,90**. Chi tiết và hạn chế ở mục 9 và 12 của
[FIRE_SMOKE_DETECT/README.md](FIRE_SMOKE_DETECT/README.md).

### Bốn bộ quyết định có thể chọn trong app

| Tên | Mô tả |
|---|---|
| `tier2` (mặc định) | Hệ thống của đồ án: vệt + logic mờ |
| `assoc` | Mốc so sánh theo bài AAIML 2027 (liên kết box theo thời gian) |
| `simple` | Ngưỡng tỉ lệ khung có lửa/khói trong cửa sổ trượt |
| `v2` | Gói `firesmoke_deploy` của nhóm (GSc-V8b: MOG2 → YOLO26n → vệt + logic mờ → ngữ cảnh đồ vật YOLOE + CLIP), chạy ở máy chủ riêng cổng 8001 |

### Giao diện web (http://localhost:8000)

| Tab | Dùng để |
|---|---|
| Tổng quan | Trạng thái hệ thống, mức hiện tại, sự kiện gần đây |
| Giám sát trực tiếp | Kết nối camera RTSP (tự dò IP trong mạng LAN), xem trực tiếp, cảnh báo Telegram |
| Kiểm thử video | Chạy hệ thống trên file video, có **thanh tua** |
| Kiểm tra ảnh | Chạy YOLO trên một ảnh (có ảnh mẫu) |
| Lịch sử | Các lần chạy và sự kiện đổi mức đã lưu |
| Mô hình | Danh sách model YOLO có sẵn |
| Quay video | Ghi hình gốc từ camera để làm dữ liệu |

---

## 2. Cấu trúc repo

```
fire_detect_do_an/
├── 1_CHAY_FIREWATCH.bat          # bấm đúp để mở app
├── FIRE_SMOKE_DETECT/            # dự án chính
│   ├── src/firesmoke/            # code: camera, edge_gate, detection, temporal, fuzzy, decision, app, server, alert
│   ├── web/ui/                   # mã nguồn giao diện React (bản build nằm ở src/firesmoke/server/static/app)
│   ├── configs/                  # app.yaml, alert.yaml, camera.yaml, cascade.yaml, tier2_fuzzy.yaml ...
│   ├── scripts/                  # chạy app, train, đánh giá, dò camera
│   ├── tests/                    # pytest
│   ├── docs/                     # nhật ký thí nghiệm (04), thiết kế Tier 2 (21), slide Review 2 ...
│   ├── DEMO_REVIEW2/             # file .bat và hướng dẫn demo ở hội trường
│   ├── runs/detect/<model>/weights/  # trọng số YOLO: model gốc, night_v1-2, night_v2
│   ├── models/edge_gate/         # CNN của Tier 0 (.pt / .onnx)
│   └── weights/, F(C)/           # trọng số tham khảo khác
├── review*.pdf, review 1.pptx, bao_cao_cb_tier_2.pdf   # báo cáo các buổi review
└── 00 Bảng Mô Tả Dataset (Dataset Metadata).xlsx
```

**Không có trên git:** dữ liệu `DATA/`, video, output của các lần chạy, `.env`, `configs/camera.local.yaml`, và gói
`firesmoke_deploy` (code gói nằm trên nhánh `Cuong`, trọng số trên Google Drive nhóm).

---

## 3. Cài đặt (Windows)

Cần Python 3.12. GPU NVIDIA không bắt buộc cho app (YOLOv8n chạy được trên CPU) nhưng cần cho backend `v2`.

```powershell
git clone -b Hoang https://github.com/xuanhoang2104/fire_detect_do_an.git
cd fire_detect_do_an\FIRE_SMOKE_DETECT
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -c "import cv2, ultralytics, onnxruntime, fastapi; print('OK')"
```

> Luôn dùng Python của `.venv` (`.\.venv\Scripts\python`), không dùng Python toàn cục.

### Bí mật tự tạo (không commit)

1. `FIRE_SMOKE_DETECT/.env` — cho Telegram:
   ```
   TELEGRAM_BOT_TOKEN=<token của bot>
   TELEGRAM_CHAT_ID=<chat id nhận cảnh báo>
   ```
   Kiểm tra bằng `.\.venv\Scripts\python scripts/telegram_setup.py` (liệt kê chat id, gửi tin thử).
2. `FIRE_SMOKE_DETECT/configs/camera.local.yaml` — cho camera:
   ```yaml
   camera:
     source: "rtsp://admin:<mật_khẩu>@<IP>:554/H.264"
   ```
   Mật khẩu là **mật khẩu admin** của camera (không phải Verification Code); ký tự `@` viết thành `%40`. RTSP trên
   EZVIZ tắt sẵn, bật trong *Cài đặt Dịch vụ Cục bộ* (xem `FIRE_SMOKE_DETECT/docs/12_camera_setup_report.md`).

Muốn ghi đè cấu hình riêng cho từng máy (đường dẫn, cổng...) thì tạo `configs/app.local.yaml`; file này được gộp đè lên
`configs/app.yaml` khi nạp và không bị commit.

### Backend `v2` (tuỳ chọn — gói GSc-V8b của nhóm)

Chỉ cần khi muốn chọn hệ thống `v2` trong app.

1. Lấy code gói: thư mục `firesmoke_deploy/` trên nhánh `Cuong`, đặt cạnh `FIRE_SMOKE_DETECT/`:
   ```powershell
   cd fire_detect_do_an
   git fetch origin Cuong
   git archive -o deploy.tar origin/Cuong firesmoke_deploy
   tar -xf deploy.tar ; del deploy.tar
   ```
2. Trọng số và video mẫu (khoảng 1,4 GB): chép `weights/` và `mau/` từ Google Drive nhóm
   `uploads/Cuong/firesmoke_deploy/` vào `firesmoke_deploy/`. Đối chiếu SHA-256 với `firesmoke_deploy/BUILD_INFO.json`.
3. Môi trường riêng của gói (không cài chung vào `.venv` của app):
   ```powershell
   python -m venv .venv_firesmoke_v2
   .venv_firesmoke_v2\Scripts\pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu126
   .venv_firesmoke_v2\Scripts\pip install -r firesmoke_deploy/requirements.txt
   ```
   Card RTX 50xx dùng bản torch `cu128`.

App tự khởi động máy chủ của gói ở cổng 8001 khi chọn `v2` (lần đầu nạp mô hình mất 15–60 s; log ở
`FIRE_SMOKE_DETECT/runs/detect/app/server_v2.log`). Không sửa code trong `firesmoke_deploy/`.

---

## 4. Chạy

### App FireWatch

Bấm đúp `1_CHAY_FIREWATCH.bat`, hoặc:

```powershell
cd FIRE_SMOKE_DETECT
.\.venv\Scripts\python scripts/run_app.py          # http://localhost:8000
.\.venv\Scripts\python scripts/run_app.py --lan    # mở cho điện thoại cùng wifi (không có đăng nhập)
```

Giữ cửa sổ dòng lệnh mở trong lúc dùng. Mỗi thời điểm app chỉ chạy **một** lần chạy: đang Giám sát trực tiếp thì bấm
**Dừng** trước khi Kiểm thử video (nếu không sẽ báo lỗi 409).

Lưu ý: Kiểm thử video **cũng gửi Telegram thật** (`notify_video_tests: true` trong `configs/alert.yaml`); đặt `false`
nếu chỉ muốn nhận tin khi giám sát trực tiếp.

### Camera

```powershell
.\.venv\Scripts\python scripts/find_camera.py --update             # dò camera trong LAN, lưu IP vào camera.local.yaml
.\.venv\Scripts\python scripts/test_camera.py --rtsp --seconds 20  # xem thử hình camera
```

Demo ở nơi khác (hội trường): làm theo [FIRE_SMOKE_DETECT/DEMO_REVIEW2/HUONG_DAN_HOI_TRUONG.md](FIRE_SMOKE_DETECT/DEMO_REVIEW2/HUONG_DAN_HOI_TRUONG.md)
(camera và laptop dùng chung hotspot 2,4 GHz).

### Chạy không cần giao diện web

```powershell
.\.venv\Scripts\python scripts/run_pipeline.py --video <file.mp4>
.\.venv\Scripts\python scripts/run_pipeline.py --video <file.mp4> --decider simple|assoc|tier2|v2
.\.venv\Scripts\python scripts/run_pipeline.py --camera-ip saved
```

Kết quả vẫn được ghi vào `runs/detect/app/firewatch.db` (SQLite) và hiện ở tab Lịch sử.

### Model

App dùng mặc định `runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt` (`recommended_model` trong
`configs/app.yaml`). Có thể chọn `night_v1-2` / `night_v2` trong app, nhưng ngưỡng Tier 2 được chỉnh theo model gốc nên
số liệu báo cáo chỉ đúng với model gốc. Muốn khoá cứng một model: đặt `app.model_path` trong `configs/app.yaml`.

---

## 5. Kiểm tra

```powershell
cd FIRE_SMOKE_DETECT
.\.venv\Scripts\python -m pytest tests -q -p no:cacheprovider --ignore=tests/test_edge_gate_color_mask.py --ignore=tests/test_gate_edgegate.py
```

Hai file bị `--ignore` là script chạy tay (mở cửa sổ ảnh / webcam ngay khi import); thiếu `--ignore` thì pytest sẽ treo.
Kết quả ngày 30/11/2026: **337 passed**.

Giao diện React (cần Node.js):

```powershell
cd FIRE_SMOKE_DETECT\web\ui
npm install
npm run lint ; npm test ; npm run build   # build ghi vào src/firesmoke/server/static/app
```

Gói `v2`: `cd firesmoke_deploy ; ..\.venv_firesmoke_v2\Scripts\python tests/run_tests.py` (24 test). Với video mẫu
`mau/03_giay_chay_bep…` gói phải báo **Nguy hiểm**, với `mau/02_nen_nhang_ban_tho…` phải **An toàn**.

---

## 6. Tài liệu

| Muốn biết | Xem |
|---|---|
| Báo cáo kỹ thuật đầy đủ | [FIRE_SMOKE_DETECT/README.md](FIRE_SMOKE_DETECT/README.md) |
| Nhật ký thí nghiệm, các nhận định và số liệu | `FIRE_SMOKE_DETECT/docs/04_experiment_log.md` |
| Thiết kế Tier 2 | `FIRE_SMOKE_DETECT/docs/21_thiet_ke_tier2.md` |
| Cài camera EZVIZ | `FIRE_SMOKE_DETECT/docs/12_camera_setup_report.md` |
| App FireWatch | `FIRE_SMOKE_DETECT/docs/19_bao_cao_app.md` |
| Slide và kịch bản Review 2 | `FIRE_SMOKE_DETECT/docs/review2/`, `FIRE_SMOKE_DETECT/docs/24_kich_ban_review2.md` |
