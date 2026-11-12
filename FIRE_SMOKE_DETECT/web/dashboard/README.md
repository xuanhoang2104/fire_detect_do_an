# web/dashboard/ — giao diện giám sát cục bộ (Bước 9)

> **LỖI THỜI.** Tài liệu này mô tả các endpoint không tồn tại (`/api/alerts`, `/api/latency`, `/api/actuators/reset`...). Giao diện hiện tại là React ở `web/ui/` — xem `web/ui/README.md`. Nội dung bên dưới giữ lại để tham khảo lịch sử.

⚠️ **Giữ đơn giản.** Dashboard không phải trọng tâm đồ án. Một file `index.html`
gọi vài API là đủ. Thời gian dành cho Bước 10 (đánh giá) sẽ có lợi cho điểm số hơn nhiều.

## Cần hiển thị gì

| Mục | Lấy từ API | Vì sao cần |
|---|---|---|
| Trạng thái camera (đang kết nối / mất kết nối) | `GET /api/status` | Chứng minh hệ thống đang chạy |
| Lịch sử cảnh báo + ảnh hiện trường | `GET /api/alerts` | Demo khi bảo vệ |
| Mức cảnh báo hiện tại (An toàn/Nghi ngờ/Nguy hiểm) | `GET /api/status` | Trực quan |
| Độ trễ từng tầng (ms) | `GET /api/latency` | **Số liệu cho báo cáo Bước 9** |
| Tỉ lệ khung hình phải chạy YOLO | `GET /api/status` | **Số liệu chứng minh lợi ích cascade** |
| Nút reset thiết bị đang ở trạng thái giữ (van gas) | `POST /api/actuators/reset` | Van gas không được tự mở lại |

## Gợi ý kỹ thuật

- HTML + JavaScript thuần, `fetch()` gọi API, `setInterval` 2 giây làm mới một lần.
  Không cần React/Vue cho quy mô này.
- Muốn cập nhật tức thời hơn thì dùng WebSocket, nhưng polling 2 giây là đủ cho demo.
- Nếu FastAPI phục vụ file tĩnh: `app.mount("/", StaticFiles(directory="web/dashboard", html=True))`.

## Cho buổi bảo vệ

Chuẩn bị sẵn **ảnh chụp màn hình dashboard lúc đang có cảnh báo thật**.
Demo trực tiếp có thể gặp sự cố (mạng, camera), ảnh chụp là phương án dự phòng an toàn.
