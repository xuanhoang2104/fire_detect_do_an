# Literature Review (GĐ1-W1)

Nhiệm vụ *"Literature review: cascaded/wake-up detection, ONFIRE 2023"* trong kế hoạch — tài
liệu này tổng hợp 2 bài đã đọc kỹ + 1 bài phái sinh, kèm đánh giá xếp hạng tạp chí và đề xuất
bổ sung. Copy trực tiếp vào mục "Cơ sở lý thuyết" của báo cáo cuối khóa.

---

## 1. Ba nguồn đã đọc

| # | Tài liệu | Loại | Xếp hạng |
|---|---|---|---|
| 1 | Ahn, Choi, Kim (2023). *Development of early fire detection model for buildings using computer vision-based CCTV.* Journal of Building Engineering, 65, 105647. | Bài tạp chí đầy đủ | **Q1** (Scopus/SJR, CiteScore 6.4) |
| 2 | Zedda, Loddo, Di Ruberto (2023). *FIRESTART: Fire Ignition Recognition with Enhanced Smoothing Techniques And Real-Time Tracking.* ICIAP 2023 Workshops, Springer LNCS, tr. 282–293. | Bài hội thảo (workshop) | **Không có hạng Q** — hội nghị dùng CORE, không dùng SJR/JCR |
| 3 | Gragnaniello, Greco, Sansone, Vento (2024). *ONFIRE 2023 Contest: what did we learn about real-time fire detection from cameras?* Journal of Ambient Intelligence and Humanized Computing. | Bài tạp chí đầy đủ (ban tổ chức cuộc thi ONFIRE) | **Q1** (Scopus/SJR) |

> ⚠️ **Bài số 2 không nên dùng làm nguồn lý thuyết chính** — nó là bài dự thi (workshop paper),
> kết quả trên tập test riêng khá yếu (Precision 0,315). Ưu tiên trích bài số 3 khi cần định
> nghĩa metric ONFIRE, vì đó là bài của chính ban tổ chức.

---

## 2. Ahn et al. 2023 — thực nghiệm chuẩn hoá, câu trả lời cho "có kịp cứu không"

### Kiến trúc: YOLOv5s, phân loại Flame/Smoke, không có tầng xác nhận thời gian

Train trên 10.163 ảnh cháy sớm trong nhà (nguồn AI HUB) + 514 ảnh chống báo giả tổng hợp từ
chuẩn **FM 3232** (Factory Mutual — chuẩn duyệt đầu báo cháy dạng video của Mỹ) và tự bổ
sung. Kết quả: Recall 0,97 · Precision 0,91 · mAP@0.5 0,96 trên tập test.

### ⭐ Chuẩn FM 3232 — khung tham chiếu cho danh sách nhiễu của đồ án

FM 3232 liệt kê các tình huống bắt buộc đầu báo cháy dạng video **không được báo nhầm**:
ánh nắng trực tiếp và nguồn liên quan mặt trời, hàn điện, nguồn vật đen (lò sưởi điện), ánh
sáng nhân tạo (đèn sợi đốt, huỳnh quang, halogen). Ahn et al. bổ sung thêm cho bối cảnh
trong nhà: **nến, khói thuốc lá**, quần áo phơi, cờ, áo đỏ, dây điện vàng, phản xạ ánh sáng.

**Áp dụng cho đồ án:** 5 loại nhiễu Việt Nam (nhang, đèn LED đỏ, nắng qua rèm, khói bếp, hơi
nước) không phải tự nghĩ ra tuỳ tiện — chúng khớp với khung FM 3232 đã được công nghiệp
kiểm định (nắng ↔ "solar-related sources", đèn LED ↔ "artificial lighting", nhang ↔ tương tự
"candle" mà Ahn bổ sung). Nên trình bày trong báo cáo: *"Danh mục nhiễu dựa trên chuẩn FM
3232, bổ sung nhóm đặc thù sinh hoạt Việt Nam mà chuẩn gốc và Ahn et al. chưa đề cập (khói
bếp kiểu nấu ăn Á Đông, hơi nước sinh hoạt)."* — đây là phát biểu đóng góp mới rõ ràng.

