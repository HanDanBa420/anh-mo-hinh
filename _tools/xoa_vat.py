"""XOA VAT THE (LaMa ONNX) - xoa do vat roi mat, AI ve lai nen phia sau.

Cach dung:
  python xoa_vat.py <anh> --vung x0,y0,x1,y1 [--vung ...]     # toa do 0..1 (ti le anh), co the nhieu vung
  python xoa_vat.py <anh> --mask <anh_mask.png>                 # mask tu ve: trang = xoa, den = giu
  them --khong_bao_ve  de cho phep xoa ca phan dinh vao mo hinh (mac dinh: giu nguyen mo hinh, tach bang rembg)
Ket qua: ket qua/xoa vat/<ten>_sach.jpg  (+ _so_sanh.jpg truoc/sau)
"""
import os, sys, argparse
import numpy as np
import cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "_tools", "models", "lama_fp32.onnx")
_sess = None


def session():
    global _sess
    if _sess is None:
        import onnxruntime as ort
        _sess = ort.InferenceSession(MODEL, providers=["CPUExecutionProvider"])
    return _sess


def lama_512(img, mask):
    """img RGB uint8 512x512, mask uint8 512x512 (255 = xoa) -> RGB uint8."""
    x = img.astype(np.float32).transpose(2, 0, 1)[None] / 255.0
    m = (mask > 127).astype(np.float32)[None, None]
    out = session().run(None, {"image": x, "mask": m})[0][0].transpose(1, 2, 0)
    if out.max() <= 1.5:
        out = out * 255.0
    return np.clip(out, 0, 255).astype(np.uint8)


def inpaint(img, mask, pad=0.6):
    """Xu ly tung cum vung xoa: cat khung vuong quanh cum (rong hon de AI thay nen), dua ve 512, ve lai, dan lai mem."""
    out = img.copy()
    H, W = mask.shape
    n, lab, stats, _ = cv2.connectedComponentsWithStats((mask > 127).astype(np.uint8), 8)
    # gop cac cum gan nhau thanh 1 lan xu ly
    boxes = [list(stats[i, :4]) for i in range(1, n) if stats[i, 4] > 20]
    merged = []
    for b in sorted(boxes, key=lambda b: b[2] * b[3], reverse=True):
        x, y, w, h = b
        for mb in merged:
            if x < mb[0] + mb[2] + 40 and mb[0] < x + w + 40 and y < mb[1] + mb[3] + 40 and mb[1] < y + h + 40:
                x2, y2 = max(x + w, mb[0] + mb[2]), max(y + h, mb[1] + mb[3])
                mb[0], mb[1] = min(x, mb[0]), min(y, mb[1]); mb[2], mb[3] = x2 - mb[0], y2 - mb[1]
                break
        else:
            merged.append([x, y, w, h])
    for x, y, w, h in merged:
        side = int(max(w, h) * (1 + 2 * pad))
        side = max(side, 256)
        side = min(side, max(W, H))
        cx, cy = x + w / 2, y + h / 2
        x0 = int(np.clip(cx - side / 2, 0, max(0, W - side))); y0 = int(np.clip(cy - side / 2, 0, max(0, H - side)))
        x1, y1 = min(W, x0 + side), min(H, y0 + side)
        crop, mcrop = out[y0:y1, x0:x1], mask[y0:y1, x0:x1]
        ch, cw = crop.shape[:2]
        r = lama_512(cv2.resize(crop, (512, 512), interpolation=cv2.INTER_AREA),
                     cv2.resize(mcrop, (512, 512), interpolation=cv2.INTER_NEAREST))
        r = cv2.resize(r, (cw, ch), interpolation=cv2.INTER_CUBIC)
        a = cv2.GaussianBlur((mcrop > 127).astype(np.float32), (0, 0), max(1.5, side / 400))[..., None]
        a = np.clip(a * 1.6, 0, 1)
        out[y0:y1, x0:x1] = (crop * (1 - a) + r * a).astype(np.uint8)
    return out


def subject_mask(img):
    from rembg import remove, new_session
    a = np.asarray(remove(Image.fromarray(img), session=new_session("isnet-anime"), only_mask=True))
    return (a > 128).astype(np.uint8) * 255


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("anh")
    ap.add_argument("--vung", action="append", default=[])
    ap.add_argument("--mask")
    ap.add_argument("--khong_bao_ve", action="store_true")
    ap.add_argument("--ra")
    a = ap.parse_args()
    img = np.asarray(Image.open(a.anh).convert("RGB"))
    H, W = img.shape[:2]
    mask = np.zeros((H, W), np.uint8)
    for v in a.vung:
        x0, y0, x1, y1 = [float(t) for t in v.split(",")]
        mask[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)] = 255
    if a.mask:
        m = np.asarray(Image.open(a.mask).convert("L").resize((W, H)))
        mask = np.maximum(mask, (m > 127).astype(np.uint8) * 255)
    if not mask.any():
        sys.exit("Chua co vung can xoa (--vung hoac --mask)")
    if not a.khong_bao_ve:
        subj = cv2.dilate(subject_mask(img), np.ones((5, 5), np.uint8))
        mask[subj > 0] = 0
    mask = cv2.dilate(mask, np.ones((9, 9), np.uint8))
    res = inpaint(img, mask)
    base = os.path.splitext(os.path.basename(a.anh))[0][:40]
    od = os.path.join(ROOT, "ket qua", "xoa vat"); os.makedirs(od, exist_ok=True)
    out = a.ra or os.path.join(od, base + "_sach.jpg")
    Image.fromarray(res).save(out, quality=95)
    vis = img.copy(); vis[mask > 0] = (vis[mask > 0] * 0.4 + np.array([255, 0, 0]) * 0.6).astype(np.uint8)
    s = 900 / H
    cmp = np.hstack([cv2.resize(x, (int(W * s), 900)) for x in (img, vis, res)])
    Image.fromarray(cmp).save(os.path.join(od, base + "_so_sanh.jpg"), quality=88)
    print(out)


if __name__ == "__main__":
    main()
