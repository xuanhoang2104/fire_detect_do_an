# Thiết kế kỹ thuật Tier 2 — đánh giá mức nguy hiểm theo thời gian bằng logic mờ

- **Ngày:** 13/10/2026 · **Trạng thái:** bản thiết kế (spec) — chưa code
- **Vai trò tài liệu:** (1) spec để code theo; (2) nguồn viết chương "Tier 2" trong báo cáo đồ án.
- **Dựa trên số đo:** `docs/04_experiment_log.md` — T1 (Nhận định 16–17) và T1b (Nhận định 18);
  dữ liệu `runs/eval/tier2_t1/`, `runs/eval/tier2_t1b/`.

---

## 1. Tier 2 giải bài toán gì

YOLO (Tier 1) trả lời *"có thứ trông giống lửa/khói ở đâu"*. Nó **không** trả lời được *"thứ đó có nguy
hiểm không"*: ngọn nến bàn thờ là lửa thật, YOLO khoanh nó là `fire` (chế độ màu) hoặc `smoke` (hồng ngoại)
và bộ quyết định tạm hiện tại báo Nghi ngờ/Nguy hiểm.

**Tier 2 nhận các box của YOLO qua nhiều giây và quyết định 3 mức** (An toàn / Nghi ngờ / Nguy hiểm) dựa trên
**hành vi** của từng vùng lửa: to hay nhỏ, hình dạng có biến động không, có đang to lên không, có làm thay đổi
ánh sáng cả phòng không. Tier 2 **không** nhận diện "đây là nến/đèn" — nó đánh giá "vùng này có hành xử như
đám cháy nguy hiểm không" và giải thích được vì sao.

### Điều số đo đã cho thấy (thay đổi so với khung code ban đầu)

| Giả định ban đầu (`temporal/features.py`) | Số đo thực tế | Hệ quả |
|---|---|---|
| Tần số nhấp nháy 1–15 Hz tách lửa với nhiễu tốt nhất | AUC 0,57 (lửa vs nến); nến **cũng** nhấp nháy | Bỏ tần số |
| Lan rộng trong 4 s | AUC 0,51 — box YOLO dao động ±6%/s | Đo "đã từng to lên" kể từ khi vệt xuất hiện |
| Bền vững | Nến bền hơn lửa (AUC 0,39) | Chỉ dùng làm điều kiện xác nhận vệt |
| Độ sáng trong box dao động | Hỏng ở hồng ngoại (lửa bão hoà 255) | Đo **đổi hình dạng** vùng sáng |
| — | **Kích thước** box: AUC ≈ 1,0 theo video | Đầu vào chính |
| — | **Dao động ánh sáng cả khung**: lửa 2,0% vs nến 0,25% | Đầu vào phụ cho đám cháy lớn |
| — | Hồng ngoại: YOLO gọi nến là `smoke` | Xét cả vệt khói |

---

## 2. Vị trí trong hệ thống

```
khung hình ──► Tier 0 (EdgeGate) ──► YOLO (box fire/smoke) ──► TIER 2 ──► LatchingDecider ──► app / Telegram
                                                                 │            (chốt Nguy hiểm,
                                                                 │             giữ Nghi ngờ 60 s)
                                     cần cả KHUNG HÌNH ──────────┘
                                     (đo vùng sáng, ánh sáng cả cảnh)
```

- Tier 2 là một **Decider** (`decision/tier2.py`) giống `SimpleDecider` → bật bằng `decision.backend: tier2`
  trong `configs/app.yaml`, không sửa app. Chốt Nguy hiểm, Telegram, lưu SQLite **dùng lại nguyên**.
- **Thay đổi giao diện bắt buộc:** Tier 2 cần điểm ảnh, nên `Decider.update(timestamp, detections)` thành
  `update(timestamp, detections, frame=None)`. `SimpleDecider` bỏ qua `frame`; `LatchingDecider` chuyển tiếp;
  `CascadePipeline.process_frame` truyền `frame` vào. (Khung hình **không** đi qua Tier 0 → khi Tier 0 không
  đánh thức YOLO thì `detections` rỗng nhưng `frame` vẫn có — Tier 2 vẫn cập nhật ánh sáng cả cảnh.)

---

## 3. Luồng xử lý một khung hình

