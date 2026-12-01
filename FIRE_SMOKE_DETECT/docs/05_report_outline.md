# Khung báo cáo cuối khóa

Ánh xạ từng chương với công việc đã làm, để bạn biết mỗi bước code sẽ "biến" thành phần nào của báo cáo.
Bám theo khung này ngay từ đầu thì cuối khóa chỉ việc ghép lại, không phải viết mới.

| Chương | Nội dung | Lấy từ đâu |
|---|---|---|
| 1. Mở đầu | Bối cảnh cháy nổ hộ gia đình VN, hạn chế của đầu báo khói truyền thống, mục tiêu, phạm vi | `docs/01_architecture.md` mục 1 |
| 2. Cơ sở lý thuyết & khảo sát | Phát hiện cháy bằng thị giác máy tính, cascaded/wake-up detection (ONFIRE 2023), luật màu YCbCr, đặc trưng nhấp nháy 1–15 Hz, logic mờ Mamdani | `docs/01_architecture.md` mục 7 |
| 3. Phân tích & thiết kế hệ thống | Hai mục tiêu đối nghịch, kiến trúc 3 tầng và lý do, sơ đồ luồng dữ liệu, tiêu chí thành công | `docs/01_architecture.md` |
| 4. Dữ liệu | 4 nguồn công khai, khảo sát, gán nhãn 3 mức, dữ liệu nhiễu tự quay, augmentation | `docs/02_dataset_protocol.md` |
| 5. Xây dựng Tier 0 | Frame differencing, mask màu, coarse flicker, CNN nhẹ, quantize INT8, ring buffer, tuning | Bước 3–5 + `docs/03` phần A |
| 6. Xây dựng Tier 1 | Lý do chọn YOLOv8, quá trình train, đọc kết quả, so sánh các lần train | Bước 6 + `docs/03` phần B + `docs/04` |
| 7. Xây dựng Tier 2 | Đặc trưng thời gian, thiết kế hàm thành viên, luật mờ, so sánh với GBT | Bước 7–8 + `docs/03` phần C |
| 8. Tích hợp hệ thống | Pipeline end-to-end, Zalo OA, actuator, dashboard, đo độ trễ | Bước 9 |
| 9. Thực nghiệm & đánh giá | Recall/FPR, FPR theo từng loại nhiễu, ablation, tiết kiệm tài nguyên, Cohen's kappa | Bước 10 |
| 10. Kết luận | Kết quả đạt được, hạn chế, hướng phát triển | `docs/01_architecture.md` mục 6 |

## Hình/bảng nên chuẩn bị sẵn (chụp ngay khi chạy được, đừng để cuối khóa)

- [ ] Sơ đồ kiến trúc 3 tầng
- [ ] Ảnh minh họa mask màu YCbCr trên khung hình thật
- [ ] Biểu đồ loss/mAP của YOLO (`results.png`)
- [ ] Ma trận nhầm lẫn
- [ ] Ảnh dự đoán đúng và **ảnh dự đoán sai** (báo cáo có phân tích lỗi luôn được đánh giá cao hơn)
- [ ] Đồ thị 3 đặc trưng thời gian theo thời gian, vẽ chồng lửa thật vs nhang trên cùng một trục
- [ ] Đồ thị các hàm thành viên mờ
- [ ] Ảnh chụp tin nhắn Zalo nhận được
- [ ] Ảnh chụp dashboard
- [ ] Bảng kết quả cuối cùng + bảng ablation

## Những câu hội đồng nhiều khả năng sẽ hỏi

Chuẩn bị trước câu trả lời, mỗi câu 3–4 câu nói:

1. Vì sao 3 tầng mà không dùng một model duy nhất? *(→ chi phí tính toán + ảnh tĩnh không đủ thông tin)*
2. Vì sao chọn YOLOv8-n/s mà không phải model khác? *(→ `docs/03` phần B)*
3. Hệ thống phân biệt nhang bàn thờ với lửa thật bằng cách nào? *(→ bảng 3 đặc trưng ở Bước 7 — câu này gần như chắc chắn được hỏi)*
4. Vì sao dùng logic mờ mà không dùng học sâu cho tầng xác nhận? *(→ `docs/03` phần C)*
5. Recall bao nhiêu, và **những trường hợp bị bỏ sót là gì**? *(→ phải xem lại ảnh sai, đừng chỉ đọc số)*
6. Ban đêm camera chuyển hồng ngoại, ảnh xám thì mask màu còn tác dụng không? *(→ hạn chế đã nêu, và hướng xử lý)*
7. Nếu mất internet thì sao? *(→ AI vẫn chạy cục bộ, còi vẫn kêu, chỉ Zalo bị chậm/dự phòng)*
8. Vì sao không xử lý trên cloud cho mạnh hơn? *(→ riêng tư, độ trễ, chi phí, phụ thuộc mạng)*
9. Dữ liệu train chủ yếu là cháy lớn, làm sao phát hiện cháy mới bùng? *(→ Home-fire chuyên về cháy sớm/ngọn lửa nhỏ, tăng imgsz khi train YOLO, hạn chế đã nêu)*
10. Đóng góp mới của đồ án so với các nghiên cứu đã có là gì? *(→ bộ dữ liệu nhiễu đặc thù VN + tầng xác nhận thời gian bằng fuzzy cho bối cảnh hộ gia đình)*