### Thực nghiệm đốt thật theo chuẩn UL 268B và ISO 7240-9

Phòng thử 15×8×4 m. Ba loại vật liệu theo UL 268B (giấy, gỗ, chất lỏng dễ cháy) và hai loại
theo ISO 7240-9 (n-heptane, bấc bông), so với đầu báo nhiệt/khói dân dụng thật.

| Vật liệu / khoảng cách | EFDM (camera) | Đầu báo nhiệt | Đầu báo khói |
|---|---|---|---|
| Giấy (UL 268B) | 1,34 s | — | — |
| Gỗ (UL 268B) | 1,63 s | — | — |
| Chất lỏng dễ cháy (UL 268B) | 15,25 s | — | — |
| N-heptane @ 2 m (ISO 7240-9) | 2,32 s | 101 s | — |
| N-heptane @ 6 m | 1,25 s | 266 s | — |
| Bấc bông @ 6 m | 7,36 s (lửa) / 141,1 s (khói) | — | 448 s |

**Kết luận của họ:** camera nhanh hơn đầu báo nhiệt 99–265 giây, nhanh hơn đầu báo khói
8–307 giây, tuỳ khoảng cách. Ở khoảng cách tối đa 15 m (giới hạn tầm nhìn webcam), vẫn phát
hiện trung bình trong 0,89 giây.

**Ý nghĩa cho đồ án:** nghiên cứu Viện Seoul mà bài trích dẫn (mục Introduction) cho biết nếu
vượt "fire prime time" 5 phút, thiệt hại tài sản tăng 3,6 lần, thương vong tăng 1,5 lần. Độ
trễ cascade 3 tầng của đồ án này (ước tính ~5–6 giây, xem `docs/01_architecture.md`) chỉ
chiếm ~2% ngân sách 5 phút đó — đủ dư địa để khẳng định kiến trúc không đánh đổi an toàn lấy
độ chính xác.

### ⚠️ Cảnh báo thực nghiệm — áp dụng trực tiếp cho thiết kế Tier 0/Tier 1

Mục Discussion (Ahn et al., tr.13): nhóm tác giả thử hạ ngưỡng độ tin cậy để bắt được khói mờ
(vague smoke), nhưng **số lượng báo nhầm tăng lên** — cụ thể sàn xám và sàn nhựa vinyl bị
nhận nhầm thành khói. Với cả 3 vật liệu UL 268B, **khói không được phát hiện lần nào**.

**Bài học:** đừng cố ép Tier 1 (YOLO) nhạy hơn để bắt khói mỏng như nhang — đó là con đường
dẫn tới báo giả không kiểm soát trên các bề mặt xám/nhạt màu bất kỳ. Việc phân biệt khói thật
với khói mỏng do nhiễu phải để Tier 2 (đặc trưng thời gian) xử lý, đúng như kiến trúc hiện tại
của đồ án. Đây là bằng chứng thực nghiệm — không phải suy đoán — cho quyết định thiết kế
"không đưa nhãn quá mịn cho Tier 1".

### Giới hạn camera — áp dụng cho EZVIZ CS-H1c

Webcam của họ phát hiện lửa n-heptane rồi **mất dấu sau ~2 giây** (ngọn lửa nhỏ hiện thành
đốm sáng lóa). Đổi sang camera điện thoại (iPhone XS, 12MP) thì phát hiện liên tục, ổn định
1,14–1,75 s. **Khuyến nghị:** benchmark chất lượng ảnh của EZVIZ CS-H1c với đám cháy nhỏ ở
khoảng cách thật trước khi tin vào số liệu recall trên tập test công khai — camera dân dụng
giá rẻ có thể kém hơn đáng kể so với ảnh dùng để train.

Một chi tiết khác: dữ liệu train của họ chủ yếu chụp góc ≤45°, nên đặt camera gần (góc dốc
hơn) lại phát hiện **chậm hơn** so với đặt xa. Góc lắp camera là biến số cần ghi vào thí
nghiệm ở Bước 9/10, không phải chi tiết vặt.