```
update(t, detections, frame):
    1. CHẾ ĐỘ CAMERA   mode = "ir" | "mau"  (bỏ phiếu 2 s gần nhất, dùng looks_infrared)
                       đổi chế độ hoặc độ sáng cả khung nhảy > 25  → đánh dấu "chuyển cảnh" 1 s
    2. ÁNH SÁNG CẢNH   lưu độ sáng trung bình cả khung (để tính dao_dong_canh)
    3. VÙNG SÁNG       mask = (max kênh màu ≥ 220)  — dùng chung cho mọi vệt
    4. TÁCH VỆT        nối box mới vào vệt cũ (cùng lớp, IoU ≥ 0,1 hoặc tâm gần) — mục 4
    5. MẪU CHO VỆT     mỗi vệt lưu: t, có box?, diện tích, đổi hình dạng (so với mask khung trước)
    6. ĐẶC TRƯNG       mỗi 0,5 s, với vệt đã xác nhận và đủ 4 s dữ liệu → 4 đặc trưng — mục 5
    7. LOGIC MỜ        đặc trưng → điểm rủi ro 0–100 của vệt + luật đã kích hoạt — mục 6
    8. MỨC CỦA KHUNG   rủi ro cao nhất trong các vệt → An toàn / Nghi ngờ / Nguy hiểm — mục 7
    9. TRẢ VỀ          Decision(level, ..., reason="...") ; chưa có vệt nào đủ dữ liệu → mức An toàn
                       nếu chưa từng thấy box, None (chưa đủ thông tin) nếu đang có vệt chưa đủ 4 s
```

---

## 4. Tách vệt (liên kết theo thời gian — theo bài AAIML 2027)

Mục đích: tách **từng vật** (2 cây nến, 1 đèn, 1 đám cháy) thành vệt riêng để đặc trưng không trộn lẫn; loại
box thoáng qua 1–2 khung.

| Tham số | Giá trị | Nguồn |
|---|---|---|
| Nối box vào vệt | cùng lớp, IoU ≥ 0,1 **hoặc** khoảng cách tâm < 0,5 × cạnh lớn nhất | T1b: vệt sống trung vị 32 s (T1 với IoU 0,2: 8–18 s) |
| Làm mượt vị trí | `box = 0,6·box_mới + 0,4·box_cũ` | T1b |
| Xác nhận vệt | ≥ 3 box trong 1 s | AAIML (n = 3) |
| Đóng vệt | 3 s không thấy box | T1b |
| Ngưỡng YOLO | conf 0,25 (giữ như app) | — |

```python
class Track:
    id, cls, box, hits, last_seen, confirmed_at, born_at
    samples: deque[(t, detected, area_ratio, shape_change)]   # giữ 120 s gần nhất
    base_area: float | None      # trung vị diện tích 4 s đầu sau xác nhận (mốc "lúc xuất hiện")
    max_growth: float = 0.0      # log2 lớn nhất từng đạt
    risk_history: deque[(t, risk)]
```

Một đám cháy lớn hay bị YOLO tách thành nhiều box → vệt đứt. Bù bằng **lớn lên của tổng diện tích lửa cả
khung** (mục 5.3).

---

## 5. Bốn đặc trưng

Tất cả tính trên **cửa sổ 4 s** gần nhất của vệt (trừ "lớn lên" — dài hạn), mỗi 0,5 s.

### 5.1 `kich_thuoc` — diện tích box (% khung hình)

`size = trung vị(area_ratio của các khung CÓ box trong 4 s) × 100`

| Nhóm (T1b, p10 / p50 / p90) | Giá trị |
|---|---|
| Nến màu | 0,10 / 0,34 / 7,5 *(p90 do video 07 — đèn bàn sát nến)* |
| Nến hồng ngoại (vệt `smoke`) | 0,20 / 0,48 / 0,54 |
| LED đỏ | 0,06 / 0,09 / 0,18 |
| Lửa ngày (điện thoại) | 0,17 / 1,6 / 9,3 |
| Lửa đêm cũ (EZVIZ) | 3,5 / 8,2 / 14,9 |
| Lửa vườn (eval) | 0,5 / 11,7 / 18,2 |

### 5.2 `doi_hinh_dang` — vùng sáng đổi hình dạng giữa 2 khung

```python
roi = box nới rộng 20%
m_now, m_prev = mask[roi], mask_khung_truoc[roi]
shape_change = 1 - |m_now ∧ m_prev| / |m_now ∨ m_prev|      # bỏ qua nếu cả hai rỗng
doi_hinh_dang = trung vị(shape_change trong 4 s)          # bỏ khung "chuyển cảnh"
```

Chịu được bão hoà ở hồng ngoại (đo hình dạng, không đo độ sáng). **Phụ thuộc chế độ camera** → hàm thuộc
riêng cho `mau` và `ir`.

| Nhóm (p10 / p50 / p90) | Giá trị |
|---|---|
| Nến hồng ngoại | 0,006 / 0,03 / 0,07 |
| Nến màu | 0,00 / 0,10 / 0,32 |
| Nhang | 0,04 / 0,06 / 0,11 |
| Lửa đêm cũ (EZVIZ, IR) | 0,07 / 0,19 / 0,37 |
| Lửa vườn (IR, bão hoà) | 0,03 / 0,08 / 0,19 |
| Lửa ngày (điện thoại — **có thể lẫn rung tay**) | 0,29 / 0,50 / 0,70 |

