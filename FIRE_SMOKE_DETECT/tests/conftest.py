# Manual demo scripts named test_*.py: they run at import time (no test functions), so
# pytest collection blocks forever -- one loops on the webcam, the other waits in cv2.waitKey(0).
collect_ignore = [
    "test_gate_edgegate.py",
    "test_edge_gate_color_mask.py",
]
