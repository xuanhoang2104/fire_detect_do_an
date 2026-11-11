# Trạng thái dự án — cập nhật 11/09/2026

File này là ảnh chụp **tại một thời điểm**, khác với `00_START_HERE.md` (hướng dẫn cố định,
không đổi theo thời gian). Cập nhật lại file này mỗi khi hoàn thành một việc lớn — nó chính
là nguyên liệu để viết mục "Tiến độ thực hiện" trong báo cáo bảo vệ.

---

## 1. Vị trí hiện tại trong kế hoạch 8 tuần

**Đang ở cuối GĐ1 (Tuần 1-2), chuẩn bị chuyển sang GĐ2 (Tuần 3).**

| Mã | Nhiệm vụ | Trạng thái | Ghi chú |
|---|---|---|---|
| GĐ1-W1 | Phân tích yêu cầu & thiết kế kiến trúc | ✅ Xong | `docs/01_architecture.md` — cascade 3 tầng, sơ đồ luồng, tiêu chí thành công |
| GĐ1-W1 | Kick-off: chốt phạm vi, tiêu chí thành công | ✅ Xong | 5 tiêu chí đo được (recall, FPR/loại nhiễu, độ trễ, tiết kiệm tài nguyên, kappa) |
| GĐ1-W1 | Literature review (cascaded/wake-up, ONFIRE 2023) | 🔶 Gần xong | `docs/06_literature_review.md` — 3 nguồn đọc kỹ, còn thiếu 1 bài bổ sung + văn bản liền mạch |
| GĐ1-W1 | Kiểm tra khả thi Zalo OA + dự phòng | ⬜ Chưa làm | Rủi ro cao nhất còn tồn đọng — phụ thuộc chính sách nền tảng, cần làm sớm |
| GĐ1-W2 | Xác định dataset & protocol | ✅ Xong | 3 bộ đã tải + xác minh nhãn (33.055 ảnh); MS-FSDB đã quyết định loại khỏi kế hoạch |
| GĐ1-W2 | Thiết kế annotation 3 mức | 🔶 Một phần | Khung định nghĩa + quy trình đo kappa đã có (`docs/02` mục 6); chưa gán nhãn thật |
| GĐ1-W2 | Benchmark môi trường dev | 🔶 Một phần | Máy dev đã đo (GPU RTX 5060, PyTorch 2.11+cu128); chưa benchmark camera EZVIZ thật |
| GĐ2-W3 | Tiền xử lý dataset (chuyển đổi + gộp) | 🔶 Một phần | `data/convert.py`, `merge.py`, `split.py`, `stats.py` đã viết + chạy thật trên 33.027 ảnh; augmentation lúc train YOLO chưa làm |
| GĐ2-W3 | Tier 0 — Risk Gate cổ điển (Bước 3) | ✅ Xong | `frame_diff`, `color_mask`, `coarse_flicker`, `gate` đã viết + chạy thật (webcam + ảnh thật) |
| GĐ2-W3 | Tier 0 — CNN nhẹ (Bước 4) | ✅ Xong | Train 2 kiến trúc, so sánh có số liệu: MobileNetV3-Small (recall fire+smoke 0.979) thắng CNN tự thiết kế (0.946). Đã chốt quyết định ở `docs/03` mục A3 |
| GĐ2-W4 | Quantize INT8 + ring buffer (Bước 5) | 🔶 Một phần | Quantize: đã đo đủ 3 cách → **quyết định giữ FP32** (INT8 làm vỡ MobileNetV3 và chậm hơn ở cả 2 model). Ring buffer: xong + 8/8 test đạt. **Còn thiếu: tuning ngưỡng** (chờ video) |
| GĐ3-W5 | Tier 1 — Train YOLOv8 (Bước 6) | 🔶 Một phần | Baseline `yolov8n` 50 epoch: mAP50 = 0.812, recall = 0.729 trên tập test. Đã phân tích lỗi recall(fire) thấp → do D-Fire (68% tập test) kéo tụt, xem `docs/04` |

---

## 2. Trạng thái mã nguồn — phần lớn vẫn là khung chờ viết, Bước 1-3 đã có logic thật

