import cv2
import yaml

from src.firesmoke.edge_gate.color_mask import (
    fire_mask_ycbcr,
    smoke_mask_hsv,
    mask_area_ratio
)

with open(
    r"D:\fpt\do an\FIRE_SMOKE_DETECT\configs\cascade.yaml",
    encoding="utf-8"
) as f:
    cfg = yaml.safe_load(f)

# Lấy đúng cấu hình từ cascade.yaml
fire_cfg = cfg["tier0_edge_gate"]["color_mask"]["fire"]
smoke_cfg = cfg["tier0_edge_gate"]["color_mask"]["smoke"]

frame = cv2.imread(
    r"D:\fpt\do an\FIRE_SMOKE_DETECT\DATA\processed\final\valid\images\home_fire__val_5.jpg"
)

if frame is None:
    raise FileNotFoundError("Không đọc được ảnh!")

fire_mask = fire_mask_ycbcr(frame, **fire_cfg)
smoke_mask = smoke_mask_hsv(frame, **smoke_cfg)

print("fire ratio:", mask_area_ratio(fire_mask))
print("smoke ratio:", mask_area_ratio(smoke_mask))

cv2.imshow("goc", frame)
cv2.imshow("mask lua", fire_mask)
cv2.imshow("mask khoi", smoke_mask)

cv2.waitKey(0)
cv2.destroyAllWindows()