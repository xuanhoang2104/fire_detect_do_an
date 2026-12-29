"""Ve anh SACH + luoi toa do (50 px, so moi 100 px) de Claude khoanh do vat lam nhan chuan. Anh 1920 -> 2 nua (chong 120 px)."""
import glob, os, sys
import cv2
d = sys.argv[1]
os.makedirs(f"{d}/grid", exist_ok=True)
for p in sorted(glob.glob(f"{d}/frames/*.jpg")):
    f = cv2.imread(p); H, W = f.shape[:2]; k = 2 if W < 1000 else 1
    g = cv2.resize(f, (W * k, H * k))
    for x in range(0, W, 50):
        cv2.line(g, (x * k, 0), (x * k, H * k), (0, 255, 255) if x % 100 == 0 else (0, 140, 140), 1)
        if x % 100 == 0:
            for yy in range(0, H, 200):
                cv2.putText(g, str(x), (x * k + 2, yy * k + 12), 0, 0.4, (0, 255, 255), 1)
    for y in range(0, H, 50):
        cv2.line(g, (0, y * k), (W * k, y * k), (0, 255, 255) if y % 100 == 0 else (0, 140, 140), 1)
        if y % 100 == 0:
            for xx in range(0, W, 300):
                cv2.putText(g, str(y), (xx * k + 2, y * k - 3), 0, 0.4, (255, 255, 0), 1)
    n = os.path.basename(p)[:-4]
    if W * k <= 1100:
        cv2.imwrite(f"{d}/grid/{n}_0.jpg", g, [cv2.IMWRITE_JPEG_QUALITY, 90])
    else:
        h = W * k // 2
        cv2.imwrite(f"{d}/grid/{n}_0.jpg", g[:, :h + 120], [cv2.IMWRITE_JPEG_QUALITY, 90])
        cv2.imwrite(f"{d}/grid/{n}_1.jpg", g[:, h - 120:], [cv2.IMWRITE_JPEG_QUALITY, 90])
print(len(glob.glob(f"{d}/grid/*.jpg")))
