# FIRE_SMOKE_DETECT — Hệ thống cảnh báo cháy/khói đa cấp độ cho hộ gia đình

> Đồ án tốt nghiệp — *"Cảnh báo cháy đa cấp độ tại gia đình với kiến trúc phân tầng Camera – Server cục bộ"*.
> Camera IP EZVIZ CS-H1c (RTSP) → server AI cục bộ trong nhà (Tier 0 → Tier 1 → Tier 2) → 3 mức
> **An toàn / Nghi ngờ / Nguy hiểm** → ứng dụng web **FireWatch** + **Telegram**.
>
> README này là **báo cáo kỹ thuật tổng hợp** của toàn bộ thư mục dự án: cây thư mục, kỹ thuật dùng ở từng phần,
> cách kỹ thuật được hiện thực trong code, dữ liệu, kết quả đo, cách chạy, và đánh giá dưới góc nhìn chuyên gia
> (điểm mạnh, hạn chế, rủi ro, nợ kỹ thuật). Số liệu lấy từ `docs/04_experiment_log.md` và các thư mục `runs/eval/*`;
> trạng thái cập nhật tới **22/10/2026**.

---

## Mục lục

1. [Tóm tắt điều hành](#1-tóm-tắt-điều-hành)
2. [Bài toán và tiêu chí thành công](#2-bài-toán-và-tiêu-chí-thành-công)
3. [Kiến trúc hệ thống](#3-kiến-trúc-hệ-thống)
4. [Cây thư mục](#4-cây-thư-mục)
5. [Công nghệ sử dụng](#5-công-nghệ-sử-dụng)
6. [Chi tiết kỹ thuật từng thành phần](#6-chi-tiết-kỹ-thuật-từng-thành-phần)
   - 6.1 Thu nhận hình ảnh (camera) · 6.2 Tier 0 · 6.3 Tier 1 · 6.4 Tier 2 · 6.5 Bộ quyết định & chốt ·
     6.6 Backend v2 (gói của nhóm) · 6.7 App FireWatch · 6.8 Cảnh báo Telegram
7. [Dữ liệu](#7-dữ-liệu)
8. [Cấu hình](#8-cấu-hình)
9. [Đánh giá và kết quả thực nghiệm](#9-đánh-giá-và-kết-quả-thực-nghiệm)
10. [Cài đặt và chạy](#10-cài-đặt-và-chạy)
11. [Kiểm thử tự động](#11-kiểm-thử-tự-động)
12. [Phân tích chuyên gia](#12-phân-tích-chuyên-gia)
13. [Việc tồn đọng và hướng phát triển](#13-việc-tồn-đọng-và-hướng-phát-triển)
14. [Bản đồ tài liệu `docs/`](#14-bản-đồ-tài-liệu-docs)
15. [Các thư mục liên quan ngoài dự án](#15-các-thư-mục-liên-quan-ngoài-dự-án)

---

## 1. Tóm tắt điều hành

| Hạng mục | Trạng thái | Con số chính |
|---|---|---|
| Dữ liệu công khai (Bước 1–2) | ✅ Xong | 33.027 ảnh từ 3 nguồn (D-Fire, Home-fire, Indoor Fire Smoke) → train 24.621 / valid 2.050 / test 6.356 |
| Tier 0 — EdgeGate (Bước 3–5) | ✅ Xong · ⚠️ chưa tiết kiệm | Đánh thức YOLO ở 98–100% khung; giữ 100% box lửa; chậm hơn 32,5% (GPU) / 9,7% (CPU) so với chạy YOLO mọi khung |
| Tier 1 — YOLOv8n (Bước 6) | ✅ Xong | Test mAP50 0,812 (tập "sạch" 0,759), recall(lửa) 0,690; hồng ngoại thật chỉ 0,159 |
| Pipeline ban đêm (Bước 6b) | ✅ Đã thử · không thắng | `night_v1`/`night_v2` học thuộc 2 video hồng ngoại, không thay được model chính |
| Tier 2 — vệt + logic mờ (Bước 7–8) | ✅ Xong (S8 đóng 16/10) | Lô eval 23 video: phát hiện Nguy hiểm **14/14**, báo nhầm Nguy hiểm **2/9** (1/8 trên nhiễu quay mới), F1 **0,93** |
| App FireWatch + Telegram (Bước 9) | ✅ Code xong · ⚠️ chưa chạy với camera thật | 285 test pass; Telegram có ảnh, nút xác nhận, nhắc lại, lệnh điều khiển |
| Đánh giá toàn hệ thống (Bước 10) | 🟡 Phần lớn xong | Cohen's kappa 3 mức giữa 2 người gán chỉ đạt **0,38** (< 0,6); ở 2 mức đạt 1,00 |
| Zalo OA, thiết bị chấp hành (còi, ngắt gas/điện) | ⬜ Chưa làm | Mới có khung `NotImplementedError` |

**Đóng góp kỹ thuật chính** là Tier 2: thay vì tần số nhấp nháy (thiết kế ban đầu, đo được AUC ≈ 0,5–0,57), Tier 2
dùng **4 đặc trưng hành vi** đo trên từng "vệt" (kích thước, đổi hình dạng vùng sáng, mức lớn lên, dao động ánh
sáng cả cảnh), suy luận bằng **logic mờ Mamdani 15 luật**, rồi **xác nhận Nguy hiểm 2 s** và **chốt** đến khi người
xác nhận. Nhờ vậy nến bàn thờ, đèn LED, nắng, nhang, khói bếp và hơi nước không bị báo Nguy hiểm trong lô đánh giá.
Cái giá phải trả là Tier 2 báo chậm hơn: mốc Nguy hiểm đầu tiên có trung vị 18,7 s (cách so sánh kiểu AAIML: 2,7 s).

---

## 2. Bài toán và tiêu chí thành công

### 2.1 Bài toán

Camera an ninh gia đình phát hiện lửa/khói sớm, nhưng phải **không báo nhầm** với các nguồn sáng/khói phổ biến
trong nhà Việt Nam: **nhang và nến bàn thờ, đèn LED đỏ, nắng xuyên rèm, khói bếp, hơi nước, đèn dầu**. YOLO trả lời
được *"có gì giống lửa/khói ở đâu"*, nhưng không trả lời được *"thứ đó có nguy hiểm không"*. Ví dụ: ngọn nến là lửa thật.
Vì vậy hệ thống được chia tầng: tầng rẻ lọc khung, tầng YOLO định vị, tầng thời gian đánh giá hành vi.

**Ràng buộc phần cứng:** EZVIZ CS-H1c **không có chip AI**, chỉ phát luồng RTSP 1920×1080 ở 15 fps. Mọi xử lý chạy trên
máy chủ trong nhà (máy phát triển: Ryzen 7 8745HX, RTX 5060 Laptop, 16 GB RAM, Windows 11). Vì camera chỉ có 15 fps,
nhấp nháy đo được tối đa 7,5 Hz (giới hạn Nyquist).

### 2.2 Năm tiêu chí thành công (`docs/01_architecture.md`)

| # | Tiêu chí | Mục tiêu | Kết quả hiện tại |
|---|---|---|---|
| 1 | Recall toàn hệ thống (video lửa thật có cảnh báo) | 95–98% | 14/14 video lửa trong lô eval lên Nguy hiểm (n nhỏ) |
| 2 | Báo nhầm theo **từng loại** nhiễu | Báo cáo riêng | Có bảng theo loại; báo nhầm Nguy hiểm còn lại là đèn dầu/đèn cầy (qua luật K4) |
| 3 | Độ trễ end-to-end | Báo con số | **Chưa đo đúng**: mới có mốc "tính từ đầu video", chưa có mốc lúc châm lửa |
| 4 | Tỉ lệ khung phải chạy YOLO | Càng thấp càng tốt | 98–100% (Tier 0 chưa tiết kiệm) |
| 5 | Cohen's kappa 3 mức | ≥ 0,6 | Người–người 0,38 (**chưa đạt**); Tier 2 so với người gán 1 là 0,65 |

### 2.3 Định nghĩa 3 mức (`docs/02_dataset_protocol.md`)

| Mức | Nghĩa | Ví dụ |
|---|---|---|
| **An toàn** | Không cháy, hoặc nguồn lửa/nhiệt **có kiểm soát** | Nhang, nến/đèn dầu đặt yên, LED, nắng rèm, hơi nước |
| **Nghi ngờ** | Có dấu hiệu nhưng chưa đủ khẳng định | Lửa nhỏ mới bén, khói cuộn chưa lan |
| **Nguy hiểm** | Cháy thật đang phát triển | Lửa cỡ vừa/lớn chập chờn, đang to lên, làm cả phòng sáng tối |

> Quy ước then chốt: YOLO khoanh ngọn nến là `fire` là **đúng** ở mức khung hình. Quyết định "nến bàn thờ = An toàn"
> là việc của Tier 2, không phải của YOLO.

---

## 3. Kiến trúc hệ thống

### 3.1 Luồng xử lý một khung hình

```
Camera EZVIZ CS-H1c ── RTSP/TCP 1080p 15 fps ──►  RtspClient (giảm fps, tự nối lại)
                                                    │  worker: fit_width(640) — giữ tỉ lệ (~640×360)
                                                    ▼
┌──────────────── Tier 0 — EdgeGate (mọi khung, ~3–5 ms, mục tiêu KHÔNG BỎ SÓT) ────────────────┐
│ chuyển động (absdiff) · màu lửa YCbCr · màu khói HSV · nhấp nháy thô · CNN MobileNetV3-Small    │
│ gộp OR (min_branches_triggered = 1)  → triggered?                                               │
└───────────────┬────────────────────────────────────────────────────────────────────────────────┘
                │ chỉ khi triggered
                ▼
┌──────────────── Tier 1 — YOLOv8n (640, conf 0,25, ~7–12 ms GPU / 17–43 ms CPU) ────────────────┐
│ box fire / smoke + confidence                                                                   │
└───────────────┬────────────────────────────────────────────────────────────────────────────────┘
                │ detections (rỗng nếu Tier 0 ngủ) + KHUNG HÌNH (Tier 2 cần điểm ảnh)
                ▼
┌──────────────── Bộ quyết định (decision.backend) ───────────────────────────────────────────────┐
│ simple | assoc | tier2 (mặc định) | v2 (gói của nhóm qua HTTP)                                    │
│ Tier 2: tách vệt → 4 đặc trưng / cửa sổ 4 s → Mamdani 15 luật → điểm 0–100 → xác nhận Nguy hiểm 2 s│
└───────────────┬────────────────────────────────────────────────────────────────────────────────┘
                ▼
LatchingDecider — chốt Nguy hiểm đến khi người bấm "Đã kiểm tra – an toàn"; giữ Nghi ngờ 60 s
                ▼
FireWatch (SQLite, ảnh sự kiện, video kết quả, MJPEG) ── Telegram (ảnh + nút + nhắc lại 30 s)
```

Phần ghép các tầng nằm trong `src/firesmoke/cascade/pipeline.py`, hàm `CascadePipeline.process_frame`. Ba điểm cần lưu ý:

- **YOLO chỉ chạy khi Tier 0 đánh thức**, nhưng bộ quyết định **nhận mọi khung**, kể cả khi danh sách box rỗng.
  Nếu bỏ qua những khung này, tỉ lệ khung có lửa sẽ bị thổi phồng. Tier 2 còn cần cả khung hình để đo ánh sáng toàn cảnh.
- Pipeline **không tự gửi cảnh báo**. Nó chỉ gọi callback `on_alert` khi mức thay đổi.
- Mỗi tầng được đo thời gian riêng (`tier0_ms`, `tier1_ms`, `tier2_ms`). `get_stats()` trả về `wakeup_rate` và `compute_saved`.

### 3.2 Kiến trúc phần mềm FireWatch (2 tiến trình)

```
Trình duyệt / điện thoại ──HTTP (REST + MJPEG, poll 1 s)──►  scripts/run_app.py → FastAPI (127.0.0.1:8000)
                                                               │ đọc: SQLite, _live/latest.jpg, _live/status.json
                                                               │ ghi: _live/control-*.json (hàng đợi stop / set_ip / ack)
                                                               ▼ spawn qua "launcher" (tách khỏi cây tiến trình)
                                              scripts/run_pipeline.py --run-id N   (WORKER, tiến trình riêng)
                                              RtspClient → CascadePipeline → Recorder → Telegram (2 thread nền)
                                                               ▼
                       runs/detect/app/  firewatch.db · _live/ · <thời điểm>_<nguồn>/{annotated.mp4 | video/, events/, summary.json}
```

Web app **không xử lý video**. Nếu web app sập hoặc khởi động lại, việc giám sát vẫn tiếp tục.
Worker được tạo qua một tiến trình trung gian có cờ
`CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW | CREATE_BREAKAWAY_FROM_JOB` (nếu hệ điều hành từ chối cờ breakaway thì
thử lại không có cờ đó), nên lệnh "End process tree" trên web app không giết worker.

### 3.3 Backend v2 (hệ thống của nhóm) — chạy tách biệt

```
FireWatch worker ──(JPEG q90, POST /v1/cameras/{id}/frame?t=..&fps=15)──► firesmoke_deploy (127.0.0.1:8001, .venv_firesmoke_v2)
                 ◄──────── {muc, muc_chot, vet[], canh_bao} ───────────  MOG2 → YOLO26n → Tier 2 lai → Tier 3 YOLOE + CLIP
```

Hai codebase đều có package Python tên `firesmoke`, nên **không thể chạy chung một tiến trình**. Vì vậy FireWatch
gọi sang gói của nhóm qua HTTP. Xem mục 6.6.

---

## 4. Cây thư mục

```
FIRE_SMOKE_DETECT/
├── README.md                 ← tài liệu này
├── CLAUDE.md                 ← quy tắc làm việc với trợ lý AI (vùng sở hữu file, quy tắc dữ liệu tune/eval)
├── pyproject.toml            ← package "firesmoke" 0.1.0, Python ≥ 3.10, pytest pythonpath=src
├── requirements.txt          ← phụ thuộc (≥, không pin) — xem mục 5
├── .env                      ← BÍ MẬT: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, WANDB key (gitignore)
├── .gitignore                ← loại .venv, data, runs, *.pt, *.onnx, *.mp4, .env, configs/*.local.yaml
│
├── configs/                  ← MỌI tham số (code không hard-code số)
│   ├── app.yaml              ← app/worker/recorder + decision (simple|tier2|assoc|v2) + latch
│   ├── cascade.yaml          ← Tier 0 (ngưỡng 4 nhánh, gồm cả CNN) + Tier 1 (imgsz, iou)
│   ├── tier2_fuzzy.yaml      ← hàm thuộc + 15 luật Tier 2 (bản đang dùng)
│   ├── fuzzy_rules.yaml      ← thiết kế Tier 2 CŨ (Hz/spread/persistence) — giữ làm mốc so sánh
│   ├── camera.yaml           ← nguồn mặc định (webcam 0), fps, ring buffer, health check
│   ├── camera.local.yaml     ← BÍ MẬT: URL RTSP có mật khẩu (deep-merge đè camera.yaml)
│   ├── alert.yaml            ← Telegram (đang dùng) + Zalo/actuator (cấu hình cho phần chưa làm)
│   └── datasets.yaml         ← 3 nguồn dữ liệu, class_map (D-Fire NGƯỢC), danh mục hard negative
│
├── src/firesmoke/            ← package chính
│   ├── config.py             ← load_config(name): YAML + *.local.yaml (deep_merge)
│   ├── camera/               ← rtsp_client.py (RTSP/file/webcam, nối lại, looks_infrared, redact)
│   │                            discovery.py (quét LAN /24 tìm EZVIZ) · ring_buffer.py (clip trước/sau — chưa nối vào app)
│   ├── edge_gate/            ← TIER 0: frame_diff · color_mask · coarse_flicker · tiny_cnn (ONNX) · gate.py
│   ├── detection/            ← TIER 1: yolo_detector.py (bọc Ultralytics, Detection.area_ratio)
│   ├── temporal/             ← TIER 2: tracker.py (tách vệt) · features.py (SceneState + 4 đặc trưng)
│   │                            window.py (khung cũ, còn stub)
│   ├── fuzzy/                ← TIER 2: membership.py (trapmf/trimf) · rules.py · inference.py (Mamdani, centroid)
│   ├── decision/             ← base.py (Level, Decision, make_decider) · simple.py · assoc.py · tier2.py
│   │                            latch.py (chốt) · v2_remote.py (client HTTP gói nhóm)
│   ├── cascade/pipeline.py   ← ghép Tier 0 → 1 → bộ quyết định
│   ├── app/                  ← worker.py (vòng xử lý) · store.py (SQLite WAL) · catalog.py (model/video)
│   │                            recorder.py (tab "Quay video")
│   ├── server/               ← api.py (FastAPI, 19 endpoint) · static/ (index.html, app.js, app.css — JS thuần)
│   ├── alert/                ← telegram.py (ĐANG DÙNG) · zalo_client.py, manager.py, actuator.py (stub)
│   ├── data/                 ← convert · merge · split · gray · irsim (giả lập hồng ngoại) · night · stats
│   ├── evaluation/           ← metrics.py · system_eval.py (đánh giá mức video) · ablation.py, onfire_eval.py (stub)
│   └── utils/                ← logger.py, video_io.py (stub — code dùng logging/cv2 trực tiếp)
│
├── scripts/                  ← điểm chạy (argparse; chỉ điều phối, logic nằm ở src/)
│   ├── run_app.py · run_dashboard.py (alias) · run_pipeline.py (worker) · v2_server.py (bọc server nhóm)
│   ├── prepare_data.py · inspect_dataset.py · visualize_labels.py · extract_frames.py
│   ├── make_gray_dataset.py · build_night_dataset.py
│   ├── train_tiny_cnn.py · train_custom_cnn.py · quantize_int8.py
│   ├── run_edge_gate.py · tune_gate.py · ablate_tier0.py · benchmark_tier0.py
│   ├── train_yolo.py · eval_test_sets.py · eval_on_videos.py
│   ├── tier2_demo.py · tier2_tune.py · benchmark_fuzzy_vs_gbt.py · evaluate_system.py · compute_kappa.py
│   ├── find_camera.py · test_camera.py · telegram_setup.py
│   └── (stub) download_datasets.py · eval_yolo.py · evaluate.py · extract_temporal_features.py
│
├── tests/                    ← 22 file; 285 test pass (xem mục 11 — 2 file là script chạy tay)
├── docs/                     ← 23 tài liệu .md + 5 .docx + bài AAIML 2027 (xem mục 14)
│   └── superpowers/specs/    ← spec: pipeline đêm, IR-sim, app realtime + Telegram
│
├── DATA/                     ← ~342 nghìn file (KHÔNG commit)
│   ├── raw/ → interim/ → processed/{final, final_gray, final_irsim, night_v1, night_v2}
│   ├── positives/ (real_fire, real_fire_night) · hard_negatives/ (altar_night, red_led_light, ...)
│   ├── eval/nhieu_moi/ (8 video nhiễu quay 16/10) · eval/nhan_kappa/ (nhãn mù V01–V23)
│   ├── video_manifest.csv    ← NHÃN + LÔ (tune/eval) của 72 video tự quay — nguồn sự thật cho đánh giá
│   └── README.md
│
├── models/                   ← edge_gate/ (CNN Tier 0: .pt + ONNX FP32/INT8) · yolo/best.pt
├── weights/                  ← best(c).pt (YOLO26n "T_26n" của nhóm) · yolo26n.pt (COCO)
├── F(C)/F1, F(C)/F5          ← trọng số YOLO26m của bài AAIML 2027 (để so sánh)
├── runs/
│   ├── detect/               ← 3 lần train YOLO + thư mục dự đoán + app/ (firewatch.db, kết quả mỗi lần chạy)
│   └── eval/                 ← system_tune_* / system_eval_* (videos.csv, summary.md, timelines.json),
│                                tier0_ablation, tier0_benchmark_*.json, tier2_t1*, tier2_tune (cache đặc trưng),
│                                fuzzy_vs_gbt_*.json, summary.json (YOLO × 4 tập test)
├── logs/                     ← inspect/ (ảnh kiểm class_map), gate_tuning/raw_values.csv, train_tiny_cnn*/
├── wandb/                    ← 5 run (2 CNN, 3 YOLO), project firesmoke-tiny-cnn / firesmoke-yolo
├── notebooks/, web/dashboard/ ← chỉ có README (kế hoạch, chưa có nội dung)
├── Claude outputs/           ← bản cũ của docs/11
└── *.mp4, *.avi, yolov8n.pt  ← video thử (experiment6_cat_vung1.mp4 cháy bếp 15 phút, video137, posVideo2.871)
                                + trọng số COCO khởi tạo
```

---

## 5. Công nghệ sử dụng

| Lớp | Công nghệ | Dùng ở đâu, để làm gì |
|---|---|---|
| Ngôn ngữ | Python 3.12 (`.venv` riêng) | Toàn bộ; `requires-python >= 3.10` |
| Thị giác máy | OpenCV (`opencv-python`), NumPy | RTSP/FFmpeg, chuyển không gian màu YCbCr/HSV, absdiff, mask, resize, ghi mp4 `mp4v`, JPEG |
| Phát hiện vật thể | Ultralytics YOLOv8n (PyTorch 2.11 + CUDA 12.8) | Tier 1: box fire/smoke, train 50 epoch từ COCO |
| CNN nhẹ | torchvision MobileNetV3-Small (ImageNet) → ONNX → ONNX Runtime CPU | Nhánh CNN của Tier 0, input 96×96 |
| Lượng tử hoá | `onnxruntime.quantization` (dynamic / static / per-channel) | Thử INT8 → **bỏ** vì MobileNetV3 mất độ chính xác |
| Logic mờ | Tự cài bằng NumPy (Mamdani, trapmf/trimf, centroid 1001 điểm) | Tier 2. `scikit-fuzzy` có trong requirements nhưng engine không dùng |
| Học máy đối chứng | scikit-learn `GradientBoostingClassifier` | So sánh logic mờ với GBT (`benchmark_fuzzy_vs_gbt.py`) |
| Web | FastAPI + Uvicorn, HTML/CSS/JS thuần, MJPEG | App FireWatch, không phụ thuộc internet |
| Lưu trữ | SQLite (WAL) | Lần chạy, sự kiện, thống kê theo phút |
| Cảnh báo | Telegram Bot API qua `requests` (long-poll) | Ảnh cảnh báo, nút inline, lệnh `/status /anh /tamtat /bat /camera` |
| Theo dõi thí nghiệm | Weights & Biases (wandb), `python-dotenv` | Log train CNN/YOLO |
| Gán nhãn | Roboflow (xuất YOLO/đa giác → bbox) | 365 khung hồng ngoại tự quay |
| Kiểm thử | pytest, FastAPI TestClient, server/camera giả | 285 test, ~20 s, không cần GPU/camera/mạng |
| Gói nhóm (v2) | `.venv_firesmoke_v2`: torch 2.8 + ultralytics 8.4.170, YOLO26n, YOLOE-26l, CLIP ViT-L/14, MOG2 | Backend `v2`, chạy server riêng ở cổng 8001 |

---

## 6. Chi tiết kỹ thuật từng thành phần

### 6.1 Thu nhận hình ảnh — `src/firesmoke/camera/`

**`RtspClient`** đọc webcam (số), file video (đường dẫn) và RTSP (`rtsp://`) qua cùng một lớp:

| Kỹ thuật | Cách hiện thực |
|---|---|
| Ép RTSP qua TCP | Đặt `OPENCV_FFMPEG_CAPTURE_OPTIONS="rtsp_transport;tcp"` trước khi mở `cv2.VideoCapture(..., CAP_FFMPEG)` |
| Không treo khi rút mạng | `CAP_PROP_OPEN_TIMEOUT_MSEC` / `READ_TIMEOUT_MSEC` = `stale_frame_timeout_sec` (10 s) |
| Giảm độ trễ | `CAP_PROP_BUFFERSIZE = 1` |
| Tự nối lại | `_connect_with_retry`: thử vô hạn (mặc định), mỗi lần cách **5 s cố định** (không tăng dần) |
| Giảm fps nguồn trực tiếp | Vẫn `read()` mọi khung để xả hàng đợi, nhưng chỉ trả khung khi `now >= next_due` (theo đồng hồ, không bù khung bị trễ) |
| Giảm fps file | Bỏ khung theo chỉ số (`step = round(src_fps / target_fps)`). Timestamp lấy theo **thời gian trong video**, nên đặc trưng Tier 2 đúng dù file được đọc nhanh hay chậm |
| Nhận diện hồng ngoại | `looks_infrared`: lấy mẫu `frame[::8, ::8]`, tính trung bình `|B−G|` và `|G−R|`; nếu nhỏ hơn 3,0 thì coi là ảnh xám (hồng ngoại) |
| Che mật khẩu | `redact()` → `rtsp://user:***@host`; xử lý được cả mật khẩu chứa `@` |

**`discovery.py`** tìm lại IP camera khi DHCP đổi địa chỉ:
1. Quét mạng /24 bằng 100 luồng, thử các cổng 554/8000/9010 (timeout 0,35 s).
2. Với mỗi IP ứng viên, ghép vào URL RTSP đã lưu và **xác minh bằng cách đọc thật 1 khung**.
3. Ghi IP mới vào `camera.local.yaml`, giữ nguyên mật khẩu.

**`ring_buffer.py`** gồm `RingBuffer` (giữ 4 s trước sự kiện, tối đa 150 khung ≈ 110 MB) và `TriggeredClipRecorder`
(ghi thêm 6 s sau sự kiện). Cả hai đã có 8 test **nhưng chưa được nối vào app**. Hiện Telegram chỉ gửi ảnh, chưa gửi clip.

### 6.2 Tier 0 — EdgeGate (`src/firesmoke/edge_gate/`)

**Triết lý:** "thà đánh thức nhầm còn hơn bỏ sót". Mục tiêu recall ≈ 0,99; việc loại nhiễu để cho Tier 2.

| Nhánh | File | Công thức | Ngưỡng (`cascade.yaml`) |
|---|---|---|---|
| Chuyển động | `frame_diff.py` | `absdiff(gray_t, gray_{t-1}) > 25` → tỉ lệ điểm ảnh thay đổi | ≥ 1% khung |
| Màu lửa | `color_mask.py` | YCbCr: `Y ≥ 150 ∧ Cb ≤ 100 ∧ Cr ≥ 150` | ≥ 1% khung |
| Màu khói | `color_mask.py` | HSV: `80 ≤ V ≤ 220 ∧ S ≤ 60` (xám/trắng) | ≥ 2% khung |
| Nhấp nháy thô | `coarse_flicker.py` | Đếm số lần đổi dấu của đạo hàm độ sáng trung bình trong 15 khung → `Hz = đổi_dấu / (2 · thời_lượng)` | 1–15 Hz |
| CNN nhỏ | `tiny_cnn.py` | MobileNetV3-Small ONNX FP32, 96×96, chuẩn hoá ImageNet → softmax → `P(fire)+P(smoke)` | ≥ 0,35 |

Hai mask màu được gộp thành **một** nhánh. Kết quả cuối là `triggered = (số nhánh bật) ≥ min_branches_triggered = 1`,
tức là phép **OR**. CNN chạy ở **mọi khung**, không bị bỏ qua khi các nhánh rẻ đã bật.

**Huấn luyện CNN** (`scripts/train_tiny_cnn.py`):
- Dữ liệu: crop 96×96 từ bbox (lớp fire/smoke) và crop nền ngẫu nhiên tránh box (lớp negative). Train 55.643 crop, valid 4.673 crop.
- Tham số train: `Adam lr 1e-4`, CrossEntropy, 30 epoch, lật ngang 50%. Valid gieo seed cố định để so sánh công bằng FP32 với INT8.
- Hàm tiền xử lý `preprocess_frame` dùng chung cho train và suy luận, tránh lệch BGR/RGB.

| Model | Tham số | R(fire) | R(smoke) | R(neg) | ms/khung (ORT CPU) |
|---|---|---|---|---|---|
| **MobileNetV3-Small** (đang dùng) | 1.520.931 | 0,987 | 0,970 | 0,984 | 0,40 |
| CNN tự thiết kế (4 khối Conv-BN-ReLU, 79.683 tham số) | 79.683 | 0,982 | 0,909 | 0,939 | 0,15 |

**INT8** (`scripts/quantize_int8.py`): khi lượng tử hoá, MobileNetV3 **mất hoàn toàn độ chính xác**: recall(fire+smoke)
từ 0,978 còn 0,003–0,005 với cả 3 cách (dynamic, dynamic + per-channel, static với 300 ảnh hiệu chuẩn). Bản INT8 còn chạy
chậm hơn (0,72–3,60 ms so với 0,40 ms). Theo `docs/11`, nguyên nhân là phân bố trọng số bất thường ở 2 lớp Conv đầu
sau khi gộp BN. CNN tự thiết kế lượng tử hoá vẫn giữ độ chính xác (0,944) nhưng cũng chậm hơn. **Quyết định: giữ FP32.**

**Kết quả thực tế** (mục 9.3): trên dữ liệu đã quay, nhánh màu khói bật ở 94% khung và nhánh nhấp nháy ở 92% khung.
Kết quả là Tier 0 đánh thức YOLO ở 98–100% khung, nên chưa đem lại tiết kiệm.

### 6.3 Tier 1 — YOLOv8n (`src/firesmoke/detection/`, `scripts/train_yolo.py`)

- `YoloDetector` bọc `ultralytics.YOLO.predict(conf=0.25, iou=0.45, imgsz=640)` và trả về danh sách `Detection(cls_name, confidence, bbox_xyxy)`.
  `area_ratio()` chuẩn hoá diện tích box theo khung, nên không phụ thuộc độ phân giải.
- **Huấn luyện:** khởi tạo từ `yolov8n.pt` (COCO), 50 epoch, imgsz 640, batch 16, `patience 20`, `seed 0`, `deterministic=True`, augment mặc định của Ultralytics.
  - `train_yolo.py` kiểm tra dữ liệu trước khi train (preflight), cho phép resume và nối tiếp wandb run, đánh giá `best.pt` trên val và test.
  - Kết quả được ghi vào `metrics_summary.json`, và tự điền một dòng vào `docs/04`.
  - Chỉ số ưu tiên là **recall(fire)** hơn mAP.
- **Model chính:** `runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt` (`recommended_model` trong `app.yaml`).

| Tập | mAP50 | mAP50-95 | R(fire) | R(smoke) |
|---|---|---|---|---|
| Valid (2.050) | 0,904 | 0,588 | 0,874 | 0,804 |
| Test đầy đủ (6.356) | **0,812** | 0,482 | **0,690** | 0,768 |
| Test "sạch" (2.895 — bỏ ảnh gần trùng train, dHash) | 0,759 | — | 0,620 | 0,739 |
| Test ảnh xám (6.356) | 0,568 | — | 0,312 | 0,695 |
| **Hồng ngoại thật** (117 khung, 69 box lửa, 1 video) | 0,121 | — | **0,159** | 0,083 |

**Pipeline ban đêm** (`src/firesmoke/data/{gray,irsim,night}.py`, `scripts/build_night_dataset.py`, `docs/18`):

1. **Ảnh xám** (`final_gray`): chuyển toàn bộ 33.027 ảnh sang xám, giữ nguyên nhãn.
2. **IR-sim** (`final_irsim`): giả lập ảnh hồng ngoại dựa trên số đo từ ảnh hồng ngoại thật, theo 4 bước:
   - chỉnh độ sáng và tương phản;
   - làm tối rìa ảnh;
   - thêm nhiễu Gaussian (σ 12–19, tỉ lệ theo kích thước ảnh);
   - "lõi lửa cháy trắng" trong box lửa: chọn 25–50% điểm sáng nhất, làm mờ Gaussian rồi đè trắng.

   Ảnh được tạo lại y hệt nhờ gieo seed theo `crc32(tên file)`.
3. **Ảnh hồng ngoại thật**: 365 khung từ 4 video EZVIZ, gán nhãn bằng Roboflow (210 box lửa, 112 box khói).
   - Chia **theo video** để tránh rò rỉ giữa các khung gần giống nhau.
   - Ảnh hồng ngoại được lặp ×10 trong file danh sách `.txt` của Ultralytics.
   - Kết quả là 2 bộ dữ liệu `night_v1` (màu + xám + IR) và `night_v2` (màu + IR-sim + IR), mỗi bộ có 51.202 ảnh train.

Kết quả: cả hai model **học thuộc 2 video hồng ngoại** (R(fire) 0,80–0,88 trên khung đã học, nhưng chỉ 0,09–0,11 trên
video mới) và trượt tiêu chí S2. `night_v2` thấy lửa tốt hơn ở 4 video vườn đêm (0,932 so với 0,489), nhưng lại gọi
nến và LED hồng ngoại là `fire`, làm báo nhầm tăng ở mọi bộ quyết định. **Vì vậy vẫn giữ yolov8n gốc.**

**Các so sánh khác:**
- Thử `imgsz` 800/960 khi suy luận: không cải thiện. Báo nhầm nắng rèm tăng 5,5 lần, tốc độ chậm hơn 41–73%. Giữ 640.
- YOLO26m của bài AAIML (F1, F5): đều kém hơn trên dữ liệu của dự án, và chậm hơn 6–9 lần trên CPU.
- YOLO26n của nhóm (`best(c).pt`): mAP50 test chỉ 0,657.

### 6.4 Tier 2 — vệt + đặc trưng hành vi + logic mờ

Tier 2 được thiết kế lại từ số đo, không theo giả định ban đầu. Thiết kế chi tiết ở `docs/21_thiet_ke_tier2.md`, số liệu ở `docs/04` (T1, T1b).

| Giả định ban đầu | Số đo (AUC lửa vs nến) | Quyết định |
|---|---|---|
| Tần số nhấp nháy 1–15 Hz (FFT) | 0,57 — nến cũng nhấp nháy | **Bỏ** |
| Tốc độ lan rộng trong 4 s | 0,51 — box YOLO dao động ±6%/s | Đổi thành "đã từng to lên" |
| Độ bền vững | 0,39 — nến bền hơn lửa | Chỉ dùng để xác nhận vệt |
| Biên độ sáng trong box | Hỏng ở hồng ngoại (lửa bão hoà 255) | Đổi thành **đổi hình dạng** vùng sáng |
| — | Kích thước box: AUC ≈ 1,0 theo video | Đầu vào chính |
| — | Dao động sáng cả khung: lửa 2,0%, nến 0,25% | Đầu vào phụ cho đám cháy lớn |

Ba hàm cũ (`compute_flicker_frequency`, `compute_spread_rate`, `compute_persistence`) vẫn để lại trong
`temporal/features.py` cùng cấu hình `fuzzy_rules.yaml` để làm mốc so sánh trong báo cáo.

#### 6.4.1 Tách vệt — `temporal/tracker.py` (ByteTrack đơn giản hoá, theo bài AAIML 2027)

- **Nối box vào vệt:** box mới được nối vào một vệt cũ nếu cùng lớp **và** thoả một trong hai điều kiện:
  - `IoU ≥ 0,1`, **hoặc**
  - khoảng cách hai tâm `< 0,5 × cạnh lớn nhất của 2 box`.

  Việc ghép là tham lam, một-một, ưu tiên cặp có IoU cao hơn.
- **Làm mượt vị trí:** `box = 0,6·box_mới + 0,4·box_cũ`.
- **Vòng đời vệt:**
  - Xác nhận khi có ≥ 3 box trong 1 s.
  - Đóng sau 3 s không thấy box.
  - Giữ lịch sử mẫu 120 s.
  - Khung không có box vẫn được ghi một mẫu `detected=False`.

#### 6.4.2 Bốn đặc trưng — `temporal/features.py` (cửa sổ 4 s, tính mỗi 0,5 s)

| Ký hiệu | Đặc trưng | Công thức |
|---|---|---|
| K | `kich_thuoc` (% khung) | trung vị diện tích box trong 4 s × 100 |
| H | `doi_hinh_dang` (0–1) | `1 − |m_t ∧ m_{t−1}| / |m_t ∨ m_{t−1}|` trên mask sáng (`max(B,G,R) ≥ 220`) trong ROI = box nới rộng 20%, lấy trung vị trong 4 s. Bỏ các khung "chuyển cảnh" |
| L | `lon_len` (log₂ ≥ 0) | `max log2(diện_tích_hiện_tại / diện_tích_4s_đầu)` của vệt. Với vệt lửa còn lấy max với sự lớn lên của **tổng diện tích lửa cả khung** so với 20 s trước, để bù khi vệt bị đứt |
| C | `dao_dong_canh` (%) | `std(y − xu_hướng_tuyến_tính(y)) / mean(y) × 100`, với y = độ sáng trung bình cả khung trong 4 s (bỏ khung chuyển cảnh) |
| — | `loi_sang` (phụ) | tỉ lệ điểm ảnh ≥ 220 trong box; chỉ dùng để chọn bộ luật |

**`SceneState`** (dùng chung cho mọi vệt, cập nhật ở mọi khung kể cả khi Tier 0 ngủ):
- Xác định chế độ camera `mau`/`ir` bằng cách bỏ phiếu `looks_infrared` trong 2 s gần nhất.
- Đánh dấu "chuyển cảnh" trong 1 s khi đổi giữa hồng ngoại và màu, hoặc khi độ sáng cả khung nhảy hơn 25.

#### 6.4.3 Hệ mờ Mamdani — `fuzzy/` + `configs/tier2_fuzzy.yaml`

- **Mờ hoá:** hàm thuộc dạng thang `trapmf` và tam giác `trimf`. Riêng biến H có **hai bộ hàm thuộc** cho chế độ màu và chế độ hồng ngoại.
- **Suy luận:** AND dùng `min` × trọng số; cắt tập đầu ra bằng `fmin`; tổng hợp bằng `fmax`.
- **Giải mờ:** trọng tâm (centroid) trên 1001 điểm, miền 0–100.
- **Phân mức:** `≤ 35` → An toàn, `≤ 70` → Nghi ngờ, còn lại → Nguy hiểm.
- **Không luật nào kích hoạt:** trả **50 (Nghi ngờ)** chứ không trả An toàn, và ghi log cảnh báo.
- **Kiểm tra cấu hình:** gõ sai tên biến hoặc tên tập sẽ bị báo lỗi ngay khi nạp.

Hàm thuộc (giá trị thật trong YAML):

| Biến | Tập | Tham số |
|---|---|---|
| K [0,100] | nho / vua / lon | trap[0,0,1,2.5] · tri[1.5,4,9] · trap[6,10,100,100] |
| H màu [0,1] | on_dinh / bien_dong | trap[0,0,0.12,0.22] · trap[0.18,0.30,1,1] |
| H hồng ngoại | on_dinh / bien_dong | trap[0,0,0.075,0.15] · trap[0.12,0.225,1,1] (nới ×1,5 ở S7) |
| L [0,10] | khong / dang_lon | trap[0,0,0.6,1.0] · trap[0.9,1.4,10,10] |
| C [0,100] | thap / cao / rat_cao | trap[0,0,0.6,1.1] · trap[0.9,1.5,100,100] · trap[3,5,100,100] |
| Đầu ra `rui_ro` | safe / suspicious / danger | trap[0,0,20,40] · tri[30,50,70] · trap[60,80,100,100] |

**Bộ luật (15 luật = 11 cho vệt lửa + 4 cho vệt khói):**

| ID | NẾU | THÌ | Ý nghĩa |
|---|---|---|---|
| R1 | K nhỏ ∧ H ổn định ∧ L không | An toàn | giống nến/đèn |
| R2 | K nhỏ ∧ H biến động | Nghi ngờ | lửa mới bén |
| R3 | K nhỏ ∧ L đang lớn | Nghi ngờ | nhỏ nhưng đang to lên |
| R4 | K vừa ∧ H ổn định ∧ L không ∧ C thấp | Nghi ngờ | nến cạnh đèn |
| R5 | K vừa ∧ H biến động | Nguy hiểm | đám cháy cỡ vừa |
| R6 | K vừa ∧ L đang lớn | Nguy hiểm | |
| R7 | K lớn ∧ H biến động | Nguy hiểm | |
| R8 | K lớn ∧ C cao | Nguy hiểm | cả phòng sáng tối |
| R9 | K lớn ∧ L đang lớn | Nguy hiểm | |
| R10 | K lớn ∧ H ổn định ∧ L không ∧ C thấp | Nghi ngờ | đèn/nắng đứng yên |
| R11 | K vừa ∧ H ổn định ∧ L không ∧ C cao | Nguy hiểm | lấp tổ hợp chưa có luật (thêm 13/10) |
| K1 | H ổn định ∧ L không | An toàn | khói/quầng sáng đứng yên |
| K2 | H biến động | Nghi ngờ | khói cuộn |
| K3 | L đang lớn | Nghi ngờ | khói lan |
| K4 | K lớn ∧ C rất cao | Nguy hiểm | YOLO khoanh cả đám cháy thành 1 box khói (thêm ở S7) |

**Chọn bộ luật cho từng vệt** (`rule_set_for_track`):
- Vệt lớp `fire` dùng bộ luật **lửa**.
- Vệt lớp `smoke` ở chế độ hồng ngoại có `loi_sang ≥ 0,3` cũng dùng bộ luật **lửa**. Lý do: ở hồng ngoại YOLO gọi nến là `smoke`; lõi sáng của nến IR đo được 0,62–0,88, còn khói thật của đám cháy có trung vị 0,21–0,26.
- Các vệt còn lại dùng bộ luật **khói**.

Test `test_every_term_combination_is_covered` duyệt mọi tổ hợp tập mờ để bảo đảm không có tổ hợp nào bị bỏ trống luật.

#### 6.4.4 Từ điểm vệt đến mức của khung — `decision/tier2.py`

`Tier2Judge` được tách riêng khỏi `Tier2Decider`, để `tier2_tune.py` và `benchmark_fuzzy_vs_gbt.py` **phát lại bằng đúng
code của app** trên đặc trưng đã lưu cache. Mỗi lượt thử cấu hình chỉ mất vài giây thay vì 15 phút.

- **Chống nhiễu:** một vệt bị đánh giá Nguy hiểm phải giữ **liên tục ≥ 2 s** (`danger_confirm_sec`) mới được báo
  Nguy hiểm. Trong lúc chờ, nó được báo là Nghi ngờ kèm ghi chú "chờ xác nhận". Lý do: Nguy hiểm sẽ bị chốt, nên chỉ
  một cửa sổ nhiễu cũng có thể thành báo động vĩnh viễn.
- **Mức của khung** = vệt có `(mức, điểm)` cao nhất.
- **Kết quả trả về:**
  - Có vệt đã xác nhận nhưng chưa đủ 4 s dữ liệu → trả `None` ("chưa đủ thông tin", khác với An toàn).
  - Không có vệt nào → An toàn.
- **Giải thích được:** `reason` ghi rõ điểm, vệt, giá trị đặc trưng và luật đã kích hoạt. Ví dụ:
  `"Nguy hiểm 82/100 · vệt #3 (vùng lửa, màu): cỡ vừa (4.8% khung), hình dạng chập chờn (0.41) · luật R5"`.
  Chuỗi này được hiển thị trên app và gửi kèm Telegram.
- **Độ trễ tối thiểu theo thiết kế** ≈ 6 s: 4 s dữ liệu (tính từ box đầu tiên của vệt, đã bao gồm thời gian xác nhận
  vệt) + 2 s xác nhận Nguy hiểm.

### 6.5 Bộ quyết định & chốt — `src/firesmoke/decision/`

Chọn bộ quyết định bằng `decision.backend` trong `configs/app.yaml`; `make_decider()` dựng đúng lớp.
Giao diện chung (`docs/CONTRACT.md`): `Decider.update(timestamp, detections, frame=None) -> Decision | None`.

| | `simple` (tạm) | `assoc` (mốc so sánh kiểu AAIML) | **`tier2`** (đề xuất) | `v2` (gói của nhóm) |
|---|---|---|---|---|
| Số mức | 3 | 2 (An toàn / Nguy hiểm) | 3 | 4 → quy về 3 |
| Cơ chế | Trong cửa sổ 4 s: tỉ lệ khung có lửa **hoặc** có khói ≥ 30% → Nghi ngờ; tỉ lệ khung có lửa ≥ 60% giữ liên tục 4 s → Nguy hiểm; hạ mức sau 8 s | Vệt có ≥ 3 box `fire` conf ≥ 0,4 trong 1 s → báo, giữ 3 s | Vệt + 4 đặc trưng + Mamdani + xác nhận 2 s | MOG2 → YOLO26n (conf 0,03) → Tier 2 lai → Tier 3 ngữ cảnh đồ vật |
| Dùng khung hình | không | chỉ lấy kích thước | có (mask, độ sáng, chế độ camera) | có (gửi JPEG) |
| Chốt | `LatchingDecider` | `LatchingDecider` | `LatchingDecider` | gói tự chốt (không bọc 2 lần) |

**`LatchingDecider`** (`latch.py`) bọc ngoài mọi backend:
- **Nguy hiểm được chốt** đến khi có `ack()` (nút "Đã kiểm tra – an toàn" trên web hoặc trên Telegram). Mất camera giữa chừng vẫn giữ chốt.
- **Nghi ngờ** không bị chốt, nhưng chỉ hạ mức sau **60 s** không thấy box nào.
- Nếu sau `ack()` lửa vẫn còn, hệ thống báo lại ngay.

### 6.6 Backend v2 — gói `firesmoke_deploy` của nhóm (`decision/v2_remote.py`, `scripts/v2_server.py`)

- **Môi trường riêng:** gói chạy trong venv riêng `../.venv_firesmoke_v2` (torch 2.8 cu128 cho RTX 50xx), mở server FastAPI ở `127.0.0.1:8001`.
- **Không sửa gói:** README của gói cấm sửa code; mỗi file có SHA-256 ghi trong `BUILD_INFO.json`. Phiên bản hiện tại 1.1, build 19/10.
- **Ghi đè cấu hình không đụng vào gói:**
  - `scripts/v2_server.py` trộn (deep-merge) `settings_overrides` và `tier3_overrides` từ `app.yaml` vào cấu hình của gói.
  - Sau đó nó thay hàm `firesmoke.pipeline.load_settings` bằng hàm trả về cấu hình đã trộn, rồi mới chạy uvicorn.
  - Hiện đang ghi đè: quét đồ vật mỗi 1 s thay vì 10 s.
- **Tự khởi động server:** hàm `ensure_server` (cấp module trong `v2_remote.py`) gọi `/health`. Nếu server chưa chạy thì
  `Popen` server với timeout 180 s. Nếu cấu hình ghi đè đã thay đổi thì khởi động lại, nhưng chỉ với server do chính
  FireWatch bật, và **không** khởi động lại khi có camera khác đang dùng.
- **Quy đổi 4 mức → 3 mức:** `{an_toan, theo_doi} → An toàn`, `nghi_ngo → Nghi ngờ`, `nguy_hiem → Nguy hiểm`.
- **Lời gọi HTTP:**
  - Gửi khung: `POST /v1/cameras/{id}/frame`.
  - Xác nhận và điều khiển camera: `POST .../xac_nhan`, `POST .../reset`, `DELETE /v1/cameras/{id}`.
- **Vẽ box:** box do gói trả về được dùng thay cho YOLO của FireWatch (`own_detections`).
  Lưu ý: trường `confidence` của các box này là **điểm rủi ro mờ / 100**, không phải điểm YOLO.

### 6.7 App FireWatch (`src/firesmoke/app/`, `src/firesmoke/server/`)

**Worker** (`app/worker.py`, chạy bằng `scripts/run_pipeline.py`):
- **Một luồng đồng bộ duy nhất**: đọc khung → thu về rộng 640 (giữ tỉ lệ) → `process_frame` → vẽ box và ghi mp4 →
  ghi sự kiện, ảnh, SQLite → `latest.jpg` cho MJPEG → `status.json` mỗi 0,5 s.
- **Kênh lệnh qua file:** mỗi lệnh `stop`, `set_ip`, `ack` là một file `control-<thời điểm ns>-<luồng>.json` (hàng đợi,
  lệnh sau không ghi đè lệnh trước), ghi nguyên tử bằng `os.replace` và tự thử lại khi gặp khoá file trên Windows.
  Worker kiểm tra mỗi 0,5 s, lấy lệnh cũ nhất của lần chạy hiện tại rồi xoá; lệnh của lần chạy cũ bị bỏ.
- **Phiên giám sát trực tiếp:** khi mất camera, worker ghi sự kiện `camera_lost`, gửi Telegram "MẤT CAMERA", rồi tự dò
  camera trên mạng. Nếu thấy camera ở IP mới thì tự chuyển sang IP đó; nếu không thấy thì thử lại sau 60 s.
  Video kết quả được cắt thành file theo từng giờ.
- **Bảo vệ mật khẩu camera:** URL RTSP đầy đủ chỉ truyền qua biến môi trường `FIRESMOKE_SOURCE`.
  Cơ sở dữ liệu, log và API chỉ chứa URL đã che mật khẩu.

**Store** (`store.py`) — SQLite chế độ WAL. Mỗi tiến trình có một kết nối riêng, và `RLock` bảo vệ khi nhiều luồng dùng chung.
- `runs` (lần chạy: loại, nguồn đã che mật khẩu, model, bộ quyết định, fps, độ trễ, trạng thái, pid)
- `events` (mức, thời điểm, tỉ lệ lửa/khói, ảnh, ghi chú)
- `minute_stats` (số khung có lửa/khói theo phút, dùng cho biểu đồ)

**API** (`server/api.py`, FastAPI, cổng 8000) — các nhóm endpoint:

| Nhóm | Endpoint |
|---|---|
| Danh mục | `GET /api/models`, `GET /api/videos`, `GET /api/camera` |
| Camera | `POST /api/camera/test` (kiểm tra IP trong LAN + đọc thử RTSP), `POST /api/camera/discover` |
| Lần chạy | `POST /api/runs`, `GET /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/stop[?force]`, `.../camera`, `.../ack`, `.../open` (chỉ cho localhost) |
| Trạng thái/hình | `GET /api/status` (giao diện poll mỗi 1 s), `GET /api/stream.mjpg` |
| Quay video | `GET /api/record`, `POST /api/record/start`, `POST /api/record/stop`, `GET /api/record/stream.mjpg` |
| Tệp | `GET /api/files/{path}` (chỉ ảnh/JSON trong `runs/detect/app`, chặn path traversal) |

**Giao diện** (`server/static/`): HTML/CSS/JS thuần, tiếng Việt, gồm 4 tab: *Kiểm thử video*, *Giám sát trực tiếp*,
*Lịch sử*, *Quay video*. Mọi chuỗi động đi qua `esc()` để chống XSS. Mỗi lúc chỉ có **1 lần chạy** (trả 409 nếu đã có lần chạy khác).

### 6.8 Cảnh báo Telegram (`src/firesmoke/alert/telegram.py`)

| Sự kiện | Hành vi |
|---|---|
| **Nguy hiểm** | Gửi ảnh có box kèm 2 nút: *Đã xem* (dừng nhắc lại) và *An toàn — bỏ chốt* (gửi `ack`). Nhắc lại mỗi **30 s** cho đến khi có người phản hồi. `/tamtat` **không** tắt được cảnh báo này |
| **Nghi ngờ** | Gửi 1 ảnh, sau đó nghỉ (cooldown) 120 s. Bị chặn khi đang `/tamtat` |
| Mất / có lại camera, dừng giám sát | Luôn gửi, không tắt được |
| Lệnh | `/status`, `/anh` (ảnh mới nhất), `/tamtat <phút>`, `/bat`, `/camera <IP>` — chỉ nhận lệnh từ đúng `chat_id` đã cấu hình |

**Cách hiện thực:**
- Hàng đợi gửi tin chạy trên một thread riêng, và lệnh được long-poll trên một thread khác, nên **không chặn vòng xử lý ảnh**.
- Khi gặp lỗi mạng, HTTP 429 hoặc 5xx, hệ thống thử lại sau 2, 5, rồi 15 s.
- Token không bao giờ xuất hiện trong log lỗi (có test kiểm tra điều này).
- Token và `chat_id` nằm trong `.env`. Có thể kiểm tra cấu hình bằng `scripts/telegram_setup.py`.

**Chưa làm:** `zalo_client.py`, `manager.py` (chống trùng lặp, tự nâng mức) và `actuator.py` (còi, van gas, ngắt điện
qua GPIO) mới chỉ là khung `NotImplementedError`. Các khoá `zalo`, `actuators`, `templates`, `notification_rules` trong
`configs/alert.yaml` hiện chưa có tác dụng. Zalo OA cần xác thực doanh nghiệp nên đã được thay bằng Telegram.

---

## 7. Dữ liệu

### 7.1 Dữ liệu ảnh công khai (Tier 0, Tier 1)

| Nguồn | Ảnh | Box fire / smoke | Ảnh nền | Chia sẵn | Ghi chú |
|---|---|---|---|---|---|
| Indoor Fire Smoke (Zenodo 15826133) | 5.000 | 3.592 / 3.343 | 0 | 3.500 / 750 / 750 | CC-BY-4.0; có ảnh dính watermark; gán nhãn "smoke" cho cả hơi nước và khói nhang |
| Home-fire (PengBo0, YOLO-HF) | 6.500 | 4.838 / 3.140 | 135 | 3.900 / 1.300 / 1.300 | Ảnh trích từ khoảng 400 video, không kèm thông tin video gốc |
| D-Fire (de Venâncio 2022) | 21.527 | 14.692 / 11.865 | 9.838 | 17.221 / — / 4.306 | **Mã lớp ngược** (0 = smoke); không có tập valid |
| MS-FSDB | — | — | — | — | Loại (giấy phép chưa rõ) |
| **Tổng** | **33.027** | 23.122 / 18.348 | 9.973 | 24.621 / 2.050 / 6.356 | lớp gộp: `fire = 0`, `smoke = 1` |

**Pipeline** (`scripts/prepare_data.py`):
1. `convert`: remap mã lớp theo `class_map` của từng nguồn.
2. `merge` vào `DATA/processed/final/`: đổi tên thành `nguồn__tên` để truy vết, sau đó sinh `data.yaml` và kiểm tra trùng tên file giữa các split.

**Các quyết định có chủ đích:**
- **Không chia lại ngẫu nhiên.** Không có thông tin video gốc để gom nhóm, nên giữ cách chia gốc của tác giả.
- **Không đưa video nhiễu tự quay vào train YOLO làm ảnh nền.** Lý do là mâu thuẫn nhãn: dữ liệu công khai gán nhang và hơi nước là "smoke". Video nhiễu chỉ dùng để đánh giá và chỉnh Tier 2.
- **Kiểm tra lớp D-Fire bằng 2 cách:** đếm số box khớp README của tác giả, và vẽ box lên ảnh xem bằng mắt (`inspect_dataset.py`).

### 7.2 Video tự quay — `DATA/video_manifest.csv` (nguồn sự thật cho đánh giá hệ thống)

72 video, tổng khoảng 64,7 phút. 63 video `usable=1`. Có **46 video An toàn** và **26 video Nguy hiểm**. Chia lô: **tune 41 · eval 23** · chưa gán lô 8.

| Nhóm | Số video | Lô | Thiết bị |
|---|---|---|---|
| Lửa thật ban ngày (đốt rác, `dot_lua_ban_ngay`) + giấy cháy 05–11 | 17 | tune 10 / eval 7 | điện thoại 30 fps, EZVIZ |
| Lửa thật ban đêm (EZVIZ cũ 10 fps; vườn đêm 01–04; giấy hồng ngoại 12–14) | 9 | tune 2 / eval 7 | EZVIZ |
| Bàn thờ ban đêm: nến, nhang, LED màu (09/10) | 18 | tune | EZVIZ 15 fps |
| Nhang ngày, khói bếp, hơi nước, nắng rèm, LED đỏ | 3 / 2 / 2 / 1 / 1 | tune | điện thoại |
| Đèn dầu (2 cầm tay sát camera + `Den_cay` đặt yên) | 3 | tune 2 / eval 1 | EZVIZ, điện thoại |
| **Nhiễu mới 16/10**: đèn cầy IR ×3, đèn cầy màu, LED đỏ IR ×2, LED đỏ màu, đèn flash | 8 | **eval** | EZVIZ (tab Quay video) |

**Quy tắc chống "tự chấm bài mình"** (`CLAUDE.md`, `docs/21` mục 9):
- Chỉ chỉnh ngưỡng trên lô `split=tune`.
- Lô `eval` chỉ chạy **một lần** (bước S8), không chỉnh gì sau đó.
- Video mới phải được gán lô **trước** khi chạy.
- 8 video nhiễu mới được quay **sau khi** cấu hình đã đóng băng, nên con số báo nhầm trên chúng độc lập với cả Tier 2 lẫn gói v2.

---

## 8. Cấu hình

| File | Khoá chính (giá trị hiện tại) |
|---|---|
| `app.yaml` → `app` | `host 127.0.0.1`, `port 8000`, `output_dir runs/detect/app`, `model_path ""` (rỗng thì dùng `recommended_model`) |
| `app.yaml` → `worker` | `target_fps 20`, `preview_fps 20`, `width 640`, `conf_threshold 0.25`, `use_tiny_cnn true`, `lost_retry_sec 60` |
| `app.yaml` → `decision` | `backend: tier2`; tham số `simple`, `tier2.tracker`, `tier2.features`, `assoc`, `v2`; `latch.danger true`, `suspicious_hold_sec 60` |
| `cascade.yaml` | Ngưỡng Tier 0 (mục 6.2); `tiny_cnn.weights_path models/edge_gate/tiny_cnn_mobilenet_fp32.onnx`; `tier1_yolo` imgsz 640 / iou 0,45 (ngưỡng conf và đường dẫn model thực tế lấy từ `app.yaml`, xem 12.4) |
| `tier2_fuzzy.yaml` | Hàm thuộc + 15 luật (mục 6.4.3) |
| `camera.yaml` | `source 0`, `transport tcp`, `target_fps 10`, `frame_size [640,384]`, `ring_buffer 4 s / 6 s / 150 khung` |
| `alert.yaml` | `telegram.enabled true`, `suspicious_cooldown_sec 120`, `danger_repeat_sec 30`, `notify_video_tests true` |
| `datasets.yaml` | 3 nguồn + `class_map` + danh mục hard negative |

**Lưu ý về cấu hình:**
- `load_config(name)` đọc `configs/<name>.yaml`, sau đó deep-merge `configs/<name>.local.yaml` (nếu có) đè lên.
  Bí mật (URL RTSP có mật khẩu) chỉ nằm trong file `.local.yaml`.
- Đường dẫn Windows trong YAML phải dùng `/`, hoặc đặt trong nháy **đơn**. Trong nháy kép, `"\f"` bị YAML hiểu thành ký tự điều khiển.

---

## 9. Đánh giá và kết quả thực nghiệm

Mọi số liệu dưới đây được trích từ `docs/04_experiment_log.md`. Mỗi bảng có kèm thư mục `runs/eval/...` tương ứng.
Đánh giá hệ thống tính theo **đơn vị video**: một video được coi là "báo" theo mức cao nhất nó từng đạt.
Kết quả được báo theo hai quy ước: *Nghi ngờ tính là báo* và *chỉ Nguy hiểm tính là báo*.

### 9.1 Đo đặc trưng Tier 2 (T1/T1b, 13/10)

Ở lần đo T1, cả 3 đặc trưng theo thiết kế ban đầu đều **không** tách được lửa với nến (AUC 0,39–0,57). Ở T1b, sau khi
thiết kế lại:
- **Kích thước**: AUC theo video 0,99–1,00 ở mọi cặp so sánh.
- **Đổi hình dạng**: AUC (cửa sổ / video) 0,96 / 1,00 với lửa đêm EZVIZ so với nến hồng ngoại; 0,95 / 0,94 với lửa quay
  điện thoại so với nến màu. Nhưng chỉ còn 0,83 / 0,88 với lửa vườn so với nến hồng ngoại, và **0,48 / 0,50** (không tách
  được) với lửa vườn so với nến màu. Nếu chỉ xét YOLO, tỉ lệ khung có box (trung vị theo video) là: lửa thật 1,00 · nến bàn thờ 0,33 ·
LED đỏ 0,87 · nhang 0,16 · nắng rèm 0,06 · khói bếp 0,00.

### 9.2 Ba bộ quyết định + v2 trên lô eval (S8 — 14 video lửa + 9 video nhiễu, `system_eval_v2_20261016_1529/`)

| Chỉ Nguy hiểm tính là báo | simple | assoc (AAIML) | **tier2** | v2 1.0 (nhóm) |
|---|---|---|---|---|
| 14 lửa → Nguy hiểm | 12/14 | 14/14 | **14/14** | 13/14 |
| 8 nhiễu **mới** → báo nhầm Nguy hiểm | 1/8 | 2/8 | **1/8** | 3/8 |
| 9 nhiễu eval → báo nhầm Nguy hiểm | 2/9 | 3/9 | **2/9** | 4/9 |
| Mốc Nguy hiểm đầu tiên (trung vị, tính từ đầu video) | 6,3 s | **2,7 s** | 18,7 s | 16,1 s |
| F1 (23 video) | 0,86 | 0,90 | **0,93** | 0,84 |

Hai lần báo nhầm Nguy hiểm của Tier 2 (`Den_cay`, `den_cay_hong_ngoai`) đều đến từ đèn dầu/đèn cầy, qua luật **K4**.
Khi thử bỏ K4, `Den_cay` vẫn lên Nguy hiểm qua **R11**. Nguyên nhân gốc là C (dao động sáng cả cảnh) cao do người cử động
sát đèn và camera tự chỉnh sáng.

### 9.3 Lô tune (sau khi sửa nhãn: 12 lửa + 28 nhiễu) và kiểm tra chéo

| Bộ (chỉ Nguy hiểm) | Phát hiện lửa | Báo nhầm Nguy hiểm | FPR | F1 |
|---|---|---|---|---|
| simple | 9/12 | 7/28 | 0,25 | 0,64 |
| assoc | 12/12 | 8/28 (5/8 nến màu) | 0,29 | 0,75 |
| **tier2** | **11/12** | **2/28** (cả 2 là đèn dầu cầm tay) | **0,07** | **0,88** |

Kiểm tra chéo kiểu "giấu từng nhóm" (22 lượt, mỗi lượt chọn cấu hình bằng đúng tiêu chí S7):
- Phát hiện **10/12**, báo nhầm Nguy hiểm **2/28** (≈ 7%), Nghi ngờ nhầm 11/28.
- Như vậy phần lợi của bước chỉnh S7 là **quá khớp**, và số dùng trong báo cáo là số kiểm tra chéo.

### 9.4 Logic mờ so với ngưỡng cứng và GBT (`fuzzy_vs_gbt_20261015_1333.json`)

| Phương pháp | Tune: lửa → Nguy hiểm | Báo nhầm Nguy hiểm | **Eval: lửa → Nguy hiểm** | Giải thích được |
|---|---|---|---|---|
| Ngưỡng cứng (15 luật, bậc thang 0/1) | 11/12 | 2/28 | 13/14 | Có, nhưng 697 lần không luật nào kích hoạt |
| **Logic mờ** | 11/12 (kiểm tra chéo 10/12) | **2/28** | **14/14** | Có |
| GBT (100 cây, độ sâu 2) | 10/12 (kiểm tra chéo) | 4/28 | 10/14 | Không |

GBT học "lối tắt" của lô tune: 10/12 video lửa tune quay bằng điện thoại, rung tay làm H và C cao. Vì vậy GBT bỏ sót
lửa quay bằng camera cố định.

### 9.5 Tier 0 — tiết kiệm tài nguyên và ablation

| Chỉ tiêu (11 video × 30 s, 4.450 khung) | GPU RTX 5060 | CPU |
|---|---|---|
| Tỉ lệ khung chạy YOLO | 98,0% | 98,0% |
| Bật / tắt Tier 0 (ms/khung) | 15,4 / 11,6 (**chậm hơn 32,5%**) | 47,4 / 43,3 (**chậm hơn 9,7%**) |
| Điểm hoà vốn (tỉ lệ đánh thức tối đa để còn có lợi) | < 66% | < 89% |

**Ablation** trên 46.743 khung (55 video): bỏ nhánh màu khói chỉ bớt 3% khung nhưng mất 2% box lửa. Các phương án
tiết kiệm thật sự (bớt 27–48% khung) đều mất **26–32% box lửa**. Quyết định: giữ Tier 0 như hiện tại. Lưu ý là bộ dữ liệu
này chưa có video "phòng trống yên tĩnh", vốn là tình huống chiếm phần lớn thời gian khi lắp đặt thật.
Ngay cả khi không có Tier 0, YOLO vẫn chạy kịp thời gian thực: khoảng 86 khung/s trên GPU, 23 khung/s trên CPU, đều
cao hơn 15 khung/s của camera.

### 9.6 Gói v2 của nhóm qua các phiên bản (lô eval)

| Chỉ Nguy hiểm | v2 1.0 | v2 1.1 | v2 1.1 + quét đồ vật 1 s | v2 1.1 + 1 s + conf 0,10 | Tier 2 (dự án) |
|---|---|---|---|---|---|
| 14 lửa → Nguy hiểm | 13/14 | 13/14 | 13/14 | 12/14 | 14/14 |
| 9 nhiễu → báo nhầm Nguy hiểm | 4/9 | 7/9 | 6/9 | 7/9 | 2/9 |
| 8 nhiễu mới → báo nhầm Nguy hiểm | 3/8 | 6/8 | 5/8 | 6/8 | 1/8 |

Bản 1.1 báo nhầm tăng, và toàn bộ phần tăng là ở **đèn cầy**. Lưu ý về tính công bằng: phần lửa của lô eval có thể
trùng với 49 video nhóm đã dùng để chỉnh v2, nên số phát hiện của v2 có thể lạc quan. Phần nhiễu mới thì công bằng cho cả hai.

### 9.7 Cohen's kappa (23 video eval, gán nhãn mù V01–V23)

| Cặp | Kappa 3 mức | Kappa 2 mức (có cần báo không) |
|---|---|---|
| Người gán 1 – người gán 2 | **0,38** | **1,00** |
| Tier 2 – người 1 / người 2 | 0,65 / 0,17 | 0,60 / 0,60 |
| assoc – người 1 / người 2 | 0,71 / 0,24 | 0,71 / 0,71 |

Hai người đồng ý tuyệt đối về việc *có cần báo hay không*, nhưng **không** đồng ý ranh giới Nghi ngờ / Nguy hiểm với lửa
giấy nhỏ. Cần viết lại định nghĩa và gán nhãn lại (annotation audit).

### 9.8 Hiệu năng app (chạy thật trên video)

- **Video cháy bếp 15 phút** (`experiment6_cat_vung1.mp4`): Nghi ngờ lúc 1:49, Nguy hiểm lúc 2:04; xử lý 50 khung/s, 18 ms/khung
  (Tier 0 3 ms, YOLO 15 ms). ⚠️ Số đo ngày 02/10 với bộ quyết định **`simple`** ở 10 khung/s, **trước khi** có Tier 2 và
  chốt (`docs/19`). Đây không phải kết quả của Tier 2.
- **Bộ quyết định Tier 2 trong app:** khoảng 28 khung/s, 25 ms/khung.
- **RTSP thật** đọc qua `RtspClient`: 9,66 khung/s khi đích là 10; mở kết nối mất 2,17 s.

---

## 10. Cài đặt và chạy

> Luôn dùng Python của `.venv` trong thư mục dự án. Python 3.12 toàn cục dùng chung với dự án khác (mediapipe ghim
> protobuf 4.25.3) nên `import wandb` sẽ lỗi.

```powershell
cd "D:\fpt\do an\FIRE_SMOKE_DETECT"
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -c "import cv2, ultralytics, onnxruntime, fastapi; print('OK')"
```

**Bí mật cần tự tạo (không commit):**
- `.env` chứa `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, và key wandb nếu train.
- `configs/camera.local.yaml` chứa:
  ```yaml
  camera:
    source: "rtsp://admin:<mật_khẩu>@<IP>:554/..."
  ```
  Mật khẩu RTSP là **mật khẩu admin** của camera, không phải Verification Code. Ký tự `@` trong mật khẩu phải viết thành `%40`.
  RTSP trên EZVIZ tắt sẵn, cần bật trong mục *Cài đặt Dịch vụ Cục bộ* (`docs/12`).

### 10.1 Chạy app FireWatch

```powershell
.\.venv\Scripts\python scripts/run_app.py            # http://localhost:8000
.\.venv\Scripts\python scripts/run_app.py --lan      # mở cho máy khác trong wifi (KHÔNG có đăng nhập — xem 12.3)
.\.venv\Scripts\python scripts/telegram_setup.py     # kiểm tra token, liệt kê chat_id, gửi tin thử
```

Chạy không cần giao diện web (kết quả vẫn ghi vào SQLite và hiện ở tab *Lịch sử*):

```powershell
.\.venv\Scripts\python scripts/run_pipeline.py --video experiment6_cat_vung1.mp4
.\.venv\Scripts\python scripts/run_pipeline.py --camera-ip saved                    # camera đã lưu
.\.venv\Scripts\python scripts/run_pipeline.py --video X.mp4 --decider simple|assoc|tier2|v2
```

Backend `v2` cần `D:\fpt\do an\.venv_firesmoke_v2` và `D:\fpt\do an\firesmoke_deploy`. App tự khởi động server cổng 8001
khi chọn engine v2; log ghi ở `runs/detect/app/server_v2.log`. Khi có bản gói mới: tắt tiến trình đang chiếm cổng 8001,
app sẽ tự nạp bản mới ở lần chạy sau.

### 10.2 Tái lập thí nghiệm (theo thứ tự các bước)

| Bước | Lệnh |
|---|---|
| Kiểm tra `class_map` | `scripts/inspect_dataset.py --dataset dfire --grid 16` |
| Gộp dữ liệu | `scripts/prepare_data.py` |
| Train CNN Tier 0 | `scripts/train_tiny_cnn.py` · `scripts/train_custom_cnn.py` · `scripts/quantize_int8.py --model <onnx> --method static` |
| Xem / chỉnh Tier 0 | `scripts/run_edge_gate.py --video <file> --show` · `scripts/tune_gate.py --extract` rồi `--search` |
| Train YOLO | `scripts/train_yolo.py --epochs 50 --imgsz 640` |
| Dữ liệu đêm | `scripts/make_gray_dataset.py --mode gray\|irsim` · `scripts/extract_frames.py` · `scripts/build_night_dataset.py --roboflow-zip <zip>` |
| So sánh model YOLO | `scripts/eval_test_sets.py --weights ... --data ...` · `scripts/eval_on_videos.py` |
| Minh hoạ Tier 2 | `scripts/tier2_demo.py` |
| Chỉnh Tier 2 (chỉ lô tune) | `scripts/tier2_tune.py extract` → `grid` → `show` |
| Đánh giá hệ thống | `scripts/evaluate_system.py --split tune` · `--split eval --deciders simple,assoc,tier2,v2` (**eval chỉ chạy 1 lần**) |
| Logic mờ vs GBT | `scripts/benchmark_fuzzy_vs_gbt.py` |
| Tier 0 | `scripts/ablate_tier0.py --extract` rồi chạy không cờ · `scripts/benchmark_tier0.py --tag gpu` |
| Kappa | `scripts/compute_kappa.py --dir DATA/eval/nhan_kappa/nhan_kappa` |
| Camera | `scripts/find_camera.py --update` · `scripts/test_camera.py --rtsp --seconds 30 --record` |

---

## 11. Kiểm thử tự động

```powershell
.\.venv\Scripts\python -m pytest tests -q -p no:cacheprovider `
    --ignore=tests/test_edge_gate_color_mask.py --ignore=tests/test_gate_edgegate.py
```

Kết quả đo ngày 22/10/2026: **285 passed, 0 failed, 1 warning (deprecation của httpx), 19,7 s**.
Không cần GPU, camera hay mạng: các test dùng detector giả, server v2 giả, phiên Telegram giả và video tổng hợp.

> ⚠️ **Lệnh `pytest tests` không kèm `--ignore` sẽ treo.**
> - `tests/test_edge_gate_color_mask.py` là script chạy tay, không có hàm `test_*`. Ngay khi pytest import file, nó mở
>   ảnh bằng `cv2.imshow` rồi gọi `waitKey(0)` để chờ phím.
> - `tests/test_gate_edgegate.py` cũng chạy code mở webcam ngay khi được import.
>
> Nên chuyển 2 file này sang `scripts/` hoặc thêm `collect_ignore` trong `conftest.py`.

| Nhóm test | File | Nội dung chính |
|---|---|---|
| Tier 2 | `test_tier2_tracker/features/fuzzy/decider.py` | Tách vệt; 4 đặc trưng trên khung giả biết trước đáp án; 13 kịch bản lửa/khói; **độ phủ mọi tổ hợp luật**; xác nhận 2 s; vệt kiểu nến 30 s không bao giờ lên Nguy hiểm |
| Thiết kế cũ | `test_temporal.py`, `test_fuzzy.py` | FFT/spread/persistence và bộ luật `fuzzy_rules.yaml` (mốc so sánh) |
| Đánh giá | `test_system_eval.py` | Chỉ số nhị phân, kappa, `LevelTimeline`, `summarize` |
| v2 | `test_v2_remote.py`, `test_app_v2.py` | Quy đổi mức, chốt, box, không khởi động lại server khi camera khác đang dùng |
| App | `test_app_api.py`, `test_app_core.py`, `test_app_store_worker.py`, `test_app_record.py`, `test_recorder.py` | 409 khi chạy trùng; mật khẩu không lọt ra API/DB; path traversal (kể cả `%2E%2E`); stop/force; mất camera → tự dò → IP mới |
| Camera | `test_rtsp_client.py`, `test_ring_buffer.py` | Bỏ khung đúng fps, timestamp, `redact`, `looks_infrared`, ring buffer |
| Telegram | `test_telegram.py` | Thử lại khi lỗi, không lộ token, nhắc lại 30 s, cooldown, nút xác nhận, chặn chat lạ |
| Dữ liệu đêm | `test_night_pipeline.py` | Ảnh xám giữ nhãn, chia theo video, nhập Roboflow (đa giác → bbox), IR-sim |
| Tier 0 | `test_edge_gate.py` | `frame_diff`, `mask_area_ratio` (lớp `TestGateTongThe` còn để TODO) |
| Script | `test_scripts_smoke.py` | Import được các script đánh giá; model mặc định resolve đúng; `crisp_cfg` |

---

## 12. Phân tích chuyên gia

### 12.1 Điểm mạnh

1. **Thiết kế dựa trên số đo, không dựa trên giả định.**
   - Tier 2 bỏ tần số FFT khi đo được AUC ≈ 0,5, rồi xây lại quanh các đặc trưng có AUC ≈ 1.
   - INT8 bị bỏ khi recall sụp đổ.
   - `imgsz` lớn hơn và các model nặng (YOLO26m) bị loại bằng số đo cụ thể.
   - Kết quả âm được công bố đầy đủ (Tier 0 không tiết kiệm, ảnh đêm giả lập không thắng, K4 gây báo nhầm, GBT thua).
2. **Kỷ luật đánh giá hiếm thấy ở đồ án.**
   - Tách lô tune/eval và đặt tiêu chí chọn cấu hình **trước** khi chạy.
   - Kiểm tra chéo giấu từng nhóm để đo mức quá khớp.
   - Báo cáo song song hai quy ước (Nghi ngờ / chỉ Nguy hiểm) và báo nhầm theo từng loại nhiễu.
   - So sánh với nhiều mốc đối chứng: simple, assoc kiểu AAIML, ngưỡng cứng, GBT, gói v2, YOLO26m/26n.
   - Quay thêm nhiễu **sau khi** đóng băng cấu hình.
3. **Phát hiện và xử lý rò rỉ dữ liệu.**
   - Mã lớp ngược của D-Fire được kiểm chứng bằng 2 cách.
   - Dò ảnh gần trùng bằng dHash và dựng tập test "sạch".
   - Chia ảnh hồng ngoại theo video, không theo khung.
   - Không trộn video nhiễu vào train YOLO vì mâu thuẫn nhãn.
4. **An toàn nghiệp vụ.**
   - Mỗi thành phần chọn phương án "an toàn khi chưa biết": `None` khác An toàn; không luật nào kích hoạt thì ra Nghi ngờ chứ không ra An toàn.
   - Chốt Nguy hiểm cần người xác nhận; xác nhận 2 s trước khi chốt.
   - Telegram nhắc lại Nguy hiểm, `/tamtat` không tắt được Nguy hiểm, và luôn báo khi mất camera.
5. **Giải thích được.** Mỗi cảnh báo kèm luật đã kích hoạt và giá trị đặc trưng, và cùng chuỗi đó đi tới app và Telegram.
6. **Kiến trúc phần mềm bền.**
   - Web app và worker là 2 tiến trình tách rời, liên lạc qua file ghi nguyên tử (có xử lý khoá file trên Windows).
   - Bộ phát lại (`Tier2Judge`) dùng đúng code của app.
   - Phụ thuộc được tiêm từ ngoài vào nên 285 test chạy trong 20 s.
   - Gói nhóm được tích hợp mà không sửa một dòng code nào của gói.
7. **Xử lý bí mật cẩn thận.**
   - Mật khẩu RTSP chỉ nằm trong `*.local.yaml` và trong biến môi trường; mọi nơi khác đều dùng `redact()`.
   - Token Telegram không lọt vào log.
   - Có test kiểm tra mật khẩu không xuất hiện trong API và cơ sở dữ liệu.

### 12.2 Hạn chế về phương pháp

| # | Vấn đề | Mức | Giải thích / đề xuất |
|---|---|---|---|
| M1 | **Cỡ mẫu nhỏ ở mức hệ thống** | Cao | 1/8 báo nhầm có khoảng tin cậy 95% (Clopper-Pearson) xấp xỉ [0,3%; 53%]; 2/9 xấp xỉ [3%; 60%]. Các F1 0,93 / 0,90 / 0,84 **không** khác nhau có ý nghĩa thống kê. Nên thêm McNemar hoặc bootstrap, và tăng số video |
| M2 | **Mẫu tương quan, nhiễu kém đa dạng** | Cao | 18 video bàn thờ cùng 1 phòng, 1 buổi; 4 video vườn cùng 1 đêm; nắng rèm, LED đỏ ngày chỉ có 1 video mỗi loại |
| M3 | **Rò rỉ ở mức thiết kế** | Cao | Luật và đặc trưng được thiết kế sau khi xem chính lô tune. Kiểm tra chéo chỉ giấu *ngưỡng*, không giấu *thiết kế* |
| M4 | **Độ trễ chưa đo đúng** | Cao | Mốc "Nguy hiểm đầu tiên" tính từ đầu video, chưa có mốc lúc châm lửa; chưa đo end-to-end từ camera tới điện thoại |
| M5 | **Tập test hồng ngoại quá nhỏ** | Cao | 1 video, 69 box lửa: chênh 0,045 recall chỉ tương đương khoảng 3 box |
| M6 | **Valid/test nhiễm ảnh trùng train** | Trung bình | 24–26% ảnh valid trùng tuyệt đối với train, nên việc chọn `best.pt` cũng bị ảnh hưởng. Nên lấy test "sạch" (0,759) làm số chính |
| M7 | **Nhãn 3 mức chưa ổn định** | Cao | κ người–người = 0,38. Mọi F1 "chỉ Nguy hiểm" phụ thuộc vào việc ai gán nhãn |
| M8 | **Kịch bản quay chưa giống lắp đặt thật** | Trung bình | Lửa trong nhà đều cầm tay, sát camera, có người cử động. Đèn dầu cầm tay hiện không phân biệt được với giấy cháy cầm tay |
| M9 | **Ngưỡng gắn với 1 phòng / 1 camera** | Trung bình | K là % diện tích box, không chuẩn hoá theo khoảng cách; `bright_threshold 220` và ngưỡng hồng ngoại được chỉnh theo EZVIZ |

### 12.3 Rủi ro kỹ thuật trong code

| # | Rủi ro | Vị trí | Hậu quả / đề xuất |
|---|---|---|---|
| T1 | **API không có xác thực** | `server/api.py` (không có middleware/auth) | Khi chạy `--lan`, bất kỳ ai trong wifi cũng gọi được `POST /api/runs/{id}/ack` để **bỏ chốt Nguy hiểm**, hoặc force-stop. POST không kiểm Origin nên có nguy cơ CSRF từ trình duyệt trên cùng máy. Nên thêm token đọc từ `.env` |
| T2 | `kind=video` nhận đường dẫn tuyệt đối và mọi URL `rtsp://` | `api.py` (`POST /api/runs`) | Đi ngược mục đích của `check_ip`. Nên giới hạn thư mục và chỉ nhận IP trong LAN |
| T3 | **Tin Nguy hiểm có thể mất** | `alert/telegram.py::_send` | Nếu `sendPhoto` lỗi (caption > 1024 ký tự, ảnh quá lớn) thì chỉ ghi log, không gửi lại dạng văn bản. Hàng đợi chỉ có 1 luồng và không ưu tiên Nguy hiểm |
| T4 | `notify_video_tests: true` trái với chính chú thích cùng dòng và `docs/19` | `configs/alert.yaml` | Khi kiểm thử video cũng gửi Telegram thật, có thể làm người nhà nhận báo Nguy hiểm giả. Cần xác nhận ý định |
| T5 | `_scene_max_growth` chỉ tăng, dùng chung cho mọi vệt lửa | `temporal/features.py` (`reset`, `observe`, `compute`) | Đánh giá theo video không lộ lỗi này, nhưng khi giám sát 24/7, một lần box nhảy hoặc đèn bật sẽ đẩy `lon_len` của mọi vệt về sau lên cao mãi (dễ kích hoạt R3/R6/R9). Nên cho giá trị này suy giảm theo thời gian, hoặc reset khi cảnh trống |
| T6 | Worker chỉ có một luồng đồng bộ, không có luồng đọc khung riêng | `app/worker.py`, `camera/rtsp_client.py` | Khi xử lý chậm (ví dụ Tier 3 của v2 ~0,6 s), bộ đệm FFmpeg tích lại rồi xả ra khung cũ; lệnh `stop` cũng bị trễ |
| T7 | ~~Kênh lệnh `control.json` chỉ có 1 ô~~ (đã sửa) | `worker.write_control` | Đã chuyển sang hàng đợi `control-*.json`: mỗi lệnh một file, hai lệnh đến sát nhau không còn ghi đè nhau |
| T8 | Không phát hiện worker treo | `status.json.heartbeat` được ghi nhưng không ai đọc | Không có watchdog, không tự khởi động lại sau khi mất điện; worker bị kill thì không có tin "ngừng giám sát" |
| T9 | Lỗi server v2 bị hiểu là "mất camera" | `v2_remote.update` → `worker._run_live` | `ConnectionError` từ HTTP rơi vào nhánh xử lý mất camera. Kill theo PID trong file trạng thái có thể giết nhầm tiến trình khi PID bị tái sử dụng |
| T10 | Lệch phân bố train/suy luận của CNN Tier 0 | `train_tiny_cnn.py` vs `edge_gate/gate.py` | Train trên crop bbox, nhưng suy luận trên **cả khung** (~640×360 trong app) bóp méo về 96×96. Recall 0,987 đo trên crop không đại diện cho recall trên khung thật |
| T11 | Nhánh nhấp nháy không đo được tới cận trên đã cấu hình | `edge_gate/coarse_flicker.py` | Với cửa sổ 15 khung, giá trị tối đa chỉ ≈ 4,6 Hz (10 fps) hoặc ≈ 9,3 Hz (20 fps), nên `max_freq_hz: 15` không bao giờ chạm tới. Nhiễu cảm biến cho khoảng 3–6 Hz, nằm trong dải, nên nhánh này bật trên cả cảnh tĩnh |
| T12 | Điểm rủi ro 0–100 ít thông tin | Giải mờ centroid | Khi chỉ một luật kích hoạt, điểm gần như hằng số (Nghi ngờ luôn ra 50,0), nên con số như "82/100" dễ bị hiểu sai là độ tin cậy |
| T13 | `worker.target_fps: 20` trong khi camera chỉ phát 15 fps | `configs/app.yaml` | `docs/20` và `CONTRACT` đã yêu cầu đổi thành 15 nhưng chưa đổi. Lô đánh giá được xử lý ở 15 fps |

### 12.4 Nợ kỹ thuật và tài liệu lệch với code

- **Stub còn trong cây mã:**
  - `utils/logger.py`, `utils/video_io.py`, `data/stats.py` (2 hàm)
  - `temporal/window.py` (`DetectionWindow`)
  - `evaluation/ablation.py`, `evaluation/onfire_eval.py`
  - `alert/{zalo_client,manager,actuator}.py`
  - `scripts/{download_datasets,eval_yolo,evaluate,extract_temporal_features}.py`

  Phần việc tương ứng đã được làm bằng script khác, ví dụ `evaluate_system.py` và `ablate_tier0.py`.
- **`RingBuffer` / `TriggeredClipRecorder`** đã viết và có test nhưng chưa được dùng.
- **Cấu hình không có tác dụng:**
  - `cascade.yaml`: `alerting.*`, `logging.*`, `tier1_yolo.{model_variant, min_consecutive_frames, conf_threshold, weights_path}`
    (app lấy conf và model từ `app.yaml`), `gate_decision.{target_recall, max_wakeups_per_hour}` (chỉ được `tune_gate.py` in ra), `tier2_temporal_fuzzy.*`
  - `alert.yaml`: `zalo`, `actuators`, `templates`, `notification_rules`
  - cột `notified` / `acked_at` trong SQLite
- **Không có script xuất ONNX** cho CNN Tier 0 (`train_tiny_cnn.py` chỉ in gợi ý lệnh). Vì vậy file ONNX đang dùng không tái lập được chỉ từ repo.
- **Đường dẫn `data/` lẫn với `DATA/`:** chạy được trên Windows nhưng sẽ hỏng trên Linux.
- **Tài liệu lỗi thời:**
  - `docs/20` ghi "Tier 2 chưa làm"; `docs/07` ghi "chưa có model".
  - `docs/00`, `01`, `15`, `17` vẫn mô tả Tier 2 cũ (flicker / spread / persistence).
  - `docs/21` ghi "chưa code" và bảng hàm thuộc hồng ngoại còn là giá trị cũ.
  - `inference.py` và `app.yaml` ghi "13 luật" trong khi thực tế là **15**.
  - `docs/03` phần B (lý do chọn YOLO) còn trống.
  - Số ảnh "33.055" lệch với số thật 33.027.
  - `scripts/README.md` và `web/dashboard/README.md` mô tả script/endpoint không còn tồn tại.
  - Trong `docs/04`, số thứ tự "Nhận định 20" và "Nhận định 21" bị trùng.
- **Phụ thuộc:** `requirements.txt` toàn dùng `>=` (không pin phiên bản); thiếu `psutil`; `scikit-fuzzy` và `lightgbm` được khai báo nhưng engine không dùng.

---

## 13. Việc tồn đọng và hướng phát triển

**Ưu tiên cao (ảnh hưởng tới tiêu chí đồ án):**

1. **B1 — Thử app với camera thật:**
   - Đo fps thực tế.
   - Đo độ trễ từ lúc châm lửa đến khi điện thoại rung (tiêu chí 3).
   - Đo thời gian báo MẤT CAMERA.
   - Quay 10 phút phòng trống ban ngày + 10 phút ban đêm để đo mức tiết kiệm thật của Tier 0.
   - Đổi `worker.target_fps` thành 15.
2. **Viết lại định nghĩa Nghi ngờ / Nguy hiểm**, gán nhãn lại 14 video lửa, rồi tính lại kappa (tiêu chí 5).
3. **Quay đúng kịch bản lắp đặt:**
   - Camera gắn cao, cố định.
   - Nến và đèn dầu đặt yên; lửa trong khay, không cầm tay.
   - Mỗi video lửa trong nhà dài 3–5 phút, quay từ lúc mồi lửa.
   - Thêm LED đỏ ban ngày quay bằng EZVIZ.
4. **Sửa lỗi kỹ thuật:**
   - `pytest` bị treo.
   - Telegram cần đường gửi văn bản dự phòng.
   - Xác nhận lại `notify_video_tests`.
   - Thêm token cho API khi chạy `--lan`.

**Cải tiến thuật toán:**

- Đo C (dao động cảnh) **sau khi loại vùng có người/vật cử động**, để xử lý báo nhầm của K4/R11 với đèn dầu.
- Thêm đặc trưng "vùng lửa di chuyển" (đám cháy đứng yên và to dần, còn vật cầm tay thì di chuyển).
- Train lại YOLO với nhiều video hồng ngoại đa dạng, gán ngọn nến là `fire`.
- Cân nhắc chọn model theo chế độ camera (màu → yolov8n, hồng ngoại → `night_v2`), kèm chỉnh lại Tier 2 cho model đó.
- Train lại CNN Tier 0 trên **khung đầy đủ** từ camera cố định, hoặc bỏ luật màu khói HSV, để Tier 0 thực sự tiết kiệm.
- Cho `_scene_max_growth` suy giảm theo thời gian; đổi giải mờ hoặc hiển thị theo luật thay vì điểm 0–100.

**Hoàn thiện hệ thống:**

- Nối `RingBuffer` vào worker để gửi clip trước/sau sự kiện.
- Thêm watchdog, tự khởi động cùng Windows, và chính sách dọn dữ liệu (video live tốn khoảng 1–2 GB/ngày).
- Zalo OA (khi được duyệt), thiết bị chấp hành qua relay (backend `dry_run` / `gpio` đã được thiết kế).
- Phân trang sự kiện trong API; pin phiên bản phụ thuộc (`pip freeze`).

---

## 14. Bản đồ tài liệu `docs/`

| File | Nội dung | Ghi chú |
|---|---|---|
| `00_START_HERE.md` | Lộ trình 10 bước, lệnh chạy, tiêu chí tự kiểm tra | Tier 2 còn mô tả theo thiết kế cũ |
| `01_architecture.md` | Vì sao chia tầng, 5 tiêu chí thành công | — |
| `02_dataset_protocol.md` | Nguồn dữ liệu, `class_map`, định nghĩa 3 mức, kappa, augmentation | — |
| `03_model_selection.md` | Chọn CNN Tier 0 (phần A) | Phần B (YOLO) chưa viết |
| **`04_experiment_log.md`** | **Nhật ký mọi số đo** (CNN, YOLO, ban đêm, INT8, Tier 0, Tier 2 S1–S8, v2, kappa, GBT, sự cố) | Nguồn số liệu chính |
| `05_report_outline.md` | Khung báo cáo cuối khoá | — |
| `06_literature_review.md`, `16_tai_lieu_tham_khao.md` | Tổng quan tài liệu, DOI, BibTeX | — |
| `07_project_status.md`, `20_ke_hoach_tiep_theo.md` | Ảnh chụp tiến độ 16/09 và 12/10 | Lỗi thời |
| `08_technical_report.md`, `11_bao_cao_ky_thuat_buoc4_5.md` | Báo cáo kỹ thuật Bước 0–3 và 4–5 (lý thuyết CNN, INT8, ring buffer) | — |
| `09_tiny_cnn_theory.md`, `10_tiny_cnn_comparison_report.md` | Lý thuyết MobileNetV3; so sánh với CNN tự thiết kế | — |
| `12_camera_setup_report.md` | Kết nối EZVIZ, RTSP, lỗi 401, đo Tier 0 ban đêm | — |
| `13_yeu_cau_quay_video.md` | Brief quay video cho nhóm | — |
| `15_kich_ban_thuyet_trinh.md`, `17_kich_ban_review1.1_pdf.md` | Kịch bản thuyết trình | Số liệu thuộc giai đoạn trước Tier 2 |
| `18_bao_cao_pipeline_ban_dem.md` | Ảnh xám, IR-sim, Roboflow, `night_v1`/`v2` | — |
| `19_bao_cao_app.md` | App FireWatch, Telegram, kết quả chạy thật | — |
| `19_so_sanh_yolov8n_va_yolo26n.md` | So sánh yolov8n, `night_v2`, YOLO26n; tập test "sạch" | — |
| **`21_thiet_ke_tier2.md`** | **Spec Tier 2** + kết quả S5–S8 | Vài bảng cũ hơn YAML |
| `CONTRACT.md` | Chia vùng sở hữu file giữa 2 phiên làm việc, giao diện `Decider` | — |
| `superpowers/specs/*` | Spec pipeline đêm, IR-sim, app + Telegram | — |
| `*.docx`, `AAIML 2027.pdf` | Báo cáo tiến độ, chương Tier 2, kế hoạch hoàn thành; bài báo của nhóm kia | — |

---

## 15. Các thư mục liên quan ngoài dự án (`D:\fpt\do an\`)

| Thư mục / file | Vai trò |
|---|---|
| `firesmoke_deploy/` | Gói **pipeline_v2 của nhóm** (backend `v2`): MOG2 → YOLO26n → Tier 2 lai (dùng lại 4 đặc trưng và luật R1–R11/K1–K4 của dự án này, thêm luật ức chế N1–N3 và luật ngữ cảnh C1–C4) → Tier 3 YOLOE-26l + CLIP; 4 mức; server HTTP. **Không sửa** (có SHA-256 trong `BUILD_INFO.json`) |
| `.venv_firesmoke_v2/` | Môi trường riêng của gói v2 (torch 2.8 + ultralytics 8.4.170). Không cài phụ thuộc của gói vào `.venv` của dự án |
| `fire-smoke-detection-cascaded-edge-main/` | Repo nghiên cứu ban đầu của nhóm: kiến trúc 2 tầng, YOLO chạy trên camera, catalog dataset, 18 bài báo. Các con số 99,7% / κ 0,998 của repo này đo trên **500k mẫu Monte Carlo tự sinh**, không phải bằng chứng hiệu năng thật. Kiến trúc "YOLO trên camera" không khả thi với CS-H1c |
| `FIRE & SMOKE -...-001/` (+ `.zip`), `02 Ezviz Living~room Night-...`, `03 Ezviz Burning~Paper-...` | Video gốc của nhóm (điện thoại, bàn thờ đêm, vườn đêm, đốt giấy). Đã được chép vào `DATA/` và đưa vào `video_manifest.csv` |
| `00 Bảng Mô Tả Dataset (Dataset Metadata).xlsx` | Bảng mô tả video (lưu ý: mô tả video vườn 02 và 04 có chỗ sai, ghi trong `docs/20`) |
| `review 1.pptx`, `review1.1.pdf`, `review1.1_EN.pdf`, `bao_cao_cb_tier_2.pdf` | Slide review và báo cáo Tier 2 |
| `quay video.txt` | Kịch bản quay 6 loại nhiễu/lửa (12 video tune + 30 video eval) |

---

### Ghi chú bảo mật và giấy phép

- **Không commit** `.env`, `configs/camera.local.yaml`, `DATA/`, `runs/`, `*.pt`, `*.onnx`, `*.mp4`.
  ⚠️ `.gitignore` đã chặn `.env`, `configs/*.local.yaml`, `runs/`, `models/` và các đuôi trên, nhưng với dữ liệu thì chỉ
  liệt kê 5 thư mục con của `data/` (chữ thường). `DATA/eval/`, `DATA/tuning/`, `DATA/video_manifest.csv` và
  `DATA/README.md` **không** bị chặn. Nên thêm dòng `DATA/` nếu không muốn đưa dữ liệu lên git.
  Mật khẩu admin của camera từng bị dán vào nội dung chat, **nên đổi mật khẩu** (`docs/12` mục 7).
- RTSP không mã hoá: chỉ dùng trong mạng LAN.
- App **không có đăng nhập**: không mở `--lan` ở mạng không tin cậy.
- Giấy phép dữ liệu: Indoor Fire Smoke là CC-BY-4.0. Giấy phép của D-Fire và Home-fire chưa được ghi nhận trong tài liệu,
  cần kiểm tra trước khi phân phối lại. Khi dùng Home-fire, cần trích dẫn bài YOLO-HF (IEEE Access 2025).
