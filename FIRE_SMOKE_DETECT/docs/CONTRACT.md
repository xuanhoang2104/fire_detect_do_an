# CONTRACT — chia việc giữa 2 chat

- **Cập nhật:** 13/10/2026
- Mục đích: hai chat Claude làm song song mà không giẫm chân nhau, và người dùng nắm được ai đang làm gì.
- Mỗi chat đọc file này **đầu phiên**; thay đổi giao diện chung hoặc cần việc từ chat kia → ghi ở mục 4.

## 1. Hai chat

| | **Chat A — Tier 2 (thuật toán)** | **Chat B — Camera & App (tích hợp)** |
|---|---|---|
| Nhánh git | `feat/tier2-tune` | `feat/camera-app` |
| Việc chính | **S7**: chỉnh hàm thuộc trên lô tune → **S8**: chạy eval 1 lần | **B1**: thử app với camera EZVIZ thật → **S9**: cắm `tier2` vào app, hiện lý do |
| Việc cụ thể | R2 báo nhầm nến IR (H 0,10–0,11); LED đỏ box tí hon; xác nhận Nguy hiểm theo khung; lửa nhỏ bị gọi là khói | `target_fps` 20→15; đo fps thực, độ trễ châm lửa→Telegram, thời gian báo MẤT CAMERA; hiển thị `reason` trên app + Telegram |
| Ghi kết quả vào | `docs/04` (mục S7/S8) | `docs/04` (mục B1/S9) |

## 2. Vùng sở hữu (chỉ sửa trong vùng của mình)

| Chat A | Chat B |
|---|---|
| `src/firesmoke/temporal/`, `fuzzy/`, `decision/tier2.py`, `decision/assoc.py` | `src/firesmoke/camera/`, `alert/`, `app/`, `server/` |
| `src/firesmoke/evaluation/`, `scripts/evaluate_system.py`, `scripts/tier2_demo.py` | `scripts/run_app.py`, `run_dashboard.py`, `find_camera.py`, `test_camera.py`, `telegram_setup.py` |
| `configs/tier2_fuzzy.yaml`, `configs/fuzzy_rules.yaml` | `configs/camera.yaml`, `alert.yaml` (không đụng `camera.local.yaml`) |
| `tests/test_tier2_*`, `test_temporal.py`, `test_fuzzy.py`, `test_system_eval.py` | `tests/test_app_*`, `test_rtsp_client.py`, `test_ring_buffer.py`, `test_telegram.py` |

**Vùng chung (cần báo bên kia trước khi sửa):**
`configs/app.yaml` · `decision/base.py`, `latch.py`, `simple.py` · `cascade/pipeline.py` · `DATA/video_manifest.csv` · `docs/04_experiment_log.md`.

- `configs/app.yaml`: Chat B sửa `worker.target_fps`; Chat A **không** đổi `decision.backend` cho tới khi S7 xong và người dùng đồng ý.
- `docs/04`: chỉ **thêm** mục mới ở cuối, không sửa mục của chat kia.
- `video_manifest.csv`: video mới do người dùng quay → Chat A gán `split` (tune/eval); Chat B không tự đổi nhãn.

## 3. Giao diện chung (hợp đồng — đổi thì phải báo)

```python
# decision/base.py
Decider.update(timestamp, detections, frame=None) -> Decision | None
Decision(level, ..., reason: str)       # level: An toàn / Nghi ngờ / Nguy hiểm
```

- `decision.backend` trong `configs/app.yaml`: `simple` | `assoc` | `tier2` (qua `make_decider`).
- `LatchingDecider` bọc ngoài mọi bộ quyết định: chốt Nguy hiểm đến khi người xác nhận, giữ Nghi ngờ 60 s.
- Camera EZVIZ phát **15 fps** → Tier 2 đo tối đa 7,5 Hz; `worker.target_fps` phải bằng 15.
- Chat B **chỉ đọc** `Decision.level` và `Decision.reason`; không phụ thuộc đặc trưng/luật bên trong Tier 2.
- Nếu Chat A đổi cấu trúc `Decision` → ghi ở mục 4 trước, Chat B sửa `worker.py` sau.

## 4. Yêu cầu giữa 2 chat (thêm dòng mới ở cuối, ghi ngày)

| Ngày | Từ → Đến | Yêu cầu | Trạng thái |
|---|---|---|---|
| 13/10 | A → B | Khi thử camera thật (B1) lưu video thô các lần thử vào `DATA/` để A dùng làm lô tune/eval | chờ |
| 13/10 | B → A | Khi S7 xong báo để B đổi `backend: tier2` và thử S9 | chờ |
| 12/11 | B → A | **Thông báo (vùng chung, đã sửa trên nhánh `feature/ui-redesign`):** `decision/latch.py` — giữ Nghi ngờ 60 s giờ tính từ lần cuối có box mà bộ bên trong **không** kết luận An toàn (`_last_alarm`), không còn từ box bất kỳ; trước đó đèn LED bị YOLO bắt box mỗi < 60 s làm Nghi ngờ kẹt mãi dù Tier 2 nói An toàn (test `test_suspicious_hold_not_refreshed_by_boxes_inner_judged_safe`). `clear_for_sec`, chữ ký `Decider`/`Decision` không đổi. `configs/app.yaml`: chỉ sửa comment. Chi tiết: `docs/04` mục "App FireWatch — giao diện mới + sửa logic cảnh báo". | báo A |

## 5. Bàn giao
Cuối mỗi phiên, mỗi chat ghi 3 dòng ở đây: đã làm gì · file đã đổi · còn dang dở.

- **Chat A:** …
- **Chat B:** …
