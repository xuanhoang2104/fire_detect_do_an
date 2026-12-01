# Kiến trúc hệ thống (GĐ1-W1)

Tài liệu này giải thích **vì sao** hệ thống được thiết kế như vậy — phần bạn cần nắm để trả lời
câu hỏi của hội đồng. Phần *làm như thế nào* nằm trong `docs/00_START_HERE.md`.

## 1. Bài toán: hai mục tiêu kéo ngược nhau

| Mục tiêu | Chỉ số | Nếu chỉ tối ưu riêng nó thì sao? |
|---|---|---|
| Không bỏ sót cháy thật | Recall ≥ 95–98% | Hạ ngưỡng thật thấp → báo động liên tục → người dùng tắt hệ thống → mất tác dụng |
| Không báo động giả | FPR rất thấp | Nâng ngưỡng thật cao → bỏ sót đám cháy nhỏ mới bùng → mất tác dụng |

Không thể tối ưu cả hai bằng **một** ngưỡng duy nhất trên **một** model duy nhất.
Đó là lý do dùng kiến trúc phân tầng (cascade): mỗi tầng chịu trách nhiệm một mục tiêu khác nhau.

## 2. Vì sao chia tầng thay vì dùng một model duy nhất

**Lý do 1 — Chi phí tính toán.**
Nhà bình thường 99,99% thời gian không có cháy. Chạy YOLO liên tục 24/7 trên mọi khung hình là
lãng phí. Tier 0 (xử lý ảnh cổ điển + CNN nhỏ) rẻ hơn nhiều lần, đóng vai trò "canh gác" và chỉ
đánh thức tầng nặng khi cần. Đây là hướng *cascaded / wake-up detection* (tham khảo ONFIRE 2023).

**Lý do 2 — Một khung hình tĩnh không đủ thông tin.**
Nhang bàn thờ, đèn LED đỏ, nắng qua rèm có màu sắc và hình dạng **rất giống lửa** trong một khung
hình đơn lẻ. Kể cả người cũng khó phân biệt nếu chỉ nhìn ảnh tĩnh. Phải quan sát theo **thời gian**:

| Đặc trưng thời gian | Lửa thật | Nhang / LED / nắng rèm |
|---|---|---|
| Tần số nhấp nháy (1–15 Hz) | Cao, dao động ngẫu nhiên do dòng đối lưu | Gần 0 (LED, nắng) hoặc rất chậm (nhang) |
| Tốc độ lan rộng | Diện tích tăng dần theo thời gian | Không đổi |
| Độ bền vững | Cao và tăng dần | Nhang: cao nhưng tĩnh; nắng: thay đổi thất thường |

Đây chính là cơ sở khoa học của Tier 2 và là đóng góp chính của đồ án.

**Lý do 3 — Cần giải thích được quyết định.**
Hệ thống an toàn không nên là hộp đen. Với logic mờ, mỗi cảnh báo đều truy ngược được về luật cụ thể
("nhấp nháy cao + lan rộng nhanh + bền vững → nguy hiểm"). Nếu dùng mạng nơ-ron end-to-end, khi hệ
thống báo sai sẽ không biết vì sao và không biết sửa ở đâu.

## 3. Luồng dữ liệu

```
Camera EZVIZ CS-H1c ──RTSP──► RtspClient ──khung hình──► RingBuffer (giữ 3–5 giây gần nhất)
                                              │
                                              ▼
                                    ┌─────────────────────┐
                                    │  TIER 0: Risk Gate  │  chạy MỌI khung hình, rất rẻ
                                    │  · frame difference │  mục tiêu: recall ≈ 0.99
                                    │  · YCbCr / HSV mask │  chấp nhận báo nhầm nhiều
                                    │  · coarse flicker   │
                                    │  · CNN nhẹ (INT8)   │
                                    └──────────┬──────────┘
                                     đánh thức │ (nếu nghi ngờ)
                                               ▼
                                    ┌─────────────────────┐
                                    │  TIER 1: YOLOv8-n/s │  chỉ chạy khi được đánh thức
                                    │  bbox + confidence  │  trả lời: lửa/khói ở ĐÂU
                                    └──────────┬──────────┘
                                               │ tích lũy qua nhiều khung hình
                                               ▼
                                    ┌─────────────────────┐
                                    │  TIER 2: Temporal   │  cửa sổ trượt vài giây
                                    │  + Fuzzy inference  │  mục tiêu: FPR rất thấp
                                    │  flicker/spread/    │  trả lời: có NGUY HIỂM không
                                    │  persistence        │
                                    └──────────┬──────────┘
                                               ▼
                              An toàn ─── Nghi ngờ ─── Nguy hiểm
                                             │             │
                                             ▼             ▼
                                      Zalo (thông báo)   Zalo + còi + ngắt gas/điện
                                             │
                                             ▼
                                   Dashboard local (log, lịch sử, độ trễ)
```

