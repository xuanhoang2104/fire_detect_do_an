# firesmoke — gói triển khai hệ thống báo cháy

Gói này chứa toàn bộ hệ thống phát hiện lửa/khói của nhóm, sẵn sàng chạy trên máy chủ: code, trọng số mô hình,
cấu hình, máy chủ HTTP (FastAPI), Dockerfile, test và 2 video mẫu. Không cần thư mục `pipeline_v2` hay dữ liệu train.

```
khung hình ─► Tier 0  MOG2: cảnh đứng yên thì bỏ qua (tiết kiệm GPU)
          ─► Tier 1  YOLO26n "T_26n" (2,38 triệu tham số, ngưỡng 0,03): tìm lửa / khói
          ─► Tier 2  bám vệt + logic mờ: lọc báo nhầm, giữ lửa bị che → 4 mức
          ─► Tier 3  ngữ cảnh đồ vật (YOLOE-26l + CLIP): lửa đang cháy trên/cạnh vật gì → câu cảnh báo có vị trí
```

| Mức | Tên (`ten_muc`) | Ý nghĩa | Hành vi |
|---|---|---|---|
| 0 | `an_toan` | không thấy gì | — |
| 1 | `theo_doi` | có vệt nghi lửa nhưng chưa đủ bằng chứng | **im lặng**, không báo người dùng |
| 2 | `nghi_ngo` | đáng ngờ | báo nhẹ; giữ 60 s |
| 3 | `nguy_hiem` | cháy | báo ngay; **chốt** đến khi người dùng xác nhận (`/xac_nhan`) |

## 1. Yêu cầu máy chủ

- GPU NVIDIA, VRAM ≥ 4 GB (mô hình dùng ~1,2 GB, dùng chung cho mọi camera), driver hỗ trợ CUDA 12.x.
- Python 3.10–3.12, ~3 GB ổ đĩa (trọng số 1,2 GB).
- Không có GPU: vẫn chạy được nhưng phải tắt Tier 3 (`tier3.enabled: false` trong `config.yaml`) — chậm và mất câu
  "lửa trên/cạnh vật gì"; báo cháy (Tier 0–2) vẫn đủ.

## 2. Cài đặt và chạy

### Cách A — Docker (khuyến nghị)
```bash
docker build -t firesmoke:1.0 .
docker run -d --gpus all -p 8000:8000 \
  -v $(pwd)/data:/app/data -v $(pwd)/configs/khai_bao:/app/configs/khai_bao \
  --name firesmoke firesmoke:1.0
curl http://localhost:8000/health
```
Máy chủ cần NVIDIA Container Toolkit để dùng `--gpus all`. Ổ chứa dữ liệu Docker cần trống **≥ 15 GB** (ảnh nền PyTorch
~10 GB sau giải nén + thư viện + 1,2 GB trọng số).
Đã kiểm thử (16/10/2026, Docker Desktop + WSL2, RTX 3060): build ảnh thành công (~14 GB); trong container thấy GPU,
**15/15 test đạt**; chạy máy chủ thật, tải 2 video mẫu qua HTTP → kết quả trùng lúc kiểm định (video cháy Nguy hiểm lúc
18,93 s, video bàn thờ An toàn), video chú thích tiếng Việt hiển thị đúng. Sau khi build trên máy chủ, kiểm tra nhanh:
`docker run --rm --gpus all firesmoke:1.0 python tests/run_tests.py`.
Cách B (pip) cũng đã kiểm thử: 15/15 test đạt, chạy lại 4 video kiểm định cho kết quả trùng khớp.

### Cách B — pip
```bash
pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu126   # theo CUDA của máy
pip install -r requirements.txt
python tests/run_tests.py                       # 15 test, ~1-2 phút (nạp mô hình thật)
uvicorn server.app:app --host 0.0.0.0 --port 8000 --workers 1
```
**Luôn chạy từ thư mục gốc của gói** và **chỉ 1 worker**: trạng thái camera/job nằm trong bộ nhớ tiến trình, mô hình nạp
1 lần lúc khởi động (~15–30 s). Tài liệu API tự sinh: `http://<máy>:8000/docs`.

Thử nhanh không cần máy chủ HTTP:
```bash
python run_video.py mau/03_giay_chay_bep__ky_vong_NGUY_HIEM.mp4 mau/02_nen_nhang_ban_tho__ky_vong_KHONG_NGUY_HIEM.mp4 --out ket_qua
# kỳ vọng: video 03 → NGUY HIỂM lúc 18,9 s; video 02 (nến + nhang trên bàn thờ) → AN TOÀN
```

