import cv2
from firesmoke.config import load_config
from firesmoke.edge_gate.gate import EdgeGate

cfg = load_config("cascade")  # doc theo duong dan tuyet doi, chay tu thu muc nao cung dung
gate = EdgeGate(cfg, fps=10.0)

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
while True:
    ret, frame = cap.read()
    if not ret:
        break
    result = gate.process(frame)
    print(result)
