# FA26AI73 – Source code

Early Fire and Smoke Warning for Homes Using Ordinary IP Cameras and a Multi-Tier On-Premise AI Pipeline.
Final system: GSc-V8b, detection package version `{VERSION}`.

## Contents

| Folder | Content |
|---|---|
| `fire_detect_do_an/` | Usage version: repository `xuanhoang2104/fire_detect_do_an`, branch `Cuong`, commit `{COMMIT}` |
| `fire_detect_do_an/FIRE_SMOKE_DETECT/` | FireWatch web application: video testing with a seek bar, RTSP camera monitoring, Telegram alerts |
| `fire_detect_do_an/firesmoke_deploy/` | Detection package: Tier 0 MOG2 gate → Tier 1 YOLO detector → Tier 2 tracking and fuzzy rules → Tier 3 object context. Code, configuration, FastAPI server, Dockerfile and tests |
| `pipeline_v2/` | Research code (package `pv2`): data preparation, training, evaluation, Tier 0–3 modules, scripts and tests. `scripts/deploy/build_deploy.py` builds `firesmoke_deploy` |

Not in this archive:

- Datasets: see `FA26AI73_Datasets.md`.
- Model weights and the two sample videos: `FA26AI73_Weights_Samples.zip`. It holds the detection package weights and the app's own checkpoints (`.pt`, `.onnx`).
- Experiment outputs and logs.
- From the app repository copy: `FIRE_SMOKE_DETECT/F(C)/` (old checkpoints the app does not use) and the review files, which are in *Progress reports*.

## Run the detection package

Tested on Windows 11, NVIDIA RTX 3060 12 GB, Python 3.12, PyTorch 2.8.0 + CUDA 12.6, Ultralytics 8.4.

1. Unzip `FA26AI73_Weights_Samples.zip` into `fire_detect_do_an/`. This creates `firesmoke_deploy/weights/` and `firesmoke_deploy/mau/` and puts the app checkpoints back under `FIRE_SMOKE_DETECT/`. The SHA-256 of every package file is in `firesmoke_deploy/BUILD_INFO.json`.
2. Install and test:
   ```bash
   cd fire_detect_do_an/firesmoke_deploy
   pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu126
   pip install -r requirements.txt
   python tests/run_tests.py
   python run_video.py mau/03_giay_chay_bep__ky_vong_NGUY_HIEM.mp4 mau/02_nen_nhang_ban_tho__ky_vong_KHONG_NGUY_HIEM.mp4 --out ket_qua
   ```
   The first video must end in **Danger** (`NGUY_HIEM`), the second must stay **Safe**. Docker instructions are in `firesmoke_deploy/README.md`.

## Run the FireWatch application

Follow steps 3–5 of `fire_detect_do_an/README.md`:

1. Create the package environment `.venv_firesmoke_v2` at the repository root.
2. Create the app environment `.venv` as described in `FIRE_SMOKE_DETECT/README.md`.
3. Run `1_CHAY_FIREWATCH.bat` and open `http://localhost:8000`.

The app starts the package server on port 8001 by itself.

## Research pipeline

```bash
cd pipeline_v2
python scripts/run_tests.py
python scripts/tier2/31_run_hybrid.py --root <video folder> --out <output folder> --context --ctx-cfg configs/tier3_context.yaml
```

The training and evaluation scripts expect the data under `../firesmoke_data`, which is not included.
