# Yêu cầu quay video — gửi nhóm (bản đầy đủ, 02/10/2026)

> Copy nguyên văn phần **"📋 YÊU CẦU QUAY VIDEO"** để gửi vào nhóm chat (nhớ điền deadline). Phần
> **"Ghi chú kỹ thuật"** ở cuối chỉ để lưu trong dự án, không cần gửi.
>
> **Vì sao cần quay thêm** — model nhận diện lửa/khói (YOLO) đang yếu ở 5 chỗ, đã đo bằng số liệu
> (`docs/04_experiment_log.md`, Nhận định 8–15):
>
> | Điểm yếu | Số đo |
> |---|---|
> | Lửa ban đêm (camera hồng ngoại) | Chỉ bắt được 9–16% đám lửa; model "học thuộc" 2 video train |
> | Lửa nhỏ / mới bắt đầu | Phút đầu của video cháy bếp: chỉ 3–11% khung hình |
> | Khói | Video tự quay: 43% khung; phòng đầy khói: 13%; ban đêm: 8–28% |
> | Báo nhầm | Đèn LED đỏ bị nhận là lửa 79–88% khung; nắng qua rèm bị nhận là khói 42% |
> | Camera lạ (mắt cá, độ phân giải thấp) | Lửa lớn rõ ràng vẫn chỉ bắt được tối đa 29% khung |
>
> Hai lần thử dùng ảnh xám và ảnh giả lập hồng ngoại **không thay được dữ liệu thật** → cần quay thêm.
> Bài học quan trọng nhất: **đa dạng quan trọng hơn số lượng** — 10 video ở 10 chỗ khác nhau có giá
> trị hơn 50 video ở cùng một chỗ.

---

## 📋 YÊU CẦU QUAY VIDEO — ĐỒ ÁN CẢNH BÁO CHÁY

Chào mọi người! Hệ thống đã nhận ra lửa ban ngày khá tốt, nhưng còn **bỏ sót lửa ban đêm, lửa nhỏ mới
bắt đầu, và khói**, đồng thời **hay báo nhầm đèn đỏ thành lửa**. Nhóm mình cần quay thêm video để dạy lại.
Yêu cầu chia 2 phần: **ban đêm** và **ban ngày** — mỗi người nhận 1–2 nhóm.

### 🎥 Thiết bị quay

- **Ưu tiên camera an ninh** (camera EZVIZ của nhóm, hoặc camera an ninh nhà bạn: Imou, Tapo,
  Hikvision…). Ghi hình bằng app của camera rồi xuất file video.
- **Phần ban đêm BẮT BUỘC dùng camera an ninh.** Điện thoại quay đêm vẫn ra hình có màu, không giống
  hình camera an ninh ban đêm.
- **Phần ban ngày:** camera an ninh vẫn tốt nhất. Riêng nhóm **E (vật dễ nhầm)** có thể dùng điện thoại
  nếu không có camera.
- **Kiểm tra chế độ ban đêm:** tắt đèn phòng, hình chuyển sang **đen trắng** là đúng. Hình còn màu =
  phòng chưa đủ tối.

### 📏 Quy tắc chung cho MỌI video

- 📌 **Đặt camera cố định** như khi lắp thật: trên kệ cao hoặc gắn tường, **nhìn chéo xuống**. Không
  cầm tay, không di chuyển camera trong lúc quay.
- ⏱️ Mỗi video **60–90 giây**.
- 🏠 **Mỗi video một chỗ khác nhau** — đổi phòng, hoặc ít nhất đổi góc camera và khoảng cách. Quay 5
  video ở cùng một chỗ gần như không giúp được gì.
- ✍️ Khi gửi, nhắn kèm **1 dòng mô tả**: phòng nào, vật cách camera bao nhiêu mét, ngày hay đêm.
  Ví dụ: *"lua_dem_MinhAnh_01 — phòng khách, nến cách camera 4 m"*.
- 📁 Đặt tên file: `<loại>_<dem|ngay>_<họ tên>_<số>.mp4` — ví dụ `lua_dem_MinhAnh_01.mp4`,
  `denled_ngay_MinhAnh_02.mp4`.