## 3. API

Mọi `/v1/*` cần header `X-API-Key` nếu đặt `server.api_key` trong `config.yaml`.

### 3.1 Tải video lên (xử lý nền, lần lượt từng video)
```bash
curl -F "file=@clip.mp4" "http://localhost:8000/v1/videos?ten=bep_tang1"         # -> {"job_id": "a1b2c3..."}
curl "http://localhost:8000/v1/jobs/a1b2c3..."                                     # trang_thai: cho | dang_chay | xong | loi, tien_do 0-1
curl "http://localhost:8000/v1/jobs/a1b2c3...?day_du=true"                         # kèm dòng thời gian mỗi 0,5 s
curl -o ra.mp4 "http://localhost:8000/v1/jobs/a1b2c3.../video"                     # video có chú thích tiếng Việt
```

### 3.2 Camera RTSP / HTTP (máy chủ tự đọc, tự kết nối lại)
```bash
curl -X POST localhost:8000/v1/cameras -H "Content-Type: application/json" \
     -d '{"camera_id": "bep_tang1", "ten": "Bếp tầng 1", "source": "rtsp://user:pass@192.168.1.20:554/stream1"}'
curl localhost:8000/v1/cameras                          # danh sách + trạng thái + mức hiện tại
curl localhost:8000/v1/cameras/bep_tang1                # kết quả khung mới nhất + thống kê
curl -o a.jpg localhost:8000/v1/cameras/bep_tang1/snapshot.jpg
# xem trực tiếp trên web: <img src="http://<máy>:8000/v1/cameras/bep_tang1/mjpeg">
curl -X DELETE localhost:8000/v1/cameras/bep_tang1
```
Máy chủ lấy **khung mới nhất** ở ~15 khung/giây; máy chậm thì bỏ khung chứ không trễ dần.

### 3.3 Đẩy từng khung (thiết bị biên / app tự đọc camera)
```bash
curl -F "file=@frame.jpg" "localhost:8000/v1/cameras/cam_01/frame?t=12.4"
```
Camera tự tạo ở khung đầu. Gửi **đúng thứ tự, ~15 khung/giây** (Tier 0 và Tier 2 tính theo nhịp này; khác thì đặt
`fps` khi tạo camera). `t` = giây kể từ khung đầu; bỏ trống thì dùng đồng hồ máy chủ.

### 3.4 Cảnh báo
- Mỗi lần **mức đã chốt tăng lên Nghi ngờ hoặc Nguy hiểm** sinh 1 cảnh báo: nằm trong kết quả khung (`canh_bao`),
  lưu ở `GET /v1/events?camera_id=...`, và nếu đặt `server.webhook_url` thì máy chủ `POST` JSON tới đó:
```json
{"camera_id": "bep_tang1", "camera": "Bếp tầng 1", "muc": 3, "ten_muc": "nguy_hiem", "t": 18.93,
 "luc": "2026-10-15T21:03:11+07:00",
 "noi_dung": "NGUY HIỂM — Bếp tầng 1: phát hiện lửa · trên TÚI NILON (dễ cháy cao) · cạnh nồi · vị trí chính giữa",
 "luat": "84đ R0, R6", "box": [0.41, 0.38, 0.57, 0.66]}
```
- Người dùng xử lý xong: `POST /v1/cameras/{id}/xac_nhan?tam_im_s=300` — bỏ mức chốt; lửa còn thì báo lại, trừ khi
  `tam_im_s` > 0 (tạm im trong ngần ấy giây). `POST /v1/cameras/{id}/reset` xoá toàn bộ trạng thái (vd sau khi xoay camera).

### 3.5 Khai báo đồ vật cố định của camera (nên làm khi lắp camera)
Detector đồ vật còn nhầm (đèn LED hoa sen ↔ hoa, bàn thờ lạ…). Khai báo 1 lần, Tier 3 tin khai báo hơn detector:
```bash
curl -X PUT localhost:8000/v1/cameras/phong_khach/khai_bao -H "Content-Type: application/json" -d '{"do_vat": [
  {"vi": "đèn trang trí", "box": [0.15, 0.55, 0.25, 0.75]},
  {"vi": "bàn thờ",       "box": [0.40, 0.10, 0.70, 0.90]}]}'
```
`box` = [x1, y1, x2, y2] chuẩn hoá 0–1 trên khung hình. Tên phải có trong `vocabulary` của `configs/tier3_context.yaml`
(vd `bàn thờ`, `nến`, `bếp gas`, `đèn bàn`, `đèn trang trí`, `rèm cửa`, `sofa`, `ổ cắm`…). Đèn khai báo = "nguồn sáng":
ánh sáng nằm gọn trong đèn là bình thường, lửa to vượt đèn vẫn báo. File lưu ở `configs/khai_bao/<camera_id>.json`.

