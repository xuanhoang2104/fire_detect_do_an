# Báo cáo kỹ thuật — Kết nối camera EZVIZ thật vào hệ thống (Bước 9, phần camera)

> Ghi lại **toàn bộ quá trình** từ lúc kích hoạt camera đến khi Tier 0 chạy được trên luồng
> video thật, ngày **17/09/2026**. Viết đủ chi tiết để (1) làm lại được nếu đổi camera/đổi mạng,
> (2) dùng cho mục "Triển khai thực tế" và "Khó khăn & giải pháp" trong báo cáo bảo vệ.
>
> ⚠️ Tài liệu này **không ghi mật khẩu thật**. Mọi chỗ cần mật khẩu dùng `<MAT_KHAU_ADMIN>`.
> Mật khẩu thật chỉ nằm trong `configs/camera.local.yaml` (đã `.gitignore`).

---

## 0. Tóm tắt kết quả

| Hạng mục | Kết quả |
|---|---|
| Camera | EZVIZ **CS-H1c** (1080P) — không phải C1C-B như tài liệu ghi ban đầu |
| Địa chỉ trong mạng nhà | `192.168.1.8` |
| Luồng RTSP | `rtsp://admin:<MAT_KHAU_ADMIN>@192.168.1.8:554/H.264` — **đọc được** |
| Thông số luồng gốc | **1920×1080, 15 fps**, H.264 |
| Đọc qua `RtspClient` | 147 khung / 15 giây, **9,66 fps** (mục tiêu 10), 0 lần mất kết nối |
| Tier 0 trên camera thật | Chạy đầy đủ 20 giây, 176 khung, 0 lần mất kết nối |
| Code mới | `RtspClient` hoàn chỉnh + `test_camera.py` + nối `run_edge_gate.py` + **14 test tự động đạt** |
| Phát hiện quan trọng | Ban đêm (hồng ngoại) Tier 0 **kích hoạt 100% khung hình** trên cảnh tĩnh không có gì — xem mục 5 |

Hai nguyên nhân gây mất thời gian nhất (ghi lại để lần sau không vấp lại):
1. **RTSP tắt mặc định** trên CS-H1c — phải bật trong app.
2. **Mật khẩu RTSP là mật khẩu admin tự đặt**, không phải "Verification Code" in dưới đáy camera.

---

## 1. Thông tin phần cứng (đọc từ nhãn dưới đáy camera)

| Trường | Giá trị |
|---|---|
| Model | **CS-H1c (1080P)** |
| Firmware | R101-1G2WR |
| Nguồn | 5V ⎓ 1A, tối đa 3W |
| Ngày sản xuất | 03/2026 |
| Verification Code | 6 chữ in hoa (dùng để **thêm camera vào app**, KHÔNG dùng cho RTSP — xem Bước 8) |

Phía máy tính: PC `192.168.1.2`, card mạng "Wi-Fi 2", router `192.168.1.1` — cùng dải
`192.168.1.x` với camera.

---

## 2. Nhật ký từng bước

### Bước 1 — Kích hoạt camera, xem hình qua EZVIZ Studio

Camera được thêm vào tài khoản EZVIZ, xem trực tiếp được trên ứng dụng EZVIZ Studio (máy tính)
lúc 00:45. Hình hiển thị là **ảnh xám** — camera đã tự chuyển sang **chế độ hồng ngoại** ban đêm.

> ⚠️ Xem được hình trong EZVIZ Studio **không chứng minh** camera nằm cùng mạng nội bộ:
> EZVIZ truyền hình qua **đám mây (P2P)**. Phải tách riêng việc kiểm tra mạng nội bộ (Bước 4).

### Bước 2 — Làm rõ kiến trúc: không có bước "nạp model vào camera"

Câu hỏi đặt ra lúc này là "tích hợp nén model vào camera". Làm rõ:

- CS-H1c **không có chip AI** → không cài được model lên camera.
- Camera chỉ **phát video qua RTSP**; model chạy trên máy tính:
  `Camera ──RTSP──► Máy tính (Tier 0 → YOLO → Tier 2) ──► Cảnh báo`