- 📤 Gửi **file gốc** (không nén, không cắt ghép, không thêm chữ/nhạc) vào link Drive chung.

### 🔥 An toàn khi quay có lửa (nhóm A, C, D)

- Chỉ đốt **lửa nhỏ** (nến, mẩu giấy, vải vụn) trong **khay hoặc chậu kim loại**, đặt trên nền không cháy.
- Để sẵn **xô nước hoặc bình chữa cháy** ngay cạnh. **Không bao giờ rời mắt** khỏi lửa.
- Tránh xa rèm, giấy, đồ gỗ. Dập tắt hẳn rồi mới tắt máy quay.
- **Bắt đầu quay TRƯỚC khi châm lửa**, quay liên tục từ lúc mồi lửa đến khi cháy ổn định — hệ thống cần
  thấy giai đoạn lửa **mới bắt đầu và lớn dần**.

---

### 🌙 PHẦN 1 — BAN ĐÊM (phòng tối, camera chế độ đen trắng)

**Nhóm A — Lửa ban đêm** · khoảng **8 video** · *quan trọng nhất*

| Video | Quay gì |
|---|---|
| 1–2 | **Lửa nhỏ ở xa**: 1 cây nến hoặc mẩu giấy, cách camera **3–5 m** |
| 3–4 | Lửa vừa ở **phòng khác, góc khác** (phòng khách, bếp, hành lang, phòng ngủ) |
| 5–6 | **Vật cháy khác nhau**: giấy, nến, vải vụn, bìa carton |
| 7–8 | Lửa gần (1–2 m) **có khói bốc lên** (giấy hơi ẩm) |

**Nhóm B — Nhiễu ban đêm (KHÔNG có lửa)** · khoảng **10 video**, mỗi video 60 giây

| Loại | Số video | Quay gì |
|---|---|---|
| 🔴 Đèn LED đỏ | 3 | Đèn thờ, đèn ngủ đỏ, đèn trang trí đỏ — mỗi video một loại đèn / một chỗ |
| 💡 Đèn ngủ, đèn bàn | 2 | Đèn sáng trắng/vàng trong phòng tối |
| 📺 TV, màn hình | 2 | TV hoặc màn hình máy tính đang phát hình |
| 🕯️ Nhang | 2 | Thắp 1–3 cây nhang trên bàn thờ, để khói bay tự nhiên |
| 🚶 Người đi lại | 1 | Đi qua lại, lại gần camera, mặc áo sáng màu |

**Nhóm C — Lửa + đèn đỏ cùng lúc** *(nếu còn sức)* · **2–3 video** — trong cùng khung hình có cả đèn
LED đỏ đang sáng và một ngọn nến. Tuân thủ đầy đủ quy tắc an toàn.

---

### ☀️ PHẦN 2 — BAN NGÀY (phòng có đèn hoặc ánh sáng tự nhiên, camera chế độ màu)

**Nhóm D — Lửa nhỏ mới bắt đầu** · khoảng **6 video**

| Video | Quay gì |
|---|---|
| 1–2 | Nến hoặc mẩu giấy **ở góc khung hình**, cách camera 3–5 m |
| 3–4 | Mồi lửa ở **phòng khác** (bếp, phòng khách) — quay từ lúc chưa châm đến khi cháy ổn định |
| 5–6 | Lửa nhỏ **có khói mỏng** bốc lên (giấy hơi ẩm, vải) |

**Nhóm E — Vật dễ bị nhầm là lửa (KHÔNG có lửa)** · khoảng **10 video**, mỗi video 60 giây

| Loại | Số video | Quay gì |
|---|---|---|
| 🔴 Đèn LED đỏ ban ngày | 2 | Đèn thờ, đèn trang trí đỏ trong phòng có đèn |
| ☀️ Nắng qua rèm/cửa sổ | 3 | Hướng camera về cửa sổ có nắng; nắng chiều vàng cam càng tốt; mỗi video một cửa sổ |
| 🌇 Hoàng hôn, trời chiều | 2 | Camera nhìn ra cửa sổ lúc hoàng hôn |
| 🟠 Vật màu cam/đỏ | 2 | Áo, gối, đồ chơi, bình nước màu cam/đỏ trong phòng |
| 📺 TV, màn hình | 1 | TV đang phát hình có màu đỏ/cam |