### 5.3 `lon_len` — đã từng to lên bao nhiêu (log₂)

```python
base = trung vị diện tích 4 s đầu tiên sau khi vệt được xác nhận
now  = trung vị diện tích 4 s gần nhất
track_growth = max(0, log2(now / base))           # cập nhật max_growth = max(max_growth, track_growth)
scene_growth = max(0, log2(tổng diện tích box lửa 4 s gần nhất / tổng 4 s cách đây 20 s))
lon_len = max(track.max_growth, scene_growth)     # "đã từng to lên" — không giảm khi lửa ổn định
```

| Nhóm (max theo video) | Giá trị |
|---|---|
| Nến màu | 0 – 0,89 |
| Nến hồng ngoại | 0 – 0,42 |
| Lửa đêm cũ | 1,4 – 2,2 |
| Lửa vườn (eval) | 0,3 – 6,1 |
| Lửa ngày | 0,06 – 4,7 *(4/10 video < 0,5: đã to từ đầu clip)* |

⚠️ Video hiện dài ~60 s → chưa đo được mốc 40–60 s. Cần video lửa trong nhà dài 3–5 phút (mục 10).

### 5.4 `dao_dong_canh` — ánh sáng cả khung dao động (%)

```python
y = độ sáng trung bình cả khung, 4 s gần nhất (bỏ khung "chuyển cảnh")
dao_dong_canh = std(y - xu_hướng_tuyến_tính(y)) / mean(y) × 100
```

Đám cháy lớn làm sáng/tối cả phòng; nến/đèn thì không. Không phụ thuộc YOLO khoanh đúng hay sai — bù cho
đám cháy lớn ở hồng ngoại bị bão hoà (hình dạng ít đổi).

| Nhóm (T1, p10 / p50 / p90) | Giá trị |
|---|---|
| Nến (màu / IR) | 0,09 / 0,25 / 0,93 · 0,09 / 0,22 / 0,52 |
| Nhang | 0,10 / 0,15 / 0,23 |
| Nắng rèm | 0,08 / 0,10 / 0,12 |
| LED đỏ (`red.mp4`, điện thoại) | 0,41 / 0,62 / 13,6 |
| Lửa thật | 1,18 / 1,97 / 5,38 |

⚠️ Người đi qua, bật/tắt đèn cũng làm cảnh dao động → chỉ dùng **kết hợp** với kích thước (luật R8, R10).

---

## 6. Hệ logic mờ

### 6.1 Cài đặt (tự viết, chỉ dùng numpy — khung có sẵn trong `fuzzy/`)

| Thành phần | Cách làm |
|---|---|
| Hàm thuộc | `trapmf [a,b,c,d]`, `trimf [a,b,c]` (`fuzzy/membership.py`) |
| Toán tử VÀ | `min` · HOẶC: viết thành nhiều luật cùng kết luận |
| Kết hợp các luật | `max` theo từng nhãn đầu ra (Mamdani) |
| Giải mờ | trọng tâm (centroid) trên miền 0–100, bước 1 |
| Từ điểm → mức | ≤ 35 An toàn · ≤ 70 Nghi ngờ · > 70 Nguy hiểm |
| Giải thích | `explain()` trả các luật kích hoạt mạnh nhất + giá trị đặc trưng |

### 6.2 Biến đầu vào — hàm thuộc (giá trị **tạm**, đặt theo bảng mục 5)

| Biến | Nhãn | Hàm | Lý do chọn điểm gãy |
|---|---|---|---|
| `kich_thuoc` (%) | nhỏ | trapmf [0, 0, 1,0, 2,5] | nến p50 0,3–0,5 |
| | vừa | trimf [1,5, 4, 9] | lửa ngày p50 1,6; nến 07 ≈ 8 |
| | lớn | trapmf [6, 10, 100, 100] | lửa đêm/vườn p50 8–12 |
| `doi_hinh_dang` — **mau** | ổn định | trapmf [0, 0, 0,12, 0,22] | nến màu p50 0,10 |
| | biến động | trapmf [0,18, 0,30, 1, 1] | lửa ngày p10 0,29 |
| `doi_hinh_dang` — **ir** | ổn định | trapmf [0, 0, 0,05, 0,10] | nến IR p90 0,07 |
| | biến động | trapmf [0,08, 0,15, 1, 1] | lửa đêm EZVIZ p50 0,19 |
| `lon_len` (log₂) | không | trapmf [0, 0, 0,6, 1,0] | nến max 0,89 |
| | đang lớn | trapmf [0,9, 1,4, 10, 10] | lửa đêm cũ min 1,4 |
| `dao_dong_canh` (%) | thấp | trapmf [0, 0, 0,6, 1,1] | nến p90 0,5–0,9 |
| | cao | trapmf [0,9, 1,5, 100, 100] | lửa p10 1,18 |