Đây là con số **thật**, quét trực tiếp bằng lệnh (không phải ước lượng):

```powershell
Get-ChildItem src,scripts -Recurse -Filter *.py | ForEach-Object {
  if (Select-String -Path $_.FullName -Pattern "NotImplementedError" -Quiet) { "STUB   $_" } else { "DA_VIET $_" }
}
```

| Nhóm | File | Trạng thái |
|---|---|---|
| Nền tảng | `config.py`, mọi `__init__.py` | ✅ Đã viết |
| Khảo sát dữ liệu | `scripts/inspect_dataset.py` | ✅ Đã viết — **đã dùng thật** để phát hiện D-Fire đánh nhãn ngược |
| Chuẩn bị dữ liệu | `data/convert.py`, `merge.py`, `scripts/prepare_data.py` | ✅ Đã viết + đã chạy thật |
| Chuẩn bị dữ liệu | `data/split.py`, `stats.py` | ✅ Phần dùng ở Bước 2 đã xong (còn 1 nhánh phòng vệ có chủ đích + 2 hàm của Bước 1 chưa cần) |
| Tier 0 (Risk Gate) | `edge_gate/frame_diff.py`, `color_mask.py`, `coarse_flicker.py`, `gate.py` | ✅ Đã viết — **đã chạy thật** (webcam + ảnh thật), xem mục 6c |
| Tier 0 (nhánh CNN) | `edge_gate/tiny_cnn.py` | ⬜ Stub — chờ Bước 4 (cần train tiny CNN trước) |
| Tier 1 (YOLO) | `detection/yolo_detector.py`, `scripts/train_yolo.py`, `eval_yolo.py` | ⬜ Stub |
| Tier 2 (Thời gian + Fuzzy) | `temporal/window.py`, `features.py`, `fuzzy/membership.py`, `rules.py`, `inference.py` | ⬜ Stub |
| Ghép hệ thống | `camera/rtsp_client.py`, `ring_buffer.py`, `cascade/pipeline.py` | ⬜ Stub |
| Cảnh báo | `alert/zalo_client.py`, `actuator.py`, `manager.py` | ⬜ Stub |
| Dashboard | `server/api.py` | ⬜ Stub |
| Đánh giá | `evaluation/metrics.py`, `onfire_eval.py`, `ablation.py` | ⬜ Stub |
| Test đặc tả (đã viết đầy đủ, không phải stub) | `tests/test_fuzzy.py`, `test_temporal.py`, `test_edge_gate.py` | ✅ Đã viết — mô tả kịch bản đã biết đáp án, chờ code Tier 2 đạt |

**Model đã train:** chưa có model nào. `models/edge_gate/` và `models/yolo/` đang trống.

---

## 3. Dữ liệu

| Bộ | Ảnh | Ảnh nền | class_map | Trạng thái |
|---|---|---|---|---|
| Indoor Fire Smoke (Zenodo) | 5.000 | 0 | fire=0, smoke=1 ✅ đã xác minh | Sẵn sàng |
| Home-fire | 6.500 | 135 | fire=0, smoke=1 ✅ đã xác minh | Sẵn sàng |
| D-Fire | 21.527 | 9.838 | **smoke=0, fire=1** ⚠️ ngược, đã xác minh | Sẵn sàng, cần đổi mã lớp khi gộp |
| **Tổng dùng** | **33.055** | **9.973** | | Đã chốt — không dùng thêm nguồn nào nữa |

**MS-FSDB đã loại khỏi kế hoạch** (quyết định 11/09/2026): giấy phép chưa rõ, tải tay qua
Google Drive bị chặn bằng lệnh, và 3 nguồn trên đã đủ dữ liệu cho phạm vi đồ án. Ghi trong
`configs/datasets.yaml` (`ms_fsdb.status: LOAI_BO`) để trả lời khi hội đồng hỏi vì sao chỉ
dùng 3/4 bộ đã chọn ban đầu.

### Video tự quay (đóng góp riêng)