- Nén model: đã kết luận ở Bước 5 là **giữ FP32** (INT8 không nhanh hơn trên máy này) →
  tích hợp camera **không cần nén gì**.

### Bước 3 — Đo trước tác động của ảnh hồng ngoại lên Tier 0

Vì ảnh chụp màn hình là ảnh xám, đo ngay 2 nhánh màu của Tier 0 trên ảnh xám giả lập
(B = G = R, cảnh không có lửa):

| Nhánh | Tỉ lệ điểm ảnh | Ngưỡng | Kích hoạt |
|---|---|---|---|
| Màu lửa (YCbCr) | 0,000 | 0,01 | Không — **mù hoàn toàn** |
| Màu khói (HSV) | **0,704** | 0,02 | **Có** — dù không có khói |

Nguyên nhân: ảnh xám có độ bão hoà S = 0 ở mọi điểm → thoả luật "khói = vùng ít màu" khắp nơi;
lửa cần Cr cao (thiên đỏ) mà ảnh xám không còn màu. Kết quả này được **xác nhận lại trên
camera thật** ở mục 4.3.

### Bước 4 — Đọc nhãn camera → phát hiện sai model trong tài liệu

Nhãn ghi **CS-H1c**, trong khi toàn bộ tài liệu và code ghi "EZVIZ C1C-B". Đã sửa ở 6 file:
`README.md`, `docs/00_START_HERE.md`, `docs/01_architecture.md`, `docs/06_literature_review.md`,
`docs/08_technical_report.md`, `src/firesmoke/camera/rtsp_client.py`.

Lý do quan trọng: CS-H1c là dòng giá rẻ đời mới, **không chắc hỗ trợ RTSP** như dòng cũ — không
thể mặc định cách kết nối giống C1C-B.

### Bước 5 — Tìm IP camera trong mạng nhà (3 lần quét, mỗi lần mở rộng phạm vi)

**Lần 1 — Bảng ARP của máy tính** (thiết bị máy tính vừa giao tiếp gần đây):
3 thiết bị, **không có thiết bị nào mở cổng 554**. → Chưa kết luận được, vì camera có thể chưa
nằm trong bảng ARP.

**Lần 2 — Quét toàn dải `192.168.1.1–254`, cổng 554** (254 kết nối TCP chạy song song):
**không thiết bị nào mở cổng 554**.

**Lần 3 — Ping toàn dải để làm đầy bảng ARP, rồi kiểm tra các cổng đặc trưng EZVIZ/Hikvision**
(80, 554, 8000, 9010):

| IP | MAC | Cổng mở | Nhận định |
|---|---|---|---|
| 192.168.1.1 | a0-09-2e-… | 80 | Router |
| 192.168.1.3 / .4 / .7 | MAC ngẫu nhiên hoá | – | Điện thoại/laptop (bit "locally administered") |
| 192.168.1.5 | d0-59-19-… | – | Thiết bị khác |
| **192.168.1.8** | 2c-cc-7a-… | **8000, 9010** | **Camera** — cặp cổng 8000 (SDK Hikvision) + 9010 (EZVIZ) là dấu hiệu đặc trưng |

**Kiểm tra sâu `192.168.1.8`** trên 12 cổng (80, 443, 554, 1554, 2020, 5544, 8000, 8080, 8554,
8899, 9010, 10554): chỉ **8000 và 9010** mở; **không cổng RTSP nào mở**.

**Kết luận lúc này:** camera ở cùng mạng nội bộ nhưng **chưa phát RTSP** — hoặc bị tắt, hoặc
model không hỗ trợ.

### Bước 6 — Xác nhận IP bằng app EZVIZ

App EZVIZ (điện thoại) → **"Xem trực tiếp qua LAN"** liệt kê thiết bị
`CS-H1c-R101-1G2…BK2737047` tại **`IP: 192.168.1.8:8000`** — khớp kết quả quét. App tự dùng cổng
8000 (giao thức riêng Hikvision/EZVIZ) để xem qua LAN, không dùng RTSP.