### 3.6 Kết quả mỗi khung (`POST .../frame`, `GET /v1/cameras/{id}`)
```json
{"camera_id": "cam_01", "t": 12.4, "muc": 2, "muc_chot": 2, "ten_muc": "nghi_ngo", "nhan_muc": "NGHI NGỜ",
 "che_do": "mau", "tier0_thuc": true, "lan_dau": {"theo_doi": 3.9, "nghi_ngo": 12.4, "nguy_hiem": null},
 "vet": [{"id": 0, "lop": "lua", "muc": 2, "trang_thai": "visible", "rui_ro": 50.0, "ly_do": "50đ R3",
          "box": [0.41, 0.38, 0.57, 0.66], "vi_tri": "chính giữa", "ngu_canh": "cạnh nồi · vị trí chính giữa",
          "vat_chay": null}],
 "canh_bao": null}
```
`muc` = mức tức thời, `muc_chot` = mức hiển thị cho người dùng (đã chốt/giữ). `che_do`: `mau` | `ir` (hồng ngoại ban đêm).
`trang_thai` của vệt: `visible` | `hidden` (lửa bị che, giữ nhờ ánh lửa / khói xung quanh).

### 3.7 Dùng trực tiếp trong Python (không qua HTTP)
```python
from firesmoke.pipeline import Engine
eng = Engine()                                # đọc config.yaml
cam = eng.camera("bep_tang1", fps=15)
res = cam.process(frame_bgr, t)               # gọi theo thứ tự thời gian, ~15 khung/giây
img = cam.render()                            # khung có chú thích (numpy BGR)
```

## 4. Hiệu năng đo được (RTX 3060 12 GB, Windows, 1 tiến trình)

| Đo | Kết quả |
|---|---|
| GPU cho toàn bộ mô hình (dùng chung mọi camera) | ~1,2 GB |
| Video thật 1 camera, cảnh có cháy (Tier 1–3 chạy liên tục) | ~35 khung/giây xử lý |
| Video thật 1 camera, cảnh yên (Tier 0 cho YOLO ngủ) | ~66 khung/giây |
| → số camera 15 khung/giây / 1 GPU loại này | ~2 khi tất cả đang có sự kiện; nhiều hơn khi cảnh yên |
| Tier 3: detector đồ vật / CLIP | ~20–30 ms mỗi lần (≤ 1 lần/giây khi có sự kiện) / ~40 ms, chỉ khi có đồ vật mới |
| Từ "Theo dõi" đến "Nguy hiểm" (49 video nhóm quay) | trung vị 11,7 s, P90 23,4 s |

## 5. Giới hạn đã biết — đọc trước khi đưa cho người dùng thật

- Các con số chất lượng ở trên đo trên **49 video nhóm tự quay đã dùng để chỉnh hệ thống** (kiểm định, chưa phải test
  độc lập): 20/23 video cháy lên Nguy hiểm (23/23 ít nhất Nghi ngờ); 4/26 video không cháy bị báo Nguy hiểm nhầm.
- Báo nhầm còn lại: **đèn LED đổi màu dạng hoa sen** (camera hồng ngoại), hơi nước bốc lên dưới đèn, nến tự sáng. Khai báo
  đèn trang trí (mục 3.5) giảm được loại LED.
- Job video và danh sách cảnh báo **nằm trong bộ nhớ** — khởi động lại máy chủ là mất (video kết quả vẫn ở `data/jobs/`).
  Cần lưu lâu dài thì dùng webhook đẩy sang CSDL của máy chủ chính.
- Gọi mô hình được khoá tuần tự (an toàn đa luồng). Nhiều camera hơn khả năng 1 GPU → chạy thêm container trên GPU khác,
  chia camera giữa các container.
- Không có xác thực người dùng — đặt sau backend của nhóm hoặc bật `api_key`.

## 6. Cấu trúc thư mục