Đầu ra `rui_ro` (0–100): an toàn trapmf [0, 0, 20, 40] · nghi ngờ trimf [30, 50, 70] · nguy hiểm trapmf [60, 80, 100, 100].

### 6.3 Bộ luật

**Vệt lớp `fire`:**

| # | NẾU | THÌ | Tình huống |
|---|---|---|---|
| R1 | nhỏ ∧ ổn định ∧ không lớn | an toàn | Nến, đèn nhỏ |
| R2 | nhỏ ∧ biến động | nghi ngờ | Lửa mới bén (hoặc nến bị gió) |
| R3 | nhỏ ∧ đang lớn | nghi ngờ | Lửa mới bén đang lan |
| R4 | vừa ∧ ổn định ∧ không lớn ∧ cảnh thấp | nghi ngờ | Nến cạnh đèn (video 07) — không lên Nguy hiểm |
| R5 | vừa ∧ biến động | nguy hiểm | Đám cháy cỡ vừa |
| R6 | vừa ∧ đang lớn | nguy hiểm | Đang lan |
| R7 | lớn ∧ biến động | nguy hiểm | Đám cháy lớn |
| R8 | lớn ∧ cảnh cao | nguy hiểm | Đám cháy lớn bão hoà ở hồng ngoại |
| R9 | lớn ∧ đang lớn | nguy hiểm | |
| R10 | lớn ∧ ổn định ∧ không lớn ∧ cảnh thấp | nghi ngờ | Vùng sáng lớn đứng yên (đèn, nắng) |

**Vệt lớp `smoke`** (nến ở hồng ngoại, nhang, khói của đám cháy) — **tối đa Nghi ngờ**; Nguy hiểm phải có vệt lửa:

| # | NẾU | THÌ | Tình huống |
|---|---|---|---|
| K1 | ổn định ∧ không lớn | an toàn | Quầng nến hồng ngoại, nhang |
| K2 | biến động | nghi ngờ | Khói cuộn |
| K3 | đang lớn | nghi ngờ | Khói lan |

Ví dụ giải thích (`explain`) gửi kèm Telegram:
*"Nguy hiểm (82/100): vùng lửa vừa (4,8% khung) + hình dạng biến động mạnh (0,41) — luật R5"*.

### 6.4 Thay đổi khi code S4 (13/10/2026)

| Thay đổi | Lý do / bằng chứng |
|---|---|
| **Chọn bộ luật theo lõi sáng ở hồng ngoại** (`rule_set_for_track`): vệt `smoke` có lõi sáng (tỉ lệ điểm ảnh ≥ 220 trong box) **≥ 0,3** → dùng bộ luật **fire** | YOLO gọi nến hồng ngoại là `smoke` (100% vệt). Đo lõi sáng: nến IR 0,62–0,88; khói của đám cháy trung vị 0,21–0,26. Nếu tin lớp YOLO, đám cháy ban đêm bị gọi là khói sẽ **không bao giờ lên Nguy hiểm**. Chế độ màu: vẫn tin lớp YOLO |
| **Thêm luật R11**: vừa ∧ ổn định ∧ không lớn ∧ cảnh cao → Nguy hiểm | Test độ phủ (`test_every_term_combination_is_covered`) duyệt 24 tổ hợp tập → đúng 1 tổ hợp chưa có luật. Rủi ro: đèn cỡ vừa + người đi qua → xem lại ở S7 |
| **Không luật nào kích hoạt → điểm dự phòng 50 (Nghi ngờ)** + log cảnh báo | Không bỏ qua âm thầm tình huống chưa có luật |
| Cấu hình Tier 2 ở **`configs/tier2_fuzzy.yaml`**; `configs/fuzzy_rules.yaml` **giữ thiết kế cũ** (bổ sung 4 luật) làm mốc so sánh | 9 test cũ `test_fuzzy.py` + 13 test cũ `test_temporal.py` chạy được, không sửa test nào |

**Còn phải chỉnh ở S7 (lô tune)** — thấy khi chạy demo:
- Nến hồng ngoại (video 17): R1 An toàn 797 lần, nhưng **R2 Nghi ngờ 122 lần** khi H nhích 0,10–0,11 (vượt "ổn định" IR 0,10).
- LED đỏ (`red.mp4`): box tí hon → H nhiễu (~0,3) → Nghi ngờ. Hướng: bỏ qua H khi vùng sáng quá ít điểm ảnh.