### Bước 7 — Bật RTSP

Trong app: camera → Cài đặt → **"Cài đặt Dịch vụ Cục bộ"** → công tắc **RTSP** (mặc định **tắt**).
Mô tả của app: *"Khi được kích hoạt, nó sẽ cho phép giao tiếp với phần mềm quản lý khách hàng
thông qua một cổng không mã hoá để cải thiện tính tương thích."*

| Thời điểm | Cổng 554 | Ghi chú |
|---|---|---|
| Mới mở màn hình cài đặt | Đóng | Quét quá sớm — chưa bật/chưa lưu |
| Sau khi bật công tắc **và bấm "Lưu"** | **Mở** | Thiếu bước "Lưu" thì cài đặt không được ghi |

### Bước 8 — Thử bằng VLC (loại trừ lỗi code trước khi viết code)

VLC → Media → Open Network Stream → `rtsp://192.168.1.8:554/H.264`

- VLC **hiện hộp thoại hỏi tên đăng nhập / mật khẩu** → nhập `admin` + mật khẩu admin.
- **Lên hình trực tiếp**: 1920×1080, logo EZVIZ, đồng hồ `17-09-2026 01:16:13`, ảnh xám hồng ngoại.

→ Đường dẫn `/H.264` đúng, camera phát được RTSP. Mọi lỗi sau đó chắc chắn **không phải do camera
hay mạng**.

### Bước 9 — OpenCV báo `401 Unauthorized` (mất thời gian nhất)

Thử đọc bằng `cv2.VideoCapture(url, cv2.CAP_FFMPEG)`, dùng Verification Code làm mật khẩu:

| Biến thể thử | Kết quả |
|---|---|
| `admin` + mã xác thực (chữ HOA), `/H.264` | 401 Unauthorized |
| `admin` + mã xác thực (chữ thường), `/H.264` | 401 Unauthorized |
| `admin` + mã xác thực, `/Streaming/Channels/101` | 401 Unauthorized |
| `admin` + mã xác thực, `/ch1/main/av_stream` | 401 Unauthorized |

**Cách suy luận:** cả 4 đều ra **401** chứ không phải **404 Not Found** hay "không kết nối được"
→ máy chủ RTSP **đã nhận kết nối và nhận đường dẫn**, chỉ **từ chối thông tin đăng nhập**. Nên
đổi đường dẫn là vô ích; vấn đề nằm ở mật khẩu. Trong khi VLC vào được → VLC dùng mật khẩu khác.

**Nguyên nhân thật:** thứ nhập vào hộp thoại VLC là **mật khẩu admin tự đặt**, không phải
Verification Code in trên nhãn.

### Bước 10 — Ký tự đặc biệt trong mật khẩu phải mã hoá URL

Mật khẩu admin có ký tự `@`. Trong cú pháp `rtsp://user:pass@host`, ký tự `@` là **dấu phân cách**
giữa phần đăng nhập và địa chỉ máy — để nguyên sẽ bị hiểu sai địa chỉ. Phải mã hoá:

| Ký tự | Mã hoá |
|---|---|
| `@` | `%40` |
| `:` | `%3A` |
| `/` | `%2F` |
| `#` | `%23` |

Sau khi đổi: `cv2.VideoCapture(...).read()` → **`(1080, 1920, 3)` — đọc được khung hình thật.**
Ảnh khung hình đầu tiên lưu tại `logs/camera/rtsp_first_frame_1080p.jpg`.

### Bước 11 — Lưu cấu hình an toàn

Tạo `configs/camera.local.yaml`:

```yaml
camera:
  source: "rtsp://admin:<MAT_KHAU_ADMIN_DA_MA_HOA_URL>@192.168.1.8:554/H.264"
```

- File khớp mẫu `configs/*.local.yaml` trong `.gitignore` (dòng 23) → không bao giờ bị commit.
- `load_config("camera")` tự gộp `camera.local.yaml` đè lên `camera.yaml` — đã kiểm tra, trả về
  đúng luồng RTSP.
