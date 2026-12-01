# Tiến độ và kế hoạch tiếp theo

- **Cập nhật:** 12/10/2026 (bản đầu 02/10)
- **Cách dùng:** phần A cho biết dự án đang ở đâu; phần B là các việc tiếp theo theo thứ tự, mỗi việc có
  lệnh chạy và tiêu chí "xong khi". Kết quả đo ghi vào `docs/04_experiment_log.md`.

Mọi lệnh chạy trong thư mục dự án bằng Python của `.venv`:

```powershell
cd "D:\fpt\do an\FIRE_SMOKE_DETECT"
```

---

## A. Dự án đang ở đâu

### Theo các bước trong `docs/00_START_HERE.md`

| Bước | Nội dung | Trạng thái | Ghi chú |
|---|---|---|---|
| 1–2 | Dữ liệu công khai, gộp, chia tập | ✅ Xong | `DATA/processed/final` |
| 3–5 | Tier 0 (chuyển động, màu, nhấp nháy, CNN nhỏ) | ✅ Xong, ⚠️ có hạn chế | Đánh thức YOLO 79–99% khung — luật màu khói khớp ánh sáng trong nhà |
| 6 | Tier 1 — YOLOv8n | ✅ Xong | Model chính `yolov8n_640_ep50_aug-default-2`; ảnh màu tốt (recall lửa 0,69), hồng ngoại kém (0,16) |
| 6b | Pipeline dữ liệu ban đêm (ảnh xám, giả lập hồng ngoại) | ✅ Đã thử, không thắng | `docs/18`: cần dữ liệu hồng ngoại **thật** |
| **7** | **Tier 2 — đặc trưng thời gian** | ⬜ **Chưa làm** | Khung code + 13 test có sẵn |
| **8** | **Tier 2 — logic mờ** | ⬜ **Chưa làm** | Khung code + 9 test có sẵn |
| 9 | App FireWatch + Telegram | ✅ Code xong, ⚠️ **chưa thử camera thật** | Đã chạy thật trên video; bot Telegram gửi được tin thử |
| 10 | Đánh giá toàn hệ thống | ⬜ Chưa làm | Cần Tier 2 trước |

### App FireWatch (Bước 9) — đã có

Kiểm thử video, giám sát trực tiếp, lịch sử (SQLite), nhập IP / tự dò camera, 20 khung/giây, luồng xem
trực tiếp, **chốt Nguy hiểm** đến khi người xác nhận, Telegram (`@Firewatch_hoang2104_bot`: ảnh cảnh báo,
nhắc lại, MẤT CAMERA, lệnh `/status` `/anh` `/tamtat`…). Chi tiết: `docs/19_bao_cao_app.md`.

Bộ quyết định hiện tại là **tạm** (đếm tỉ lệ khung có box) → đèn LED, nắng, nến bàn thờ vẫn bị báo nhầm.
Tier 2 thay nó bằng cách đổi 1 dòng config.

### Dữ liệu video (danh mục nhãn: `DATA/video_manifest.csv`)

| Loại | Kết quả đúng | Số video | Lô | Ghi chú |
|---|---|---|---|---|
| Lửa thật ban ngày | Nguy hiểm | 10 | — | Quay điện thoại, 30 fps |
| Lửa thật ban đêm (cũ) | Nguy hiểm | 4 | — | EZVIZ 10 fps (nhấp nháy chỉ đo tới 5 Hz) |
| **Lửa thật ban đêm — vườn** (12/10) | Nguy hiểm | **4** | đánh giá | EZVIZ 15 fps; video 04 có lúc mới bén; camera tự đổi hồng ngoại ↔ màu |
| **Bàn thờ ban đêm** — nến, nhang, LED màu (09/10) | **An toàn** | **18** (17 dùng được) | tuning | Nến = lửa có kiểm soát; video 12 lỗi mã hoá |
| Nhang ban ngày | An toàn | 3 | — | |
| Đèn LED đỏ | An toàn | 1 | — | `red.mp4` |
| Nắng qua rèm | An toàn | 1 | — | |
| Khói bếp | An toàn | 2 | — | |
| Hơi nước | An toàn | 2 | — | |
| Chưa xếp loại | ? | 1 | — | `Den_cay.mp4` — cần điền nhãn |

Camera EZVIZ phát **15 fps** → Tier 2 đo nhấp nháy tối đa 7,5 Hz.

### Việc nhỏ còn treo

- `configs/app.yaml`: `worker.target_fps` đang 20 nhưng camera chỉ phát 15 → đổi thành **15** (video kết quả
  phiên trực tiếp đang phát nhanh hơn thật; Tier 2 cần đo cùng tốc độ với dữ liệu).
