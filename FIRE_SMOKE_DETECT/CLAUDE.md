# FIRE_SMOKE_DETECT — hướng dẫn cho Claude

Hệ thống cảnh báo cháy/khói cho hộ gia đình: camera EZVIZ (RTSP) → Tier 0 (EdgeGate) → Tier 1 (YOLOv8n)
→ Tier 2 (đặc trưng thời gian + logic mờ) → chốt Nguy hiểm → app FireWatch / Telegram.
Đồ án sinh viên: người dùng phải **hiểu và bảo vệ** được từng phần code. Trả lời bằng **tiếng Việt**, ngắn gọn.

## Đọc trước khi làm
- `docs/20_ke_hoach_tiep_theo.md` — dự án đang ở đâu, việc tiếp theo
- `docs/21_thiet_ke_tier2.md` — thiết kế Tier 2, các bước S1–S10
- `docs/CONTRACT.md` — **chia việc giữa 2 chat + giao diện chung** (bắt buộc đọc)
- `docs/04_experiment_log.md` — nhật ký số đo (nơi ghi mọi kết quả/lần chỉnh)

## Chạy lệnh
Dùng Python của `.venv` trong thư mục dự án (PowerShell). Test: `python -m pytest tests -q` (toàn bộ phải giữ pass).

## Quy tắc làm việc
1. **Trước khi sửa code:** nói 2–3 dòng: sẽ sửa file nào, để làm gì, vì sao.
2. **Sau khi sửa:** tóm tắt "đã đổi gì / vì sao / cách kiểm chứng"; ghi số đo vào `docs/04_experiment_log.md`.
3. Khái niệm mới (ngưỡng, vệt, hàm thuộc, IoU…) → giải thích 1–2 câu bằng ví dụ ở lần đầu xuất hiện.
4. **Chỉ sửa trong vùng của chat mình** (xem `docs/CONTRACT.md`). Cần đổi file vùng khác → ghi đề nghị vào mục
   "Yêu cầu giữa 2 chat" của CONTRACT, không tự sửa.
5. Mỗi chat làm trên **nhánh git riêng**; không commit lên `main` khi chưa được người dùng đồng ý.
6. Không hard-code số trong code: tham số nằm ở `configs/*.yaml`.
7. Cuối phiên: tóm tắt đã làm gì, file nào đổi, còn dang dở gì (để chat kia/phiên sau nối tiếp).

## Quy tắc dữ liệu (tránh "tự chấm bài mình")
- Chỉnh ngưỡng/hàm thuộc **chỉ trên lô `split=tune`** trong `DATA/video_manifest.csv`.
- Lô `split=eval`: chạy **1 lần** ở bước S8, **không chỉnh gì sau đó**. Không nhìn eval để sửa ngưỡng.
- Video mới phải gán `split` **trước khi** chạy.
- Không sửa/xoá `DATA/`, `runs/`, `weights/`, `.env`, `configs/camera.local.yaml` (có thông tin riêng).

## Bản đồ code
| Thư mục | Vai trò |
|---|---|
| `src/firesmoke/camera/` | RTSP, ring buffer, dò camera |
| `src/firesmoke/edge_gate/` | Tier 0 |
| `src/firesmoke/detection/` | Tier 1 YOLO |
| `src/firesmoke/temporal/`, `fuzzy/`, `decision/` | Tier 2 + bộ quyết định + chốt |
| `src/firesmoke/cascade/pipeline.py` | Ghép các tầng |
| `src/firesmoke/app/`, `server/`, `alert/` | App FireWatch, API, Telegram/Zalo |
| `src/firesmoke/evaluation/`, `scripts/evaluate_system.py` | Đánh giá toàn hệ thống |