- `configs/camera.yaml` (được commit) vẫn giữ `source: 0` (webcam) làm mặc định.

---

## 3. Tích hợp vào code dự án

### 3.1 `src/firesmoke/camera/rtsp_client.py` — trước là khung rỗng, nay đã cài đặt đầy đủ

Một lớp duy nhất đọc được **webcam / file video / RTSP** qua cùng giao diện
`for frame, timestamp in client.stream()`.

| Thành phần | Kỹ thuật | Vì sao |
|---|---|---|
| `_open()` — RTSP | `OPENCV_FFMPEG_CAPTURE_OPTIONS = "rtsp_transport;tcp"` đặt **trước** khi mở; `CAP_FFMPEG` | UDP mất gói → ảnh vỡ/nhoè trên wifi trong nhà. Đặt sau khi mở thì FFmpeg không đọc |
| `_open()` — timeout | `CAP_PROP_OPEN_TIMEOUT_MSEC`, `CAP_PROP_READ_TIMEOUT_MSEC` = `stale_frame_timeout_sec` | Không có timeout thì khi rút mạng/tắt camera, `read()` có thể **treo vô hạn** — vòng tự kết nối lại không bao giờ chạy tới |
| `_open()` — bộ đệm | `CAP_PROP_BUFFERSIZE = 1` | Tránh xử lý hình của vài giây trước (độ trễ tích luỹ) |
| `_open()` — webcam Windows | `CAP_DSHOW` | Mở webcam nhanh hơn backend mặc định |
| `_connect_with_retry()` | Thử lại sau `reconnect_interval_sec`; `max_reconnect_attempts = None` → vô hạn | Hệ thống 24/7: mất wifi không được làm chương trình thoát âm thầm |
| `stream()` — nguồn trực tiếp | **Vẫn đọc mọi khung** để xả hàng đợi, chỉ **trả ra** khung khi tới hạn theo `time.monotonic()` | Giữ độ trễ thấp; `monotonic` không nhảy lùi khi đồng bộ đồng hồ |
| `stream()` — file video | Bỏ khung theo **số thứ tự** (bước nhảy = fps gốc / fps mục tiêu); timestamp = thời điểm trong video | Bỏ theo đồng hồ thật là sai: file đọc nhanh hơn thời gian thực → bị bỏ gần hết |
| `stream()` — kết thúc | Webcam rút / hết file → `return`; RTSP mất khung → kết nối lại | Hết file là bình thường, không phải lỗi |
| `is_stale()` | So `time.monotonic()` với lúc nhận khung cuối | Phát hiện camera "sống nhưng không gửi hình" |
| `redact()` | Regex thay mật khẩu bằng `***` trong mọi thông báo | Log hay bị chụp màn hình gửi đi — không để lộ mật khẩu camera |
| `looks_infrared()` | Lấy mẫu thưa, đo chênh lệch trung bình giữa 3 kênh B/G/R < 3 | Đánh dấu khung hồng ngoại để đọc kết quả Tier 0 cho đúng |
| Thông báo lỗi RTSP | Gợi ý kiểm tra theo thứ tự: bật RTSP? VLC? mật khẩu admin? `@`→`%40`? | Đúng 4 lỗi đã gặp thật ở mục 2 |

### 3.2 `scripts/test_camera.py` — trước là khung rỗng, nay đã cài đặt

Công cụ kiểm tra nguồn video **trước khi** ghép vào pipeline:

```powershell
python scripts/test_camera.py --rtsp                     # camera thật, có cửa sổ hình
python scripts/test_camera.py --rtsp --seconds 15 --headless   # chỉ in số liệu
python scripts/test_camera.py --webcam                   # webcam laptop
python scripts/test_camera.py --rtsp --raw               # xem đúng độ phân giải gốc
```

In ra: thời gian mở kết nối, độ phân giải/fps gốc, fps xử lý thực tế, khoảng cách khung trung
bình/lớn nhất, số khung hồng ngoại, số lần kết nối lại, giới hạn Nyquist. Khi test, số lần thử
lại bị giới hạn 2 → sai mật khẩu thì báo lỗi ngay thay vì treo.