---

## 3. FIRESTART / ONFIRE — bộ thước đo cho Bước 10

### Cách tiếp cận của FIRESTART

Classifier từng khung hình (so sánh 5 kiến trúc: ConvNeXtv2, Dino, **MobileViTv2**, Swinv2,
ViT) + làm mượt bằng trung bình trượt để xác định giây bắt đầu cháy, **không dùng bounding
box, không có đặc trưng động học nào khác ngoài việc làm mượt**.

Chọn **MobileViTv2 Small** (17M tham số, ảnh 256×256): Precision 0,932 · Recall 0,921 · 25
FPS trên tập test riêng — nhưng rớt xuống Precision 0,315 · Recall 0,531 trên tập test riêng
(private) của ban tổ chức. **Khoảng cách tổng quát hoá này là lời cảnh báo trực tiếp cho đồ
án:** đừng tin số liệu trên tập test tự chia, nhất là khi dữ liệu trích từ video (đã ghi trong
`docs/02_dataset_protocol.md` mục rủi ro rò rỉ dữ liệu).

### Bộ metric ONFIRE — copy nguyên vào `src/firesmoke/evaluation/metrics.py`

Với `g` = giây cháy thật (ground truth), `p` = giây hệ thống phát hiện, `Δt = 5` giây:

| Khái niệm | Định nghĩa |
|---|---|
| **TP** | Có phát hiện trong video dương tại `p ≥ max(0, g − Δt)` |
| **FP** | Phát hiện bất kỳ lúc nào trong video âm, **hoặc** phát hiện quá sớm (`p < max(0, g − Δt)`) trong video dương |
| **FN** | Video dương mà không có phát hiện nào |
| **Precision** | `P = TP / (TP + FP)` |
| **Recall** | `R = TP / (TP + FN)` |
| **Độ trễ thông báo trung bình** | `D = (Σ |pᵢ − gᵢ|) / n`, tính trên các TP |

Điểm tổng hợp của cuộc thi (tham khảo, không bắt buộc dùng):

```
FDS = (P · R · Dn) / ((1 + PFRdelta) · (1 + MEMdelta))
Dn = max(0, 60 − D) / 60
```
có phạt nếu vượt ngân sách RAM (mục tiêu 4 GB) hoặc chậm hơn 10 FPS — đúng tinh thần "chạy
được trên máy trong nhà" của đồ án.

⚠️ **Quyết định cần ghi rõ trong báo cáo:** ONFIRE tính **báo quá sớm hơn 5 giây cũng là FP**,
không chỉ báo muộn mới bị phạt. Đồ án cần tự quyết định có áp dụng nguyên văn quy tắc này
không, hay điều chỉnh `Δt` cho phù hợp với đặc thù cascade 3 tầng (có ring buffer 4 giây
pre-trigger, nên "báo sớm" có ý nghĩa khác với hệ thống chỉ có 1 tầng).

---

## 4. Bốn nguồn nên trích thêm (lấy từ danh mục tham khảo của FIRESTART)

Đọc References của bài số 2 lộ ra các bài **sát đồ án hơn chính FIRESTART**:

| Bài | Tạp chí | Vì sao liên quan |
|---|---|---|
| Xie, Zhu, Cao, Zhang, Feng, Zhang, Chen (2020). *Efficient video fire detection exploiting motion-flicker-based dynamic features and deep static features.* IEEE Access, 8, 81904–81917. | IEEE Access | Kết hợp đặc trưng nhấp nháy động học + đặc trưng tĩnh sâu — gần như chính xác cấu trúc Tier 1 (không gian) + Tier 2 (thời gian) của đồ án. |
| de Venâncio, Campos, Rezende, Lisboa, Barbosa (2023). *A hybrid method for fire detection based on spatial and temporal patterns.* Neural Computing and Applications, 35(13), 9349–9361. | NCAA | Kiến trúc lai không gian–thời gian — cùng ý tưởng cascade của đồ án, cùng nhóm tác giả D-Fire. |
| de Venâncio, Lisboa, Barbosa (2022). *An automatic fire detection system based on deep convolutional neural networks for low-power, resource-constrained devices.* Neural Computing and Applications, 34(18), 15349–15368. | NCAA | **Chính là bài công bố bộ dữ liệu D-Fire** mà đồ án đang dùng — trích dẫn khi dùng dataset, không chỉ trích link GitHub. Bàn về thiết bị hạn chế tài nguyên, liên quan Tier 0. |
| Almeida, Huang, Nogueira, Bhatia, de Albuquerque (2022). *EdgeFireSmoke: A novel lightweight CNN model for real-time video fire–smoke detection.* IEEE Transactions on Industrial Informatics, 18(11), 7889–7898. | IEEE TII | Model CNN nhẹ chạy biên thời gian thực — ứng viên tham khảo cho `docs/03_model_selection.md` phần A (chọn CNN cho Tier 0). |