- Kiểm tra nhãn trong `video_manifest.csv`: 4 video `real_fire_night` cũ có đúng là cháy thật (không phải nến
  cháy yên)? `Den_cay.mp4` là gì?
- Bảng Excel mô tả: video vườn 02, 04 ghi "tấm bìa xốp" nhưng thực tế bìa đang cháy → sửa mô tả.
- 7 khung hồng ngoại nghi nhãn sai (`record_20260917_234450` f000045, 300, 365, 370, 395, 400, 405).

---

## B. Việc tiếp theo — theo thứ tự

```
B1 Thử app với camera thật (1 buổi)
B2 Tier 2 — T1 đo thử  ──►  B3 Tier 2 — T2..T7  ──►  B5 Đánh giá (Bước 10)  ──►  B6 Báo cáo + demo
B4 Quay bổ sung + train lại YOLO  (song song B2–B3)  ─────────┘
```

### B1 — Thử app với camera thật (chưa làm)

Lịch sử app chưa có phiên giám sát camera nào chạy thành công. Làm theo 9 bước đã hướng dẫn: mở app → tab
**Giám sát trực tiếp** → kết nối → bắt đầu → thử `/status`, `/anh` → đốt nến đo độ trễ → rút điện camera →
bấm Dừng.

| Xong khi | Ghi vào `docs/04` |
|---|---|
| Có hình trực tiếp; Telegram nhận Nghi ngờ/Nguy hiểm khi có lửa và MẤT CAMERA khi rút điện | fps thực, độ trễ châm lửa → điện thoại rung, thời gian báo mất camera |

Lưu ý: với bộ quyết định tạm, nến **sẽ** bị báo Nguy hiểm — đó là kết quả "trước Tier 2", ghi lại để so.

### B2 — Tier 2, bước T1: đo thử (làm ngay được)

Chạy YOLO trên từng video, lấy vùng khoanh, đo 3 đặc trưng trong cửa sổ 4 giây:

| Đặc trưng | Kỳ vọng tách được |
|---|---|
| **Lan rộng** (diện tích tăng) | Lửa vườn/rác (cao) ≠ nến bàn thờ (≈ 0) |
| **Nhấp nháy** (Hz) | Lửa (1–7 Hz) ≠ LED màu (≈ 0) |
| **Bền vững** | Lọc tia sáng thoáng qua; nến/nhang cũng cao → không dùng riêng |

So 3 nhóm: lửa thật đang lan (vườn, `real_fire`) · nến bàn thờ · LED màu (bàn thờ 10, 14) + `red.mp4`.

**Xong khi:** có bảng số + biểu đồ cho thấy "lan rộng" tách lửa với nến và "nhấp nháy" tách lửa với LED.
Nếu **không** tách được → xem lại cách đo (độ sáng cả khung hay vùng bbox; cú nhảy độ sáng khi camera đổi
hồng ngoại ↔ màu) **trước** khi làm tiếp.

> **Cập nhật 13/10:** T1 và T1b đã làm (`docs/04`, Nhận định 16–18). Thiết kế Tier 2 đã đổi theo số đo
> (kích thước, đổi hình dạng, lớn lên, ánh sáng cả cảnh — bỏ tần số nhấp nháy). **Thiết kế chi tiết + các bước
> S1–S10: `docs/21_thiet_ke_tier2.md`** — bảng T2–T7 dưới đây là kế hoạch cũ, giữ để đối chiếu.

### B3 — Tier 2, bước T2–T7: code đầy đủ và cắm vào app

| Bước | File | Xong khi |
|---|---|---|
| T2 Cửa sổ trượt | `temporal/window.py` | Một phần `tests/test_temporal.py` pass |
| T3 Ba đặc trưng | `temporal/features.py` | `pytest tests/test_temporal.py` → 13 passed |
| T4 Bảng đặc trưng mọi video | `scripts/extract_temporal_features.py` (đọc `video_manifest.csv`, chỉ lô `tune`) | Bảng trung bình theo loại vào `docs/04` — **slide quan trọng nhất khi bảo vệ** |
| T5 Logic mờ | `fuzzy/*.py`, `configs/fuzzy_rules.yaml` — ngưỡng lấy **từ bảng T4** | `pytest tests/test_fuzzy.py` → 9 passed |
| T6 Cắm vào app | `decision/tier2.py`, `make_decider`, `backend: tier2` | Nến bàn thờ, LED → **An toàn**; lửa vườn → **Nguy hiểm**. Chốt + Telegram tự chạy |
| T7 Chứng minh lựa chọn | `scripts/benchmark_fuzzy_vs_gbt.py` | Bảng logic mờ vs ngưỡng cứng vs cây quyết định |