⬜ **Chưa quay video nào.** Cần: nhang bàn thờ, đèn LED đỏ, nắng qua rèm, khói bếp, hơi nước,
lửa thật (đối chứng an toàn) — mỗi loại ≥ 10 video. Xem `data/README.md` và
`docs/02_dataset_protocol.md` mục 5 để biết chi tiết an toàn khi quay lửa thật.

---

## 4. Sáu phát hiện quan trọng (dùng cho phần "Khó khăn & giải pháp" trong báo cáo)

1. **D-Fire đánh số lớp ngược** với 2 bộ kia — xác minh bằng 2 cách độc lập (đếm số liệu khớp
   README tác giả + nhìn ảnh). Nếu không phát hiện, mô hình sẽ học lửa thành khói.
2. **Bộ Zenodo không có ảnh nền nào** — một mình nó không dạy được model "cái gì không phải lửa".
3. **Ảnh gán nhãn "smoke" cho hơi nước và khói nhang** — không phải lỗi, mà là bằng chứng ủng hộ
   kiến trúc 3 tầng (Tier 1 định vị đúng, Tier 2 mới quyết định nguy hiểm hay không).
4. **Rủi ro mâu thuẫn nhãn** nếu trộn video nhiễu tự quay vào tập train YOLO dưới dạng ảnh nền.
5. **Ảnh trích từ ~400 video** (Home-fire) → nguy cơ rò rỉ dữ liệu nếu chia tập theo từng ảnh
   thay vì theo nhóm video gốc.
6. **Ảnh nền của D-Fire gần như toàn bộ là ngoài trời** (sườn đồi, toàn cảnh thành phố) — dạy
   được "cảnh ngoài trời không cháy" nhưng không dạy được "phòng khách có đèn đỏ không cháy".
   Khoảng trống này chỉ video tự quay mới lấp được.

---

## 5. Môi trường thực nghiệm

| Thành phần | Giá trị |
|---|---|
| Python | 3.12.3 |
| PyTorch | 2.11.0+cu128 (hỗ trợ `sm_120`) |
| GPU | NVIDIA RTX 5060 Laptop — đã kiểm chứng bằng phép tính ma trận thật, không chỉ `torch.cuda.is_available()` |
| Ultralytics, scikit-fuzzy | ⬜ Chưa cài |

Kết luận: **train được ngay trên máy, không cần Google Colab.**

---

## 6. Kiến trúc đọc nguồn video — cập nhật gần nhất

`RtspClient` (`src/firesmoke/camera/rtsp_client.py`) giờ nhận 3 loại nguồn qua cùng 1 tham số
`source`, vì `cv2.VideoCapture` xử lý cả 3 theo cùng cách:

| `source` | Dùng khi nào |
|---|---|
| `0` (số nguyên) | Webcam laptop — **test trước tiên**, không cần mạng/mật khẩu |
| Đường dẫn file `.mp4` | Test lặp lại được, tiện so sánh trước/sau khi sửa code |
| `"rtsp://...".` | Camera EZVIZ thật — **test cuối cùng** |

Thứ tự khuyến nghị: webcam → file video → RTSP thật. Chi tiết ở `docs/00_START_HERE.md`
(mục hỏi-đáp đầu file) và Bước 9.

---

## 6b. Pipeline chuẩn bị dữ liệu — đã chạy thành công (Bước 2)

| File | Xử lý gì | Kỹ thuật | Lệnh chạy |
|---|---|---|---|
| `data/convert.py` | Đổi mã lớp về hệ thống nhất theo `class_map`; đọc được cả 2 kiểu thư mục | Đọc nhãn theo dòng + tra `dict`; 2 hàm sinh (`generator`) riêng cho từng kiểu thư mục | `python scripts/prepare_data.py --only convert` |
| `data/merge.py` | Gộp 3 nguồn về `train/valid/test` thống nhất, thêm tiền tố tên nguồn | Bảng ánh xạ tên split (`val`→`valid`); `shutil.copy2` | `python scripts/prepare_data.py --only merge` |
| `data/split.py` | Sinh `data.yaml` cho Ultralytics (đường dẫn tuyệt đối) | Có sẵn hàm chia lại ngẫu nhiên theo seed, **không dùng mặc định** (xem lý do bên dưới) | Gọi tự động trong `--only merge` |
| `data/stats.py` | Kiểm tra rò rỉ dữ liệu giữa các tập | Phép giao `set` giữa tên file từng cặp split | Gọi tự động cuối `--only merge` |