**Nhóm F — Khói không nguy hiểm** · bù cho đủ **7 video mỗi loại** (xem bảng "Tình trạng" bên dưới)

| Loại | Quay gì |
|---|---|
| 🕯️ Nhang | Thắp 1–3 cây nhang, camera hướng vào luồng khói |
| 🍳 Khói bếp | Nấu món tạo khói (chiên, xào), camera đặt góc cao như lắp thật trong bếp |
| 💨 Hơi nước | Đun ấm nước sôi, nồi canh, máy phun sương |

---

**Deadline:** _(điền ngày cụ thể trước khi gửi)_

**Ưu tiên nếu không làm hết:** A → D → E → B → F → C.

Cảm ơn mọi người! 🙏

---

## Ghi chú kỹ thuật (không cần gửi vào nhóm)

### 1. Mỗi nhóm video dùng vào việc gì

| Nhóm | Thư mục | Dùng vào | Gán nhãn bbox? | Lý do (bằng chứng) |
|---|---|---|---|---|
| **A** lửa đêm | `DATA/positives/real_fire_night/` | Train lại YOLO + **tập test mới** | **Có** | Recall lửa hồng ngoại 0,09–0,16; học thuộc 2 video |
| **B** nhiễu đêm | `DATA/hard_negatives/<loại>/` | Đo báo nhầm ban đêm + dữ liệu Tier 2 | Không | 0 video nhiễu ban đêm; đèn đỏ trong ảnh hồng ngoại = điểm trắng, chưa đo được |
| **C** lửa + đèn đỏ | `DATA/positives/real_fire_night/` | Tier 2 + đánh giá cuối (Bước 10) | Có (chỉ phần lửa) | Tình huống khó nhất |
| **D** lửa nhỏ ngày | `DATA/positives/real_fire_early/` | Train lại YOLO + tập test | **Có** | Phút đầu video cháy bếp: 3–11%; `dot_lua_ban_ngay`: 0,24 |
| **E** vật dễ nhầm | `DATA/hard_negatives/<loại>/` | **Ảnh nền cho YOLO** + đo báo nhầm | **Không** (nhãn rỗng) | Đèn đỏ bị nhận là lửa 79–88%; nắng qua rèm bị nhận là khói 42% |
| **F** khói không nguy hiểm | `DATA/hard_negatives/<loại>/` | Tier 2 + đánh giá cuối | Không | Nhang 47%, nắng 42% bị nhận là khói — việc của Tier 2 |

Thư mục loại mới cho nhóm B/E: `night_light`, `screen_tv`, `person_walking`, `sunset`, `orange_objects`
(cùng cấp với `red_led_light`, `sunlight_curtain`…).

⚠️ **Không bao giờ đưa nhóm F (nhang, khói bếp, hơi nước) vào train YOLO dưới dạng ảnh nền.** Dữ liệu
công khai gán nhãn những thứ này là `smoke` → hai tín hiệu ngược nhau làm model kém đi ở cả hai phía.
Nhóm E thì an toàn vì không có ảnh công khai nào gán đèn đỏ/nắng là lửa/khói.

### 2. Việc người giữ dự án tự làm (không cần nhóm quay)

| Việc | Loại dữ liệu | Công sức |
|---|---|---|
| Trích khung **giai đoạn mới mồi lửa** của 10 video `DATA/positives/real_fire/` (đã có, chưa gán nhãn) → gán nhãn trên Roboflow | Lửa nhỏ + khói (D) | Trung bình |
| Tải **MS-FSDB** (8.983 ảnh nền khó: mây, hoàng hôn — đã chọn từ đầu dự án, chưa tải; ảnh trên Google Drive, phải tải tay) | Ảnh nền (E) | Thấp |
| Trích khung từ video nhóm E đã có (`red.mp4`, `nang_rem_cua.mp4`) làm ảnh nền | Ảnh nền (E) | Thấp |

### 3. Người giữ camera EZVIZ quay bằng lệnh của dự án

