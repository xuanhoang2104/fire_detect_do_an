# fire_detect_do_an — nhánh `Cuong` (bản sử dụng)

Nhánh này chứa **bản chạy được** của hệ thống báo cháy và khói từ camera trong nhà:

| Thư mục | Nội dung |
|---|---|
| `FIRE_SMOKE_DETECT/` | App FireWatch (web `http://localhost:8000`): kiểm thử video có thanh tua, giám sát camera RTSP, cảnh báo Telegram |
| `firesmoke_deploy/` | Gói phát hiện GSc-V8b, phiên bản `1.1+20261127-GScV8b` (Tier 0 MOG2 → Tier 1 YOLO → Tier 2 bám vết + luật mờ → Tier 3 ngữ cảnh đồ vật). Chỉ có code và cấu hình |

Code nghiên cứu (`pipeline_v2`), dữ liệu, kết quả thí nghiệm, báo cáo và trọng số **không nằm trên git**. Tất cả ở Google Drive của nhóm, thư mục `uploads/Cuong/` (mục lục: `uploads/Cuong/README.md`).

## Cài đặt (Windows, GPU NVIDIA)

1. Lấy code:
   ```bash
   git clone -b Cuong https://github.com/xuanhoang2104/fire_detect_do_an.git
   ```
2. Trọng số và video mẫu: chép thư mục `weights/` và `mau/` trong Drive `uploads/Cuong/firesmoke_deploy/` (gói giao máy chủ, cùng bản `1.1+20261127-GScV8b`) vào `firesmoke_deploy/` (khoảng 1,4 GB). Mã SHA-256 của từng file nằm trong `firesmoke_deploy/BUILD_INFO.json`.
3. Môi trường của gói (ở thư mục gốc repo):
   ```bash
   python -m venv .venv_firesmoke_v2
   .venv_firesmoke_v2\Scripts\pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu126
   .venv_firesmoke_v2\Scripts\pip install -r firesmoke_deploy/requirements.txt
   ```
   Card RTX 50xx thì dùng bản torch cu128.
4. Môi trường của app: làm theo mục cài đặt trong `FIRE_SMOKE_DETECT/README.md` (`.venv` trong `FIRE_SMOKE_DETECT`).
5. Chạy `1_CHAY_FIREWATCH.bat`. App tự khởi động máy chủ của gói ở cổng 8001; lần đầu nạp mô hình mất 15–60 giây.

Nếu để gói hoặc Python ở chỗ khác, tạo file `FIRE_SMOKE_DETECT/configs/app.local.yaml`. File này không được commit:

```yaml
decision:
  v2:
    python: "D:/duong_dan/python.exe"
    package_dir: "D:/duong_dan/firesmoke_deploy"
```

## Kiểm tra

```bash
cd firesmoke_deploy && ..\.venv_firesmoke_v2\Scripts\python tests/run_tests.py
cd FIRE_SMOKE_DETECT && .venv\Scripts\python -m pytest -q
```

Với video mẫu `mau/03_giay_chay_bep…` hệ thống phải báo **Nguy hiểm**; với `mau/02_nen_nhang_ban_tho…` phải **An toàn**.

## Cập nhật gói

Không sửa tay `firesmoke_deploy/`. Gói được sinh từ `pipeline_v2/scripts/deploy/build_deploy.py --tier1 GScV8b` (trên Drive). Sau khi build lại thì chép phần code vào đây và tải trọng số mới lên Drive.
