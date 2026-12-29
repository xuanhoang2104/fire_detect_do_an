# Anh may chu bao chay. Can GPU NVIDIA + NVIDIA Container Toolkit tren may chu:
#   docker build -t firesmoke:1.0 .
#   docker run -d --gpus all -p 8000:8000 -v $(pwd)/data:/app/data -v $(pwd)/configs/khai_bao:/app/configs/khai_bao \
#              --name firesmoke firesmoke:1.0
# Khong co GPU: bo --gpus all va dat tier3.enabled: false trong config.yaml (CPU qua cham cho YOLOE-26l + CLIP).
FROM pytorch/pytorch:2.8.0-cuda12.6-cudnn9-runtime

ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 \
    YOLO_AUTOINSTALL=false YOLO_OFFLINE=true YOLO_CONFIG_DIR=/tmp/Ultralytics
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"
# 1 worker: trang thai camera / job nam trong bo nho tien trinh, mo hinh nap 1 lan
CMD ["uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