**Output thực tế** (chạy trên toàn bộ dữ liệu thật, không phải mẫu thử):

```
indoor_fire_smoke      5000 anh  (test=750, train=3500, valid=750)
dfire                 21527 anh  (test=4306, train=17221)
home_fire              6500 anh  (test=1300, train=3900, val=1300)

=== Gop nguon ===
Tong so anh sau khi gop: 33027
Box lop 0 (fire):  23122   ← khớp đúng dự đoán ở mục 3
Box lop 1 (smoke): 18348   ← khớp đúng dự đoán ở mục 3

=== Kiem tra ro ri du lieu ===
[ok] Khong trung ten file giua cac split
```

### ⚠️ Quyết định đổi hướng thiết kế: không chia lại từ đầu theo video

Kế hoạch ban đầu là gộp hết ảnh rồi chia lại theo tỉ lệ 70/15/15, nhóm theo video gốc để
tránh rò rỉ dữ liệu. Khi viết `split.py`, kiểm tra tên file cả 3 nguồn thì **không tìm được
metadata đáng tin cậy để gom nhóm theo video** — Roboflow dùng hash ngẫu nhiên, Home-fire chỉ
đánh số thứ tự không kèm bảng ánh xạ video nguồn.

**Quyết định:** giữ nguyên tỉ lệ chia của từng nguồn gốc (qua `merge.py`) thay vì tự tạo rủi
ro rò rỉ mới bằng random shuffle không kiểm soát được. Hàm `split_dataset()` (random theo
seed) vẫn viết đầy đủ trong `split.py`, sẵn dùng nếu muốn ghi đè quyết định này, nhưng
`prepare_data.py` mặc định không gọi. Đây là **hạn chế cần nêu thẳng trong báo cáo**, không
phải bỏ sót — `check_split_leakage()` chỉ bắt được trùng tên file tuyệt đối, không bắt được
2 khung hình gần giống hệt nhau nhưng khác tên.

---

## 6c. Tier 0 — Risk Gate cổ điển — đã chạy thành công (Bước 3)

| File | Xử lý gì | Kỹ thuật | Hàm chính |
|---|---|---|---|
| `edge_gate/frame_diff.py` | Phát hiện chuyển động giữa 2 khung hình liên tiếp | Ảnh xám + `cv2.absdiff` + `cv2.threshold`, đếm tỉ lệ điểm ảnh đổi | `to_gray()`, `compute_motion_ratio()` |
| `edge_gate/color_mask.py` | Lọc màu lửa (YCbCr) và màu khói (HSV) | Tách kênh, so sánh ngưỡng bằng phép toán mảng NumPy (`&`) | `fire_mask_ycbcr()`, `smoke_mask_hsv()`, `mask_area_ratio()` |
| `edge_gate/coarse_flicker.py` | Ước lượng thô tần số nhấp nháy độ sáng | `collections.deque` giữ N giá trị gần nhất, `np.diff` + đếm đổi dấu → Hz | `CoarseFlickerDetector.update()` |
| `edge_gate/gate.py` | Gộp 3 nhánh trên thành 1 quyết định đánh thức Tier 1 | Cách "k trong n" (`min_branches_triggered`), đọc toàn bộ ngưỡng từ `configs/cascade.yaml` | `EdgeGate.process()` |

**Đã kiểm chứng bằng chạy thật** (không phải chỉ đọc code):

```
frame_diff qua webcam (ngồi yên):   motion_ratio dao động 0.0000-0.0015 (dưới ngưỡng 0.01)
color_mask trên ảnh dfire__AoF00001.jpg (có nhãn fire):
    fire ratio  = 0.0000091   ← gần như 0, xem phát hiện bên dưới
    smoke ratio = 0.0142
gate.py: EdgeGate khởi tạo + chạy process() qua webcam thành công, không lỗi
```

### ⚠️ Phát hiện thực nghiệm: luật màu thất bại đúng tại vùng lửa cháy sáng ban đêm