```
firesmoke/      code chạy (pipeline.py = Engine/Camera; render.py = vẽ chú thích; tier0..tier3 = các tầng)
server/app.py   máy chủ HTTP
run_video.py    chạy video từ dòng lệnh
config.yaml     cấu hình triển khai (thiết bị, ngưỡng, bật/tắt tầng, webhook, api_key)
configs/        tham số mô hình + luật mờ (tier2_hybrid.yaml), từ vựng đồ vật (tier3_context.yaml), khai_bao/
weights/        T_26n.pt (lửa/khói), yoloe-26l-seg.pt + tier3_text_pe_26l.pt (đồ vật), ViT-L-14.pt (CLIP),
                mobileclip2_b.ts (chỉ cần khi SỬA từ vựng đồ vật trên máy không có mạng; có thể xoá)
fonts/          DejaVu Sans (chữ tiếng Việt trên ảnh)
mau/            2 video mẫu nhóm quay + kỳ vọng trong tên file
tests/          test (python tests/run_tests.py)
BUILD_INFO.json ngày build, SHA-256 từng file, phiên bản thư viện đã kiểm thử
```

**Không sửa code trong thư mục này.** Gói được build tự động từ `pipeline_v2` (`python scripts/deploy/build_deploy.py`);
muốn đổi mô hình / luật thì sửa ở `pipeline_v2`, chạy lại kiểm định, rồi build gói mới. Được phép sửa: `config.yaml`,
`configs/khai_bao/`.

## Phiên bản 1.2 (07/12/2026) — luật ức chế N8 "cả khung chớp" (đèn LED / đèn cảnh sát)

- Tier 2 thêm biến `chop_canh`: tỉ lệ cặp khung liên tiếp trong 10 s mà độ sáng trung bình **cả khung** nhảy > 25.
- Luật N8 = `chop_canh` cao **và** vết không lớn lên → ức chế mọi luật lửa/khói. Điều kiện "không lớn lên" để không kìm đám cháy
  đang bùng (cháy lan toàn phòng cũng làm cả khung đổi sáng).
- Kiểm định (02/12): video DEV 48/50 cháy lên NGUY HIỂM, báo nhầm 1/35, **không video nào đổi kết quả**; bộ test độc lập 95/95 như 1.1.
  Video đèn LED cảnh sát hội đồng nêu: NGHI NGỜ → THEO DÕI (video này đã dùng để chọn cửa sổ 10 s, nên đây là kết quả trong mẫu).
- Giới hạn đã biết: N8 có thể lên cao vài giây đầu khi camera IR tự chỉnh sáng (đã thấy 0,84 trên 1 video cháy thật, kết quả không đổi);
  đèn chớp tỉ lệ sáng ~50 % làm "lớn lên" giả nên N8 không chặn.
- Tắt (quay về 1.1): `configs/tier2_hybrid.yaml` → xoá dòng `- {id: N8, ...}` trong `rules_noise`.

## Phiên bản 1.1 (20/10/2026) — Tier 3 nhận diện đồ vật "chế độ gộp"

- Tier 3 chạy **3 mô hình đồ vật** rồi gộp kết quả: YOLOE-26l (từ vựng mở, như 1.0) + 2 mô hình học thêm từ ảnh **mô phỏng 3D**
  (`weights/candidates/tier3_S_w0.25.pt`, `tier3_S3.pt`). Hai luật an toàn: vật "nguồn lửa hợp lệ" (nến, lư hương, bàn thờ…) chỉ
  nhận khi mô hình gốc cũng thấy; box mô hình gốc thấy không bị hạ điểm.
- Kiểm định trên 48 video nhóm: video cháy lên NGUY HIỂM 21/23 (1.0: 20/23), nhanh hơn ~1 s; video không cháy báo nhầm không
  tăng (02/09 LED báo nhầm sớm hơn 2,6 s). Nhận đúng đồ vật: F1 0,39 → 0,44.
- Đổi lại: Tier 3 chậm hơn (~40 ms → 230–870 ms/lần, chỉ chạy khi lập bản đồ đồ vật và mỗi giây khi có sự kiện); GPU thêm ~0,3 GB.
- Tắt (quay về 1.0): `configs/tier3_context.yaml` → `detector.ensemble.enabled: false`. `/health` có trường `tier3_gop`.
- Chi tiết: `Cuong/docs/32_nhan_dien_do_vat_nhieu_goc_2026-10-19.md`.