---

## 7. Từ điểm rủi ro đến mức báo

```python
for track in tracks_đã_xác_nhận_và_đủ_4s:
    risk = fuzzy.infer(features) ; track.risk_history.append((t, risk))
    track.level = an_toan nếu risk ≤ 35, nghi_ngo nếu ≤ 70, nguy_hiem nếu > 70
    if track.level == nguy_hiem and risk > 70 chưa liên tục ≥ 2 s:
        track.level = nghi_ngo            # chống 1 cửa sổ nhiễu bị CHỐT thành Nguy hiểm vĩnh viễn
    if track.cls == "smoke": track.level = min(track.level, nghi_ngo)
level_khung = max(track.level)            # vệt nguy hiểm nhất quyết định
```

- **Chốt Nguy hiểm, giữ Nghi ngờ 60 s, hạ mức** — do `LatchingDecider` có sẵn lo (không viết lại).
- **Độ trễ tối thiểu:** xác nhận vệt (~0,2 s) + đủ 4 s dữ liệu + 2 s xác nhận Nguy hiểm ≈ **6 s** cho đám cháy
  lớn rõ ràng. Lửa mới bén: qua **Nghi ngờ** trước, lên Nguy hiểm khi `lon_len` hoặc `kich_thuoc` tăng.
- **Chi phí:** mask cả khung 1 lần/khung + vài phép toán/vệt — vài ms trên CPU ở 640 px.

### 7.1 Kết quả S5 (13/10/2026) — `Tier2Decider` + mốc `AssocDecider`

Đã code: `decision/tier2.py`, `decision/assoc.py`; `make_decider` nhận `tier2` / `assoc`; `run_pipeline.py --decider`;
lần chạy tạo từ app dùng đúng bộ quyết định đã ghi. Lý do (tiếng Việt) → ghi chú sự kiện, `status.json`, Telegram.
Demo so sánh 3 bộ quyết định (cùng kết quả YOLO, đều bọc chốt Nguy hiểm): `scripts/tier2_demo.py --stage compare`.

| Video (chạy thử, **chưa** phải đánh giá chính thức) | simple | assoc (AAIML) | tier2 |
|---|---|---|---|
| Nến + đèn bàn (07, màu) | Nguy hiểm 92% thời gian | Nguy hiểm 100% | Nghi ngờ (R4/R10), không Nguy hiểm |
| Nến màu (13) | Nghi ngờ | **Nguy hiểm 99%** | Nghi ngờ, không Nguy hiểm |
| Nến hồng ngoại (17) | Nghi ngờ từ 1 s | An toàn (YOLO gọi nến là khói) | Nghi ngờ từ 20,8 s (H 0,11 — chỉnh ở S7) |
| Lửa vườn 04 (lô eval — chỉ xem, không chỉnh) | Nguy hiểm 5,9 s | Nguy hiểm 2,9 s | Nguy hiểm **6,4 s** |

- Đúng dự đoán: kiểu AAIML **báo cháy với nến bàn thờ** (nến xuất hiện ổn định = điều kiện xác nhận); Tier 2 không.
- Giá phải trả: Tier 2 báo đám cháy thật **chậm hơn ~3,5 s** (cần 4 s dữ liệu + 2 s xác nhận Nguy hiểm).
- Tốc độ app với Tier 2: 28 khung/giây (đủ cho 15 fps), độ trễ TB 25 ms/khung (simple: ~45 fps, 18 ms).
- Còn Nghi ngờ với nến (do H nhích, R2) → **S7** chỉnh trên lô tune; `configs/app.yaml` vẫn để `backend: simple`
  cho tới khi chỉnh xong.

### 7.2 Kết quả S6 (13/10/2026) — lô tune, 40 video

`scripts/evaluate_system.py` + `src/firesmoke/evaluation/system_eval.py` (+ cài đặt `evaluation/metrics.py`).
Chi tiết: `docs/04`, mục "S6" (Nhận định 19); file: `runs/eval/system_tune_20261013_1236/summary.md`.

| | Recall (chỉ Nguy hiểm) | Báo nhầm Nguy hiểm | Báo nhầm Nghi ngờ trở lên | Nguy hiểm đầu tiên (trung vị) |
|---|---|---|---|---|
| simple | 11/14 | 5/26 | 14/26 | 5,0 s |
| assoc (AAIML) | 14/14 | 6/26 | 6/26 | 0,1 s |
| **tier2** | **12/14** | **0/26** | 9/26 | 6,4 s |

Việc cho **S7**: (1) H của nến làm R2 báo Nghi ngờ nhầm; (2) xác nhận Nguy hiểm theo khung thay vì theo cùng vệt;
(3) lửa nhỏ bị YOLO khoanh thành khói lớn. Lô **eval** hiện chỉ có 4 video lửa vườn, **chưa có nhiễu** → cần quay
thêm nhiễu (buổi khác) trước S8.