Ảnh `dfire__AoF00001.jpg` (rừng, ban đêm) có nhãn xác nhận **fire** tại pixel (163,396)-(314,487)
— đã tính tay từ toạ độ YOLO chuẩn hoá và kiểm tra khớp đúng vùng sáng trong ảnh. Nhưng
`fire_mask_ycbcr()` trả về gần như 0 tại chính vùng đó. Nguyên nhân: đốm lửa bị camera chụp
**cháy sáng (overexposed)** thành trắng/xanh-trắng, mất hết thông tin màu cam/đỏ vì cảm biến
bão hoà — nhãn đúng, code đúng theo luật đã định nghĩa, nhưng bản thân dữ liệu màu đầu vào đã
hỏng trước khi tới thuật toán. Đây là bằng chứng thực nghiệm (không phải suy luận) khớp với
hạn chế camera dân dụng đã nêu ở `docs/06_literature_review.md` (phân tích Ahn et al.) — dùng
được làm minh hoạ cho lý do Tier 0 cần nhiều nhánh độc lập, không chỉ dựa vào màu sắc.

### Hai lỗi môi trường đã gặp và cách sửa (ghi lại để không lặp lại)

1. **`ModuleNotFoundError: No module named 'firesmoke'`** — package chưa cài ở dạng editable.
   Sửa: `pip install -e .` (đúng lệnh Bước 0 trong `docs/00_START_HERE.md`, dễ bỏ sót lúc đầu).
2. **`FileNotFoundError: configs/cascade.yaml`** khi chạy script từ thư mục khác thư mục gốc
   dự án — đường dẫn tương đối phụ thuộc `cwd` lúc chạy lệnh, không phải vị trí file script.
   Sửa: dùng `firesmoke.config.load_config("cascade")` (tính đường dẫn tuyệt đối từ
   `PROJECT_ROOT`) thay vì tự `open("configs/cascade.yaml")`.

---

## 7. Việc tiếp theo (theo thứ tự ưu tiên) — cập nhật 16/09/2026

Tier 0 đã xong cả 4 nhánh (3 cổ điển + CNN), quantize đã chốt giữ FP32, ring buffer đã có test.
Tier 1 (YOLO) đã có baseline. **Nút thắt lớn nhất hiện tại: chưa quay video nhiễu** — nó chặn
cả `tune_gate.py` (Bước 5) lẫn toàn bộ đánh giá cuối (Bước 10).

1. **Quay video nhiễu tại nhà** — đây giờ là **đường găng thật sự** của đồ án, chặn 2 bước lớn.
   Tối thiểu 12 video (2/loại × 6 loại) là đủ để mở khoá `tune_gate.py`; bộ đầy đủ 42 video
   cần cho Bước 10. Không rút ngắn được bằng cách làm nhanh hơn, chỉ có thể bắt đầu sớm hơn.
2. **Cải thiện recall(fire) của YOLO** — hiện 0.690 trên tập test, đã truy được nguyên nhân
   (D-Fire chiếm 68% tập test, recall riêng nhóm này chỉ 0.623 do lửa nhỏ/xa/ban đêm).
   Thử theo thứ tự rẻ→đắt: `--imgsz 960` → `--aug fire` → `yolov8s`. Ghi từng lần vào `docs/04`.
3. **Viết `tune_gate.py`** ngay khi có ≥12 video — quét ngưỡng trên CSV giá trị thô thay vì
   chạy lại video (mẹo đã ghi trong docstring), xuất bảng + đồ thị recall/số lần đánh thức.
4. **Xác minh Zalo OA** — hạng mục tồn đọng từ tuần 1, rủi ro cao nhất vì phụ thuộc chính sách
   nền tảng. Cần biết sớm để kịp chuyển phương án dự phòng.
5. Đọc thêm 1 bài trong `docs/06_literature_review.md` mục 4, ưu tiên de Venâncio 2023.
6. (Tuỳ chọn, khi rảnh) Train CNN tự thiết kế thêm 60-100 epoch — nó **chưa hội tụ** ở epoch 30,
   để biết phương án dự phòng của Tier 0 mạnh tới đâu.