### 3.3 `scripts/run_edge_gate.py` — chuyển sang đọc qua `RtspClient`

- `--video` giờ **không bắt buộc**: bỏ trống → dùng nguồn trong `configs/camera.yaml`
  (+ `camera.local.yaml`) → **chạy thẳng trên camera thật**.
- `--fps` mặc định lấy `target_fps` trong config và truyền đúng giá trị đó cho cả `RtspClient`
  lẫn `EdgeGate`.
- Thêm `--seconds`, `--quiet`, bắt `Ctrl+C` để vẫn in tổng kết, nhãn **HONG NGOAI** trên màn hình
  và trong log, thống kê số lần kết nối lại.

### 3.4 `tests/test_rtsp_client.py` — 14 test mới, không cần camera

Tự tạo file video 2 giây (25 fps), mỗi khung một độ sáng riêng để truy vết.

| Nhóm | Kiểm tra |
|---|---|
| Cấu hình | Chuỗi `"0"` → webcam số 0; phân loại RTSP / webcam / file |
| `redact` | Mật khẩu bị ẩn; nguồn không có mật khẩu giữ nguyên |
| File video | 25 fps → mục tiêu 5 fps giữ đúng 10/50 khung; timestamp 0,0 / 0,2 / 0,4 s; resize đúng kích thước; hết file dừng bình thường; file không tồn tại báo lỗi ngay; `close()` dừng stream |
| `is_stale` | Chưa mở → không "cũ"; vừa đọc → không; quá timeout → có |
| RTSP | Hết số lần thử → `ConnectionError`, **thông báo không chứa mật khẩu** |
| `looks_infrared` | Ảnh xám → có; ảnh màu → không |

```
pytest tests/test_rtsp_client.py tests/test_ring_buffer.py -q
22 passed in 2.73s
```

---

## 4. Kết quả chạy thật

### 4.1 Luồng camera qua `RtspClient` (15 giây)

```
Nguon   : rtsp://admin:***@192.168.1.8:554/H.264
Mo ket noi mat   : 2.17 giay
Do phan giai goc : (1920, 1080)  |  fps goc: 15.0
Khung hinh xu ly : 640x384
So khung hinh        : 147  trong 15.1 giay
FPS thuc te          : 9.66  (muc tieu 10)
Khoang cach khung    : trung binh 103 ms, lon nhat 219 ms
Khung hinh hong ngoai: 147/147
So lan ket noi lai   : 0
```

### 4.2 Hồi quy: Tier 0 trên file video lửa (`posVideo2.871.avi`)

```
Tong: 170 khung hinh, kich hoat 170 (100.0%)
Khung hinh hong ngoai: 0/170 (0.0%)
```

Vẫn kích hoạt 100% như trước. Số khung giảm từ 510 xuống 170 — xem mục 5.4 (đây là **sửa lỗi**,
không phải thay đổi hành vi ngoài ý muốn).

### 4.3 Tier 0 đầy đủ trên camera thật — ban đêm, cảnh tĩnh, **không có lửa/khói** (20 giây)

```
frame     1  triggered=True  motion=0.0000  fire=0.0000  smoke=0.4779  flicker=0.00Hz  branches=1  [HONG NGOAI]
frame    21  triggered=True  motion=0.0000  fire=0.0000  smoke=0.4793  flicker=2.50Hz  branches=2  [HONG NGOAI]
frame    41  triggered=True  motion=0.0000  fire=0.0000  smoke=0.4784  flicker=0.71Hz  branches=1  [HONG NGOAI]
...
Tong: 176 khung hinh, kich hoat 176 (100.0%)
Khung hinh hong ngoai: 176/176 (100.0%)
So lan ket noi lai camera: 0
```

(fps in ra là 8,79 vì thời gian đo gồm cả ~2 giây mở kết nối; tốc độ đọc thực ~9,7 fps như mục 4.1.)