Quyết định phải tự chọn và ghi vào báo cáo: đo độ sáng cả khung hay vùng bbox · cách tính lan rộng (hồi quy
hay chênh lệch) · diện tích giảm trả âm hay 0 · có đưa độ tin cậy YOLO vào logic mờ không.

### B4 — Quay bổ sung + train lại YOLO (song song B2–B3)

**Quay** (EZVIZ, 15 fps, 60 s, điền bảng Excel mô tả; mỗi buổi gửi đường dẫn để chép vào `DATA` + danh mục):

| Ưu tiên | Loại | Cần thêm | Vì sao |
|---|---|---|---|
| 1 | Nắng qua rèm | 6 | Báo nhầm khói 42%, chỉ có 1 video |
| 1 | Đèn LED **đỏ** (đèn ngủ, đèn thờ đỏ), tối + sáng | 4–6 | Báo nhầm lửa 79–88%, chỉ có 1 video quay điện thoại |
| 2 | Lửa ban đêm **trong nhà** (giấy trong khay kim loại, từ trước khi châm) | 3–5 | Camera lắp trong nhà; dữ liệu đêm hiện là ngoài vườn |
| 3 | Khói bếp, hơi nước | 3–5 mỗi loại | Mới có 2 mỗi loại |
| 4 | Nến, nhang ở **chỗ khác / buổi khác** | 3–5 | Lô đánh giá cho cảnh bàn thờ |

**Train lại YOLO** (khi có đủ video đêm): trích khung → gán nhãn Roboflow → `build_night_dataset.py` → train
→ `eval_test_sets.py`. Gán nhãn **ngọn nến là `fire`** — YOLO chỉ trả lời "lửa ở đâu"; việc quyết định nến
bàn thờ là An toàn là của Tier 2. Model mới thắng (lửa hồng ngoại tăng, ảnh màu không tụt) → đổi
`recommended_model` trong `configs/app.yaml`.

### B5 — Đánh giá toàn hệ thống (Bước 10) — sau B3

Chạy app trên **lô đánh giá** trong `video_manifest.csv` (không dùng lô tuning — tránh "tự chấm bài mình"):

| Chỉ số | Mục tiêu (`docs/01`) |
|---|---|
| Recall (video lửa thật có cảnh báo) | 95–98% |
| Báo nhầm theo từng loại: nến, nhang, LED, nắng, khói bếp, hơi nước | Báo cáo từng loại |
| Độ trễ (lửa xuất hiện → cảnh báo) | Báo cáo con số |
| Tỉ lệ khung chạy YOLO | Thấp — kèm việc siết luật màu khói Tier 0 |
| Cohen's kappa 3 mức | ≥ 0,6 |
| So sánh `simple` vs `tier2` cùng bộ video | Tier 2 giảm báo nhầm, giữ recall |

Cần thêm `scripts/evaluate_system.py` đọc danh mục → chạy từng video → xuất bảng (làm khi tới bước này).

### B6 — Báo cáo + demo

- Cập nhật báo cáo theo `docs/05_report_outline.md`; nêu rõ hạn chế (1 camera, cháy ngoài tầm nhìn,
  dữ liệu đêm ít, nến bàn thờ là ca khó).
- Video demo: giám sát trực tiếp → đốt giấy → Telegram rung → bấm xác nhận; đặt cạnh nến bàn thờ + LED
  → **không** báo.
- Cập nhật `docs/15_kich_ban_thuyet_trinh.md` với số liệu Bước 10.

---

## C. Đề xuất cho tuần này

1. **B1** — 1 buổi tối thử app với camera thật (cùng lúc đổi `target_fps: 15`).
2. **B2 (T1)** — đo thử 3 đặc trưng trên dữ liệu đã có → biết Tier 2 đi đúng hướng chưa.
3. **B4** — ban ngày quay nắng qua rèm + đèn LED đỏ.

## Tài liệu liên quan

| Tài liệu | Nội dung |
|---|---|
| `docs/01_architecture.md` | Vì sao chia tầng, tiêu chí thành công |
| `docs/04_experiment_log.md` | Nhật ký số đo |
| `docs/13_yeu_cau_quay_video.md` | Cách quay từng nhóm video |
| `docs/18_bao_cao_pipeline_ban_dem.md` | Dữ liệu ban đêm, Roboflow, train |
| `docs/19_bao_cao_app.md` | App FireWatch, Telegram, chốt Nguy hiểm |
| `DATA/video_manifest.csv` | Nhãn + lô (tuning/đánh giá) của mọi video |
