"""Tim khung mo hinh (chu the) trong anh khi may do mat khong tim ra mat (robot, Gundam...).
find(path) -> {"cx", "cy", "bbox": [x0, y0, x1, y1], "dien_tich"} (toa do 0..1) hoac None.
cx, cy = diem zoom: phan dau cua mo hinh (dai tren cung cua mat na), khong phai giua anh.
Dung rembg + isnet-anime o 384 px (~0.7 giay/anh), cache o _work/chu_the_cache.json.
Thieu rembg/onnxruntime thi tra None (bo dung lai vi tri mac dinh).
"""
import os, json

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(HERE), "_work", "chu_the_cache.json")
_ss = None
_cache = None


def _load():
    global _cache
    if _cache is None:
        try:
            _cache = json.load(open(CACHE, encoding="utf-8"))
        except Exception:
            _cache = {}
    return _cache


def _save():
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(_cache, open(CACHE, "w", encoding="utf-8"))
    except Exception:
        pass


_ss2 = None


def _mat_na(im):
    """isnet-anime (nhanh); khong ra gi (nen toi, robot) thi thu birefnet-general (cham hon, chac hon)."""
    global _ss, _ss2
    import numpy as np
    from rembg import new_session, remove
    if _ss is None:
        _ss = new_session("isnet-anime")
    b = np.asarray(remove(im, session=_ss, only_mask=True), np.float32) > 127
    if b.mean() >= 0.03:
        return b
    if _ss2 is None:
        _ss2 = new_session("birefnet-general")
    b = np.asarray(remove(im, session=_ss2, only_mask=True), np.float32) > 127
    return b if b.mean() >= 0.03 else None


def tinh(path):
    import numpy as np
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((384, 384))
    b = _mat_na(im)
    if b is None:
        return None
    h, w = b.shape
    ys, xs = np.nonzero(b)
    # bo nhieu: lay phan vi 1..99 thay vi min/max
    x0, x1 = np.percentile(xs, [1, 99])
    y0, y1 = np.percentile(ys, [0.5, 99.5])
    hh = max(1.0, y1 - y0)
    # dai dau: 18% tren cung cua mo hinh; tam ngang = trong tam diem anh trong dai do
    band = b[int(y0): int(y0 + 0.18 * hh) + 1]
    bx = np.nonzero(band)[1]
    cx = float(bx.mean()) if len(bx) else float(xs.mean())
    cy = float(y0 + 0.09 * hh)
    return {"cx": round(cx / w, 3), "cy": round(cy / h, 3),
            "bbox": [round(x0 / w, 3), round(y0 / h, 3), round(x1 / w, 3), round(y1 / h, 3)],
            "dien_tich": round(float(b.mean()), 3)}


def find(path):
    key = "v2|%s|%d|%d" % (os.path.abspath(path), os.path.getmtime(path), os.path.getsize(path))
    c = _load()
    if key in c:
        return c[key]
    try:
        r = tinh(path)
    except ImportError:
        return None                      # thieu rembg: khong cache, lan sau cai roi se tinh
    except Exception:
        r = None
    c[key] = r
    _save()
    return r


def diem_zoom(path):
    """Diem zoom cho anh: (cx, cy, kieu) kieu = "mat" | "ct" (dau mo hinh theo khung) ; None neu khong tim duoc.
    May do mat hay nhan nham vai/nguc robot thanh mat -> chi tin mat khi no nam gan dau mo hinh
    (cach diem dau <= 0.10, hoac nam trong 15% tren cung cua khung, cach <= 0.2 va mat du to)."""
    import math
    try:
        import face
        x = face.find(path)
        x = x if x and x[1] < 0.65 else None
    except Exception:
        x = None
    c = find(path)
    if x and c:
        try:
            from PIL import Image
            with Image.open(path) as im:
                ar = im.width / im.height
        except Exception:
            ar = 0.75
        b = c["bbox"]
        d = math.hypot((x[0] - c["cx"]) * ar, x[1] - c["cy"])
        band = (x[1] - b[1]) / max(0.01, b[3] - b[1])
        fw = float(x[2]) if len(x) > 2 and x[2] else 0.0
        if d <= 0.10 or (0 <= band <= 0.15 and d <= 0.2 and fw >= 0.06):   # mat nam tren dau mo hinh, khong lo lung ngoai khung
            return (round(float(x[0]), 3), round(float(x[1]), 3), "mat")
        return (c["cx"], c["cy"], "ct")
    if x:
        return (round(float(x[0]), 3), round(float(x[1]), 3), "mat")
    if c:
        return (c["cx"], c["cy"], "ct")
    return None


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, find(p))