### 7.3 Kết quả S7 (13/10/2026) — chỉnh ngưỡng trên lô tune

Công cụ: `scripts/tier2_tune.py` (`extract` → `grid` → `show`); phát lại dùng `Tier2Judge` (tách từ `Tier2Decider`,
dùng chung với app). Chi tiết: `docs/04`, mục "S7" (Nhận định 20).

| Thay đổi | Lý do |
|---|---|
| H hồng ngoại ×1,5 (`on_dinh` [0,0,0.075,0.15], `bien_dong` [0.12,0.225,1,1]) | Hết Nghi ngờ nhầm ở nến IR (17, 18) |
| H chế độ màu **giữ nguyên** | Nới chỉ đổi 1 video (nắng) nhưng phá kịch bản canh gác "lửa mới bén nhỏ, chập chờn" |
| Thêm tập `dao_dong_canh.rat_cao` + **luật K4** (khói lớn ∧ cả phòng sáng tối rất mạnh → Nguy hiểm); bỏ trần "khói tối đa Nghi ngờ" cứng trong code (bộ luật khói tự quyết) | Cứu `dot_lua_ban_ngay` (YOLO khoanh đám cháy thành khói 35–98% khung) |
| Thêm tuỳ chọn `danger_confirm_scope: track \| frame` (giữ `track`) | Hai cách như nhau trên lô tune |

| (lô tune, chạy thật) | Lửa → Nguy hiểm | Báo nhầm Nguy hiểm | Nghi ngờ nhầm | F1 (chỉ Nguy hiểm) |
|---|---|---|---|---|
| S6 | 12/14 | 0/26 | 9/26 | 0,92 |
| **S7** | **13/14** | **0/26** | **7/26** | **0,96** |
| **S7 — nhãn đã sửa** (2 video đèn dầu → An toàn) | **11/12** | **2/28** | 9/28 | **0,88** |

⚠️ Hai dòng trên dùng nhãn sai: 2 video "lửa đêm" thực ra là đèn dầu cầm tay. Dòng cuối là số đúng. Cả 3 bộ quyết định
đều báo Nguy hiểm với đèn dầu cầm tay sát camera (`docs/04`, Nhận định 21) — cần video đúng kịch bản lắp đặt.

Còn lại (cần dữ liệu / YOLO, không chỉnh thêm trên lô tune để tránh quá khớp): nến màu trong cảnh tối (cảm biến nhiễu
→ C cao), đèn bàn cạnh nến (R10), LED đỏ box tí hon, nắng rèm; `record_20260917_234337` (YOLO chỉ thấy lửa 1,5 s).

### 7.4 Kết quả S8 (14–15/10/2026) — ĐÃ ĐÓNG (phương án B: không quay thêm nhiễu)

| Đo gì | Trên dữ liệu nào | tier2 | assoc (AAIML) | simple |
|---|---|---|---|---|
| Lửa → Nguy hiểm | **Lô eval** (14 video lửa chưa dùng để chỉnh) | **14/14** | 14/14 | 12/14 |
| Nguy hiểm đầu tiên (trung vị, từ đầu video) | Lô eval | 18,7 s | **2,7 s** | 6,3 s |
| Báo nhầm Nguy hiểm | Lô eval — chỉ 1 video nhiễu (`Den_cay`) | 1/1 (luật K4) | 1/1 | 1/1 |
| Báo nhầm Nguy hiểm | Lô tune, **kiểm tra chéo** (giấu từng nhóm) | **2/28** (cả 2: đèn dầu cầm tay) | — | — |
| Báo nhầm Nghi ngờ+ | Lô tune, kiểm tra chéo | 11/28 | — | — |
| (tham khảo) báo nhầm Nguy hiểm | Lô tune, không giấu (lạc quan) | 2/28 | 8/28 | 7/28 |

**Kiểm tra chéo:** 22 lượt; mỗi lượt giấu 1 loại nhiễu (hoặc 1 video lửa), chọn cấu hình trên phần còn lại bằng
đúng tiêu chí + hàng rào kịch bản của S7 (lưới hm × hi × track/frame × K4; hm ≥ 1,5 bị hàng rào loại), đo trên phần
bị giấu. Kết quả: báo nhầm **Nguy hiểm** không đổi (2/28) → không phải do chỉnh khớp dữ liệu; còn phần lợi của S7 ở
**Nghi ngờ** (9 → 11/28) và **cứu `dot_lua_ban_ngay` bằng K4** (11 → 10/12) **không tổng quát** — chỉ có khi video
đó nằm trong dữ liệu chỉnh. Giới hạn: bộ luật và 4 đặc trưng được thiết kế khi đã xem các video này (rò rỉ thiết kế),
nên kiểm tra chéo vẫn có thể lạc quan.