---

## 5. Phát hiện từ camera thật

### 5.1 Ban đêm, Tier 0 mất tác dụng hoàn toàn — xác nhận trên dữ liệu thật

| Nhánh | Giá trị trên cảnh tĩnh không có gì | Ngưỡng | Hệ quả |
|---|---|---|---|
| Chuyển động | 0,0000 | 0,01 | Đúng (cảnh tĩnh) |
| Màu lửa | 0,0000 | 0,01 | **Mù** — không bao giờ kích hoạt kể cả khi cháy thật |
| Màu khói | **≈ 0,478** | 0,02 | **Luôn kích hoạt** (gấp 24 lần ngưỡng) |
| Nhấp nháy thô | 0,71 – 2,50 Hz | 1 – 15 Hz | **Kích hoạt lúc có lúc không** trên cảnh không có gì (xem 5.2) |

Với quy tắc gộp OR (`min_branches_triggered = 1`): **100% khung hình kích hoạt** → mỗi khung
đánh thức YOLO → mất toàn bộ tác dụng tiết kiệm tài nguyên, vi phạm ràng buộc
`max_wakeups_per_hour = 12`. Đây là **kịch bản cốt lõi, không phải trường hợp hiếm**: cháy nhà
hay xảy ra ban đêm khi mọi người ngủ — đúng lúc camera ở chế độ hồng ngoại.

Trên ảnh xám giả lập (Bước 3) nhánh khói là 70%; trên camera thật là 48% — khác con số nhưng
cùng kết luận.

### 5.2 Phát hiện mới: nhánh nhấp nháy bắt nhiễu cảm biến trên cảnh tĩnh

Cảnh hoàn toàn tĩnh (chuyển động = 0) nhưng nhánh nhấp nháy vẫn đo được 0,71–2,50 Hz. Nguyên
nhân: `coarse_flicker.py` đếm **số lần đạo hàm độ sáng đổi dấu** mà **không có ngưỡng biên độ** —
nhiễu cảm biến hồng ngoại làm độ sáng trung bình dao động rất nhỏ (dưới 1 mức xám) vẫn tạo ra đổi
dấu. Cần bổ sung **biên độ dao động tối thiểu** trước khi tính tần số (chưa sửa — ghi nhận).

### 5.3 Giới hạn tần số do camera chỉ phát 15 fps

Camera phát **15 fps**, hệ thống xử lý 10 fps → theo định lý Nyquist, Bước 7 chỉ đo được nhấp nháy
tới **5 Hz** (ở 10 fps), tối đa 7,5 Hz nếu xử lý đủ 15 fps. Cận trên `max_freq_hz: 15` trong
`cascade.yaml` **không bao giờ đạt được** với camera này.

### 5.4 Sửa lỗi ngầm: trước đây tần số nhấp nháy trên file video bị tính sai 3 lần

Trước khi có `RtspClient`, `run_edge_gate.py` đọc **mọi** khung của `posVideo2.871.avi` (30 fps,
510 khung) nhưng khai báo `EdgeGate(fps=10)`. Nhánh nhấp nháy quy đổi số lần đổi dấu ra Hz theo
fps khai báo → **tần số in ra thấp hơn thực tế 3 lần** (các giá trị 1–3,5 Hz ghi trong báo cáo
Bước 3 thực chất tương ứng khoảng 3–10 Hz). Nay `RtspClient` bỏ khung đúng về 10 fps (510 → 170
khung) nên fps khai báo khớp dữ liệu thật. **Cần chạy lại số liệu nhấp nháy của Bước 3 nếu đưa
vào báo cáo.**

### 5.5 Méo tỉ lệ khung hình khi resize

Ảnh gốc 1920×1080 (**16:9**) được resize về `frame_size: [640, 384]` (**5:3**) → ảnh bị **kéo giãn
dọc khoảng 6,7%**. Ảnh hưởng nhỏ tới các nhánh tính theo tỉ lệ diện tích, nhưng làm méo hình dạng
ngọn lửa. Đề xuất đổi thành `[640, 360]` (chưa sửa — cần quyết định vì ảnh hưởng số liệu đã đo).