## 4. Vì sao dữ liệu không rời khỏi nhà

Toàn bộ AI chạy trên máy tính/server đặt trong nhà. Camera chỉ truyền RTSP trong mạng LAN.
Chỉ khi có cảnh báo mới gửi **một ảnh** ra ngoài qua Zalo. Lợi ích:
riêng tư (video sinh hoạt không lên cloud), độ trễ thấp (không phụ thuộc internet),
chi phí bằng 0 (không thuê dịch vụ cloud), và vẫn hoạt động khi mạng chập chờn.

## 5. Tiêu chí thành công (chốt tại kick-off GĐ1-W1)

| Tiêu chí | Ngưỡng đạt | Đo ở bước |
|---|---|---|
| Recall toàn hệ thống | ≥ 95–98% | Bước 10 |
| FPR trên từng loại nhiễu VN | báo cáo riêng từng loại, càng thấp càng tốt | Bước 10 |
| Độ trễ end-to-end (cháy → điện thoại rung) | báo cáo con số cụ thể | Bước 9 |
| Tỉ lệ khung hình phải chạy YOLO | càng thấp càng tốt (chứng minh lợi ích cascade) | Bước 10 |
| Cohen's kappa (3 mức cảnh báo) | ≥ 0.6 là đồng thuận tốt | Bước 10 |

## 6. Những giả định và giới hạn (nên nói rõ trong báo cáo)

Hội đồng đánh giá cao việc sinh viên tự nêu giới hạn thay vì giấu. Gợi ý các điểm cần nêu:

- Camera cố định, không xoay/di chuyển (frame differencing dựa trên giả định này).
- Chỉ xử lý cháy trong tầm Vnhìn camera; cháy trong tủ/sau vách không phát hiện được.
- Ban đêm camera chuyển hồng ngoại → ảnh xám, mask màu mất tác dụng. Xử lý thế nào? (nêu hướng)
- Tập dữ liệu công khai chủ yếu là cháy đã lớn; cháy mới bùng (vài giây đầu) còn ít mẫu.
- Chưa xử lý nhiều camera đồng thời.

## 7. Nguồn tham khảo (GĐ1-W1 Literature review)

Chi tiết đầy đủ, có phân tích và trích số liệu cụ thể ở **`docs/06_literature_review.md`**.
Danh sách dưới đây chỉ là bảng theo dõi tiến độ đọc:

- [x] Ahn, Choi, Kim (2023) — EFDM, thực nghiệm đốt thật theo chuẩn UL 268B/ISO 7240-9 (JBE, Q1)
- [x] FIRESTART (Zedda et al., ICIAP 2023 Workshops) — classifier + làm mượt theo thời gian
- [x] ONFIRE 2023 Contest paper (Gragnaniello et al., JAIHC, Q1) — định nghĩa metric TP/FP/FN/D/FDS
- [ ] de Venâncio et al. 2023 — kiến trúc lai không gian-thời gian (NCAA) — **ưu tiên đọc tiếp theo**
- [ ] Xie et al. 2020 — đặc trưng nhấp nháy động học + đặc trưng tĩnh sâu (IEEE Access)
- [ ] de Venâncio et al. 2022 — bài công bố bộ dữ liệu D-Fire (NCAA)
- [ ] Almeida et al. 2022 — EdgeFireSmoke, CNN nhẹ chạy biên (IEEE TII)
- [ ] Chen et al. — luật màu lửa trong không gian YCbCr / RGB
- [ ] Mamdani fuzzy inference (giáo trình điều khiển mờ)
- [ ] Tiêu chuẩn PCCC Việt Nam tương đương UL 268B / ISO 7240-9 (nếu có, để đối chiếu thực nghiệm)