**Kết luận đưa vào báo cáo:** Tier 2 giữ được độ nhạy trên dữ liệu mới (14/14) và giảm báo nhầm Nguy hiểm so với 2
mốc (2/28 so với 7–8/28 trên lô tune), đổi lại **báo Nguy hiểm chậm hơn** (chờ vùng lửa to lên). Hạn chế đã biết:
đèn dầu cầm tay sát camera; **luật K4** bắn sai khi YOLO khoanh nhầm khói gần cả khung (`Den_cay`); báo nhầm chưa đo
được trên nhiễu mới. Đã thử sửa K4 sau đánh giá (bỏ / thêm điều kiện L hoặc H): không phương án nào hết báo
nhầm `Den_cay` (R11 vẫn bắt vì C cao do người cử động) mà bỏ K4 còn sót 1 đám cháy eval → giữ nguyên (`docs/04`, Nhận định 29).
Chi tiết: `docs/04`, Nhận định 23–24; `runs/eval/system_eval_20261014_1245/`.

---

## 8. Cấu trúc code

| File | Nội dung | Ghi chú |
|---|---|---|
| `src/firesmoke/temporal/tracker.py` *(mới)* | `Track`, `TrackAssociator.update(t, detections, frame_wh) -> list[Track]` | Tách vệt mục 4 |
| `src/firesmoke/temporal/features.py` *(viết lại)* | `SceneState` (chế độ, độ sáng, mask, chuyển cảnh); `track_features(track, scene, t) -> TrackFeatures(kich_thuoc, doi_hinh_dang, lon_len, dao_dong_canh, mode)` | Bỏ `compute_flicker_frequency` |
| `src/firesmoke/temporal/window.py` | Giữ `DetectionWindow` (cửa sổ theo thời gian) — dùng bên trong `Track` | |
| `src/firesmoke/fuzzy/membership.py`, `rules.py`, `inference.py` | `FuzzyInferenceEngine(cfg).infer(inputs) -> (score, label)`, `explain(inputs)` | Giữ API khung có sẵn |
| `configs/fuzzy_rules.yaml` *(viết lại)* | Biến, hàm thuộc (có nhánh `mau`/`ir`), luật R1–R10, K1–K3 | Mọi ngưỡng nằm ở đây |
| `src/firesmoke/decision/tier2.py` *(mới)* | `Tier2Decider.update(t, detections, frame) -> Decision` | Ghép 4 → 7 |
| `src/firesmoke/decision/assoc.py` *(mới)* | `AssocDecider` — **mốc so sánh** theo bài AAIML: vệt đủ n box/1 s → Nguy hiểm | Chỉ để đánh giá |
| `decision/base.py`, `simple.py`, `latch.py`, `cascade/pipeline.py` | Thêm tham số `frame`; `Decision` thêm `reason: str` | Thay đổi nhỏ |
| `scripts/evaluate_system.py` *(mới)* | Chạy 1 bộ quyết định trên mọi video trong `video_manifest.csv` (lọc theo `split`), xuất bảng | Không cần mở app |
| `configs/app.yaml` | `decision.backend: tier2` + mục `tier2:` (tham số mục 4, 7) | |

App, Telegram: hiển thị/gửi kèm `reason` (lý do) khi mức đổi — thay đổi nhỏ trong `worker.py`.

---

## 9. Các bước thực hiện (theo thứ tự, mỗi bước có kiểm chứng)