*(Xếp hạng Q của IEEE Access/TII và NCAA theo hiểu biết chung là Q1, nhưng nên tự kiểm lại
trên scimagojr.com trước khi ghi vào báo cáo chính thức — xếp hạng đổi theo năm.)*

---

## 5. Khoảng trống mà cả 3 bài đều không lấp — chính là chỗ đứng của đồ án

Đây là đoạn nên đưa thẳng vào phần "Đóng góp" của báo cáo:

- **Ahn et al. xử lý nhiễu hoàn toàn bằng cách nhồi ảnh âm vào tập train** (514 ảnh chống báo
  giả). Không có tầng xác nhận theo thời gian. Tự họ kết luận (tr.13): hệ thống *"khó dùng một
  mình... chỉ nên dùng kết hợp với đầu báo cháy thông thường"*. Nguồn nhiễu chưa từng xuất hiện
  trong tập train (ví dụ một loại đèn mới) sẽ vẫn báo nhầm.
- **FIRESTART có xử lý thời gian nhưng chỉ để LÀM MƯỢT nhiễu ngẫu nhiên**, không đo tốc độ lan
  rộng hay tần số nhấp nháy đặc trưng của lửa thật. Không phân biệt được nhang (ổn định theo
  thời gian) với lửa thật (dao động ngẫu nhiên 1–15 Hz) vì cả hai đều cho chuỗi xác suất ổn định
  sau khi làm mượt.
- **Không bài nào dùng tốc độ lan rộng (spread_rate) làm tiêu chí phân biệt nguồn nhiệt "có kiểm
  soát" (nhang, bếp gas — diện tích không đổi theo thời gian) với "mất kiểm soát"** (lửa lan —
  diện tích tăng dần). Đây là điểm cần bounding box theo thời gian, mà chỉ có detector (không
  phải classifier như FIRESTART dùng) mới đo được.

→ Ba dòng trên là câu trả lời chuẩn bị sẵn cho câu hội đồng: **"Đóng góp mới của đồ án so với
các nghiên cứu đã có là gì?"** (câu hỏi số 10 trong `docs/05_report_outline.md`).

---

## 6. Việc còn lại của mục Literature Review

- [x] Đọc kỹ Ahn et al. 2023 (JBE, Q1)
- [x] Đọc kỹ FIRESTART (ICIAP 2023 Workshops)
- [x] Đọc bài gốc ONFIRE 2023 metrics (JAIHC, Q1) — lấy công thức TP/FP/FN/D/FDS
- [x] Tra xếp hạng Q của 3 nguồn trên (Scopus/SJR)
- [ ] Đọc thêm 1 trong 4 bài đề xuất ở mục 4 (ưu tiên de Venâncio 2023 — sát cascade nhất)
- [ ] Tìm bản dịch/tiêu chuẩn PCCC Việt Nam tương đương UL 268B / ISO 7240-9 (nếu có) để đối
      chiếu khi thiết kế thực nghiệm ở Bước 9–10
- [ ] Viết đoạn "Related Work" hoàn chỉnh cho báo cáo (khung nội dung đã có ở tài liệu này,
      cần diễn đạt lại thành văn liền mạch thay vì bảng liệt kê)