⚠️ **Cập nhật 02/10: quay ở fps GỐC của camera, không phải 10 fps.** App giờ xử lý 20 fps, và Tier 2 đo
nhấp nháy lửa (1–10 Hz) chỉ tới **fps/2** — video 10 fps mất hết dải 5–10 Hz. Quay fps cao thì sau này
giảm xuống bao nhiêu cũng được; quay thấp thì không lấy lại được.

```powershell
cd "D:\fpt\do an\FIRE_SMOKE_DETECT"
# 0. Đo fps gốc của camera (1 lần): xem dòng "FPS thuc te" ở cuối
.\.venv\Scripts\python.exe scripts/test_camera.py --rtsp --fps 30 --seconds 10 --headless
# Thay 25 dưới đây bằng fps đo được (làm tròn xuống, vd 24.6 -> 24; 15.0 -> 15)
# Nhóm A (lửa ban đêm):
.\.venv\Scripts\python.exe scripts/test_camera.py --rtsp --record --fps 25 --seconds 90 --save-dir DATA/positives/real_fire_night
# Nhóm D (lửa nhỏ ban ngày):
.\.venv\Scripts\python.exe scripts/test_camera.py --rtsp --record --fps 25 --seconds 90 --save-dir DATA/positives/real_fire_early
# Nhóm B/E/F — đổi thư mục theo loại:
.\.venv\Scripts\python.exe scripts/test_camera.py --rtsp --record --fps 25 --seconds 60 --save-dir DATA/hard_negatives/red_led_light
```

Video ghi ở 640×384 — đúng kích thước hệ thống xử lý. Video người khác quay bằng app camera / điện thoại:
giữ nguyên file gốc (thường 25–30 fps) là tốt.

Lệnh tự đặt tên `record_<ngày>_<giờ>.mp4` — ghi lại mô tả (phòng, khoảng cách, ngày/đêm) ngay sau khi
quay. Camera đổi IP: `.\.venv\Scripts\python.exe scripts/find_camera.py --update`.

### 4. Quy tắc dùng dữ liệu (đừng phá vỡ)

- **Chia tập theo VIDEO, không theo khung.** Mỗi nguồn mới giữ **2–3 video ở bối cảnh hoàn toàn mới làm
  test**, 1 video valid, còn lại train. Khung liền nhau gần như giống hệt → chia theo khung làm điểm đẹp
  giả tạo.
- Video `record_20260917_234450` tiếp tục là test hồng ngoại để so được với các lần đo trước.
- Gán nhãn: `0 = fire`, `1 = smoke`; ảnh không có gì → **Mark Null** (không xoá). Lửa trong ảnh hồng
  ngoại = **vùng trắng chói**, chỉ khoanh phần đang cháy. Quy trình Roboflow + các bẫy: `docs/18` mục 4.
- **Camera khác hãng:** dùng được cho train (thêm đa dạng), nhưng tập test ưu tiên video của **chính
  camera EZVIZ** — thiết bị triển khai.
- Script hiện tại (`build_night_dataset.py`) chỉ nhận ảnh hồng ngoại → khi có dữ liệu nhóm D/E cần mở
  rộng để nhận nhiều nguồn.

### 5. Tình trạng hiện có (02/10/2026)

| Loại | Thư mục | Đã có | Ghi chú |
|---|---|---|---|
| Lửa ban ngày | `real_fire` | 10 | Đủ cho đánh giá; **chưa gán nhãn bbox** |
| Lửa ban đêm | `real_fire_night` | 4 | 1 căn phòng — cần thêm nhóm A |
| Lửa nhỏ ban ngày | `real_fire_early` | 0 | Nhóm D |
| Nhang | `incense_altar` | 3 / 7 | Ban ngày |
| Đèn LED đỏ | `red_led_light` | 1 | `red.mp4`: ảnh màu, quay điện thoại |
| Nắng qua rèm | `sunlight_curtain` | 1 / 7 | |
| Khói bếp | `cooking_smoke` | 2 / 7 | |
| Hơi nước | `water_vapor` | 2 / 7 | |
| Nhiễu ban đêm (mọi loại) | — | **0** | Nhóm B |
| Chưa xếp loại | `hard_negatives/Den_cay.mp4` | 1 | Cần xác định là loại gì |