| Bước | Việc | Kiểm chứng |
|---|---|---|
| **S1** | Đổi giao diện `Decider.update(..., frame=None)` + `Decision.reason`; sửa `SimpleDecider`, `LatchingDecider`, pipeline, worker | 148 test hiện có vẫn pass |
| **S2** | `temporal/tracker.py` | Test: 2 box cạnh nhau → 2 vệt; box mất 2 s rồi quay lại → cùng vệt; 3 s → vệt mới; box thoáng 1 khung → không xác nhận |
| **S3** | `temporal/features.py` viết lại 4 đặc trưng + `SceneState` | Test tổng hợp: box to dần ×4 → `lon_len` ≈ 2; mask đứng yên → `doi_hinh_dang` ≈ 0; ảnh nhấp nháy ±5% → `dao_dong_canh` ≈ 3,5; chuyển chế độ → bỏ 1 s. **Viết lại** `tests/test_temporal.py` (13 test cũ theo thiết kế tần số — ghi rõ lý do bỏ) |
| **S4** | `fuzzy/` + `configs/fuzzy_rules.yaml` | Test: đầu vào kiểu nến → An toàn; kiểu cháy lớn → Nguy hiểm; vệt khói không bao giờ > Nghi ngờ; `explain` trả đúng luật. **Viết lại** `tests/test_fuzzy.py` |
| **S5** | `decision/tier2.py` + `AssocDecider` | Test với chuỗi box giả: nến (nhỏ, đứng yên) 60 s → không bao giờ Nguy hiểm; lửa to dần → Nghi ngờ rồi Nguy hiểm; 1 cửa sổ nhiễu → không chốt |
| **S6** | `scripts/evaluate_system.py` — chạy offline trên `split=tune` | Bảng: mức cao nhất, thời điểm báo đầu tiên từng video, cho `simple` / `assoc` / `tier2` |
| **S7** | Chỉnh hàm thuộc **chỉ trên lô tune** cho tới khi: nến → An toàn, lửa → Nguy hiểm | Ghi mọi lần chỉnh vào `docs/04` |
| **S8** | Chạy **1 lần** trên `split=eval` (lửa vườn + video mới) — không chỉnh gì sau đó | Bảng kết quả cuối cho báo cáo |
| **S9** | Cắm vào app (`backend: tier2`), hiển thị lý do trên app + Telegram; thử với camera thật | Nến bàn thờ thật → không báo; đốt giấy → Nghi ngờ → Nguy hiểm |
| **S10** | Ghi `docs/04`, cập nhật báo cáo (`docs/05` outline), slide | — |

Lô tune/eval theo cột `split` trong `DATA/video_manifest.csv`; video quay mới phải gán `split` **trước khi** chạy.

---

## 10. Đánh giá và so sánh (đưa vào báo cáo)

| Phiên bản | Cách quyết định | Vai trò |
|---|---|---|
| A. `simple` | Tỉ lệ khung có box trong 4 s (hiện tại) | Mốc thấp nhất |
| B. `assoc` | Liên kết theo thời gian kiểu AAIML (vệt đủ n box/1 s → báo) | Mốc phương pháp đã công bố |
| C. `tier2` | Tách vệt + 4 đặc trưng + logic mờ | Đề xuất của đồ án |

Chỉ số trên lô eval (theo `docs/01`): recall theo video (lửa thật có ≥ Nghi ngờ), tỉ lệ báo nhầm **theo từng
loại** (nến, nhang, LED, nắng, khói bếp, hơi nước), độ trễ báo đầu tiên, Cohen's kappa 3 mức.
**Kỳ vọng cần chứng minh bằng số:** C ≈ B về recall; C tốt hơn rõ ở nến bàn thờ (B sẽ báo nến vì nến xuất hiện
ổn định — đúng điều kiện xác nhận của B).

---

## 11. Rủi ro và giới hạn

| Rủi ro | Mức | Xử lý / ghi vào báo cáo |
|---|---|---|
| Lửa mới bén nhỏ như nến | Cao | Đi qua Nghi ngờ trước; cần video trong nhà từ lúc mồi lửa để chỉnh R2/R3 |
| Ngưỡng tạm đặt trên ít video, video điện thoại có rung tay | Cao | S7 chỉnh lại khi có video EZVIZ; nêu rõ trong báo cáo |
| Đèn đặt sát nến (07) — box to | Trung bình | R4/R10 giữ ở Nghi ngờ; cần thêm video loại này |
| Vệt đứt khi đám cháy bị tách nhiều box | Trung bình | `scene_growth` bù; đo lại khi có video dài |
| Đám cháy lớn bão hoà ở IR (hình dạng ít đổi) | Trung bình | R8 dùng `dao_dong_canh` |
| Người đi qua / bật đèn làm cảnh dao động | Thấp | `dao_dong_canh` chỉ dùng kèm "lớn"; bỏ khung chuyển cảnh |
| YOLO bỏ sót lửa → Tier 2 không có gì để xét | — | Ngoài phạm vi Tier 2 — train lại YOLO |
| Nến đặt sai chỗ (sát rèm) vẫn An toàn | — | Hệ thống cảnh báo **đám cháy**, không cảnh báo nguy cơ cháy |

---

## 12. Dữ liệu cần trước bước S7–S8

1. ⭐ 3–5 video **lửa trong nhà**, EZVIZ cố định, **3–5 phút**, quay từ trước khi mồi lửa (màu + hồng ngoại) —
   chỉnh R2/R3, đo `lon_len` 20–60 s và độ trễ.
2. 2–3 video **nến cạnh đèn bàn/đèn ngủ** (kiểu 07).
3. 2–3 video **LED đỏ ban ngày** quay bằng EZVIZ.
4. Lô eval mới: nến/nhang ở chỗ khác (buổi quay khác lô tune).
