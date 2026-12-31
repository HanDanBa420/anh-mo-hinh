"""Do mat nhan vat anime / figure (lbpcascade_animeface, OpenCV) -> tam mat theo ti le 0..1.
    find(path) -> (cx, cy, rong_mat) hoac None ; co cache trong _work/face_cache.json
"""
import os, json
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CASCADE = os.path.join(__import__("noi_luu").MODELS, "lbpcascade_animeface.xml")
CACHE = os.path.join(os.path.dirname(HERE), "_work", "face_cache.json")
_det = None


def _load_cache():
    try:
        return json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        return {}


def _raw(g, mn):
    return _det.detectMultiScale(g, scaleFactor=1.04, minNeighbors=mn, minSize=(36, 36))


def detect(img_bgr, angles=(0, -18, 18, -32, 32, -45, 45)):
    """Tra ve list (cx, cy, w) pixel (tam mat), lon nhat truoc. Thu ca anh xoay de bat mat nghieng."""
    global _det
    if _det is None:
        _det = cv2.CascadeClassifier(CASCADE)
    h, w = img_bgr.shape[:2]
    s = 1000 / max(h, w)
    small = cv2.resize(img_bgr, (int(w * s), int(h * s)))
    g0 = cv2.equalizeHist(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
    sh, sw = g0.shape
    found = []
    for mn in (4, 3):
        for a in angles:
            M = cv2.getRotationMatrix2D((sw / 2, sh / 2), a, 1.0)
            g = cv2.warpAffine(g0, M, (sw, sh), borderMode=cv2.BORDER_REPLICATE) if a else g0
            Minv = cv2.invertAffineTransform(M)
            for (x, y, fw, fh) in _raw(g, mn):
                cx, cy = x + fw / 2, y + fh * 0.55
                ox, oy = Minv @ np.array([cx, cy, 1.0])
                found.append((ox / s, oy / s, fw / s, abs(a)))
        if found:
            break
    # gop cac lan tim trung nhau, uu tien mat lon va goc xoay nho
    found.sort(key=lambda f: (-f[2], f[3]))
    out = []
    for f in found:
        if all(np.hypot(f[0] - o[0], f[1] - o[1]) > 0.5 * o[2] for o in out):
            out.append(f)
    # loai nham: giua mat phai sang + co sac da (khong phai sung, vay toi)
    good = []
    for (cx, cy, fw, _) in out:
        r = max(3, int(fw * 0.18))
        x0, y0 = int(cx - r), int(cy - r)
        patch = img_bgr[max(0, y0):y0 + 2 * r, max(0, x0):x0 + 2 * r].reshape(-1, 3).astype(np.float32)
        if len(patch) == 0:
            continue
        b, g, rr = np.median(patch, 0)
        if rr > 120 and rr >= b - 10 and (rr + g + b) / 3 > 105:
            good.append((cx, cy, fw))
    return good


def head_from_mask(img_bgr):
    """Du phong khi khong do duoc mat: tach mo hinh (rembg) -> lay vung dau o dinh mo hinh."""
    try:
        import chu_sau as CS
        from PIL import Image
        m = CS.cutout(Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)))
    except Exception:
        return None
    h, w = m.shape
    ys, xs = np.nonzero(m > 0.5)
    if len(ys) < 100:
        return None
    top, bot = ys.min(), ys.max()
    hh = bot - top
    band = (ys > top + hh * 0.05) & (ys < top + hh * 0.14)    # duoi tai meo / dinh toc
    cx = np.median(xs[band]) if band.any() else np.median(xs)
    cy = top + hh * 0.11
    return (cx / w, cy / h, hh * 0.1 / w)


def find(path):
    key = f"v3|{path}|{os.path.getmtime(path)}|{os.path.getsize(path)}"
    cache = _load_cache()
    if key in cache:
        v = cache[key]
        return tuple(v) if v else None
    img = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    h, w = img.shape[:2]
    faces = detect(img)
    res = None
    if faces:
        cx, cy, fw = faces[0]
        res = (cx / w, cy / h, fw / w)
    else:
        res = head_from_mask(img)
    cache[key] = list(res) if res else None
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), indent=0)
    return res