---

## 6. Bảng sự cố và cách xử lý

| # | Sự cố | Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|---|---|
| 1 | Tưởng camera cùng mạng vì xem được hình | EZVIZ Studio có hình | Hình đi qua đám mây | Quét mạng nội bộ riêng |
| 2 | Tài liệu ghi sai model | Nhãn ghi CS-H1c | Giả định ban đầu | Sửa 6 file |
| 3 | Quét ARP không thấy camera | 3 thiết bị, không cổng 554 | ARP chỉ chứa thiết bị vừa giao tiếp | Ping toàn dải rồi quét lại |
| 4 | Không có cổng RTSP nào mở | Chỉ 8000, 9010 | RTSP tắt mặc định | Bật trong "Cài đặt Dịch vụ Cục bộ" |
| 5 | Bật rồi vẫn đóng | Quét ngay sau khi mở màn hình | Chưa bấm "Lưu" | Bật + **Lưu** |
| 6 | OpenCV `401 Unauthorized` | VLC vào được, code không | Dùng nhầm Verification Code | Dùng **mật khẩu admin** |
| 7 | Mật khẩu có `@` | URL bị hiểu sai | `@` là dấu phân cách trong URL | Mã hoá `@` → `%40` |
| 8 | Chạy lệnh PowerShell lỗi `Set-Location` | Đường dẫn có khoảng trắng | Thiếu ngoặc kép | `cd "D:\fpt\do an\FIRE_SMOKE_DETECT"` |

---

## 7. Bảo mật

- Mật khẩu chỉ nằm trong `configs/camera.local.yaml` (đã `.gitignore`); mọi log in ra đều qua
  `redact()` → hiện `admin:***`.
- ⚠️ **Mật khẩu admin và Verification Code đã từng được dán vào cửa sổ chat** trong quá trình
  cài đặt. Rủi ro thấp (RTSP chỉ truy cập được từ **cùng mạng wifi nhà**), nhưng nên **đổi mật khẩu
  admin** trong app EZVIZ rồi cập nhật lại `camera.local.yaml`.
- RTSP của CS-H1c là **cổng không mã hoá** (chính app đã cảnh báo) → chỉ dùng trong mạng nhà,
  **không mở cổng 554 ra Internet** trên router.

---

## 8. Việc tiếp theo

1. **Xử lý chế độ hồng ngoại cho Tier 0** (ưu tiên cao nhất): khi `looks_infrared()` đúng → tắt 2
   nhánh màu, chỉ dựa vào chuyển động + nhấp nháy + CNN. Đo lại tỉ lệ kích hoạt ban đêm.
2. **Thêm ngưỡng biên độ cho nhánh nhấp nháy** (mục 5.2).
3. **Kiểm tra YOLO trên ảnh hồng ngoại** — model được train gần như toàn bộ bằng ảnh màu.
4. Chạy lại số liệu nhấp nháy của Bước 3 với fps đúng (mục 5.4).
5. Quyết định `frame_size` 640×384 hay 640×360 (mục 5.5).
6. Đổi mật khẩu admin camera (mục 7).
7. Quay video nhiễu + lửa thật **bằng chính camera này**, cả ngày lẫn đêm.

---

## 9. Lệnh tham khảo

```powershell
cd "D:\fpt\do an\FIRE_SMOKE_DETECT"

# Kiểm tra camera
python scripts/test_camera.py --rtsp
python scripts/test_camera.py --rtsp --seconds 15 --headless

# Tier 0 trên camera thật (nguồn lấy từ configs/camera.local.yaml)
python scripts/run_edge_gate.py --show
python scripts/run_edge_gate.py --seconds 60 --quiet

# YOLO trên camera thật
yolo predict model=runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt source="rtsp://admin:<MAT_KHAU_ADMIN>@192.168.1.8:554/H.264" conf=0.25 show=True

# Test tự động
pytest tests/test_rtsp_client.py -v
```
