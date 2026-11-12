# web/ui/ — giao diện FireWatch (React)

Giao diện giám sát mới, thay cho giao diện HTML thuần cũ. Spec: `docs/superpowers/specs/2026-11-11-ui-redesign-design.md`.

**Stack:** React 19.3.1, TypeScript 6.0.3, Tailwind CSS 4.3.5, Vite 8.3.8, Vitest 5.1.0 (+ Testing Library, jsdom), ESLint 10, icon `lucide-react`, font Inter (đóng gói sẵn, không tải từ internet).

## Được phục vụ thế nào

- `npm run build` ghi ra `src/firesmoke/server/static/app` (base `/app/`).
- FastAPI (`server/api.py`) phục vụ bản build ở **`/`**; giao diện cũ vẫn ở **`/legacy`**.
- **Sau mỗi thay đổi giao diện: chạy `npm run build` rồi commit cả `src/firesmoke/server/static/app`.** Máy demo không cần Node.

## Chạy khi phát triển

```powershell
cd FIRE_SMOKE_DETECT
.\.venv\Scripts\python.exe scripts/run_app.py      # backend ở :8000
cd web\ui
npm install
npm run dev                                         # Vite, tự proxy /api sang :8000
```

## Chế độ mock (không cần backend)

```powershell
npx vite --mode mock
```

Đổi trạng thái `/api/status` bằng `http://localhost:5173/__mock/scenario?name=<tên>` với `<tên>` là một trong
(định nghĩa ở `mock/fixtures.ts`, `SCENARIOS`): `idle`, `safe`, `suspicious`, `danger`, `danger_latched`,
`danger_camera_lost`, `pending`, `stale`, `error`, `video_running`.
Giả lập mất kết nối: `/__mock/offline?on=1` (tắt: `on=0`). Mock chỉ chạy ở `serve`, không vào bản build.

## Kiểm tra

```powershell
npm test            # vitest
npm run typecheck   # tsc cho src và cấu hình node
npm run lint        # eslint
npm run build       # typecheck + vite build -> static/app
```

## Các trang và điều hướng

Giao diện hỗ trợ 6 trang chính và 1 chế độ trình chiếu chuyên dụng:
- **`#/overview` (Tổng quan):** Màn hình mở đầu tổng hợp trạng thái thời gian thực (`StatusHero`), camera trực tiếp, 4 chỉ số 24 giờ, dải thời gian 24 giờ SVG (`DayTimeline`), và lưới ảnh sự kiện (`EventGrid`).
- **`#/live` (Giám sát trực tiếp):** Xem trực tiếp camera, dải mức 10 phút (`LevelTimeline`), biểu đồ sóng tỉ lệ lửa/khói (`RatioChart`), sơ đồ luồng Cascaded Edge AI (`PipelineDiagram`), và nút "Trình chiếu" TV.
- **`#/video` (Kiểm thử video):** Chọn video hoặc luồng RTSP, biểu đồ diễn biến thời gian thực khi chạy, lưới sự kiện và kết quả phân tích.
- **`#/history` (Lịch sử):** Bảng tổng hợp các phiên chạy và chi tiết các sự kiện cảnh báo.
- **`#/models` (Mô hình):** Danh mục trọng số YOLO kèm thanh so sánh độ thu hồi (Recall) theo từng tập kiểm thử (Ảnh màu, Ảnh xám, Hồng ngoại thật, D-Fire) và danh sách động cơ suy luận.
- **`#/record` (Quay video):** Thu thập dữ liệu video từ camera và lưu trữ theo phiên.
- **`#/tv` (Trình chiếu toàn màn hình):** Layout Dark mode độc lập không sidebar, tối ưu cho phòng điều hành và máy chiếu, tích hợp đồng hồ số và bảng telemetry 4 chỉ số.
- **`AlarmOverlay` & `DangerViewportBorder`:** Tự động kích hoạt modal cảnh báo toàn màn hình và viền đỏ chu vi viewport trên bất kỳ trang nào khi hệ thống phát hiện mức Nguy hiểm.

## Hệ thống thiết kế

- Màu thương hiệu **#94C7DC** chỉ dùng cho hành động chính, mục đang chọn và viền focus. Không dùng để biểu thị mức cảnh báo.
- Mức cảnh báo luôn có **màu + biểu tượng + chữ** (không chỉ dựa vào màu):

| Khoá | Nhãn | Màu (sáng / tối) |
|---|---|---|
| `safe` | An toàn | xanh lục `#0F766E` / `#4CC38A` |
| `suspicious` | Nghi ngờ | hổ phách `#F2A900` (chữ `#8A5A00`) / `#F5B83D` |
| `danger` | Nguy hiểm | đỏ `#B42318` / `#FF6B5E` (nền đặc `#B42318`) |
| `pending` | Chưa kết luận | trung tính `#5D6570` / `#9AA3AD` |
| `camera_lost` | Mất camera | trung tính, viền đứt |
| `offline` | Mất kết nối máy chủ | trung tính, viền đứt |
| `stale` | Bộ xử lý không phản hồi | trung tính, viền đứt |

- **Muốn đổi nhãn/biểu tượng:** sửa một file `src/alert/levels.ts`. **Muốn đổi màu:** sửa biến trong `src/index.css`
  (`--safe`, `--warn`, `--danger`, `--neutral`... cho cả hai theme). Màu vẽ lên video bên backend
  (`src/firesmoke/app/worker.py`, `LEVEL_COLORS`, thứ tự BGR) phản chiếu các màu này và phải sửa tay cho khớp.
