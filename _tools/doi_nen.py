"""Doi nen anh mo hinh: tach mo hinh (AI isnet-anime) -> khu vien nen cu -> ghep nen moi
-> bong do duoi chan -> hoa anh sang (light wrap + chinh mau nhe theo nen).

    python doi_nen.py <anh hoac thu muc> [--nen studio|neon|khoi|mo|toi|mau:#1a1a2e|<file anh nen>] [--mau #39d5ff]
                      [--bong 0.6] [--ra <thu muc>]
    --nen tat_ca : xuat thu tat ca kieu nen + 1 tam so sanh

Kieu nen:
  studio : phong chup toi, den roi sau lung mo hinh, san co do dam dan
  neon   : nen toi + san luoi phoi canh mau neon + duong chan troi phat sang (sci-fi / Gundam)
  khoi   : khoi mau troi trong toi (cinematic)
  mo     : giu nen cu nhung lam mo + toi (gia "xoa phong" may anh)
  toi    : den tuyen + vignette (hop mat sang / LED)
  mau:#xxxxxx : 1 mau tron
  duong dan anh: dung anh do lam nen (vd anh hangar, thanh pho) - bo vao thu muc "nen"
Trong code: replace(img, nen, mau, bong) -> PIL.Image
"""
import os, sys, argparse
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
import cv2
from PIL import Image, ImageOps

import chu_sau as CS

NEN_DIR = os.path.join(_GOC, r"nen")
KIEU = ["studio", "neon", "khoi", "mo", "toi", "phong_xanh", "phong_am"]


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def soft_alpha(img):
    """Alpha mem cho ghep (khong cat cung nhu khi dat chu)."""
    from rembg import remove
    if CS._sess is None:
        CS.cutout(img.resize((64, 64)))          # khoi tao phien AI
    m = np.asarray(remove(img, session=CS._sess, only_mask=True)).astype(np.float32) / 255
    return gon(m)


def gon(m):
    a = np.clip((m - 0.08) / 0.84, 0, 1)
    # bo dom nho le (nhieu) ben ngoai mo hinh
    n, lab, st, _ = cv2.connectedComponentsWithStats((a > 0.5).astype(np.uint8))
    if n > 2:
        keep = np.zeros(n, bool)
        big = st[1:, cv2.CC_STAT_AREA].max()
        keep[1:] = st[1:, cv2.CC_STAT_AREA] > big * 0.02
        solid = keep[lab]
        grow = cv2.dilate(solid.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
        a = a * grow
    return a


def decontaminate(rgb, a):
    """Uoc luong mau that cua mo hinh o mep (bo mau nen cu dinh vao toc, mep ao)."""
    h, w = a.shape
    s = 4
    small = cv2.resize(rgb, (w // s, h // s))
    hole = cv2.dilate((cv2.resize(a, (w // s, h // s)) > 0.05).astype(np.uint8), np.ones((5, 5), np.uint8))
    bg = cv2.inpaint(small, hole, 5, cv2.INPAINT_TELEA)
    bg = cv2.resize(cv2.GaussianBlur(bg, (0, 0), 2), (w, h)).astype(np.float32)
    I = rgb.astype(np.float32)
    aa = np.clip(a, 0.15, 1)[..., None]
    fg = (I - (1 - aa) * bg) / aa
    edge = ((a > 0.02) & (a < 0.98))[..., None]
    return np.where(edge, np.clip(fg, 0, 255), I), bg


# ------------------------------------------------------------------ cac kieu nen
def _grid(h, w):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return x / w, y / h


def bg_studio(h, w, col, box):
    X, Y = _grid(h, w)
    cx = (box[0] + box[2]) / 2 / w
    cy = (box[1] + box[3]) / 2 / h * 0.85
    floor = box[3] / h
    d = np.sqrt(((X - cx) / 0.55) ** 2 + ((Y - cy) / 0.6) ** 2)
    spot = np.exp(-d ** 2 * 1.6)
    base = np.array([16, 17, 20], np.float32)
    tint = 0.25 * col + 0.75 * np.array([150, 152, 158], np.float32)
    out = base + spot[..., None] * (tint - base) * 0.85
    fl = np.clip((Y - floor + 0.02) / 0.25, 0, 1)[..., None]          # san toi dan ve phia truoc
    out = out * (1 - fl * 0.55)
    return out


def bg_neon(h, w, col, box):
    X, Y = _grid(h, w)
    hz = min(0.9, box[3] / h - 0.12)                                    # chan troi hoi cao hon chan
    out = np.zeros((h, w, 3), np.float32) + np.array([6, 7, 14], np.float32)
    sky = np.exp(-((Y - hz) / 0.18) ** 2) * (Y < hz)
    out += sky[..., None] * col * 0.35
    # san luoi phoi canh
    fy = np.clip(Y - hz, 1e-4, None)
    depth = 0.08 / fy
    gx = (X - 0.5) * depth * 6
    lines = np.exp(-((gx - np.round(gx)) / (0.025 * depth + 0.01)) ** 2)
    zl = np.exp(-((depth * 3 - np.round(depth * 3)) / 0.05) ** 2)
    grid = np.maximum(lines, zl) * (Y > hz) * np.clip(1.2 - depth * 0.35, 0, 1)
    glow = cv2.GaussianBlur(grid.astype(np.float32), (0, 0), max(2, w / 300))
    out += (grid * 0.9 + glow * 1.4)[..., None] * col
    horizon = np.exp(-((Y - hz) / 0.004) ** 2) + 0.5 * np.exp(-((Y - hz) / 0.02) ** 2)
    out += horizon[..., None] * (col * 0.8 + 60)
    return out


def bg_khoi(h, w, col, box, seed=3):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    for k, sc in enumerate([3, 6, 12, 24, 48]):
        n = rng.random((max(2, h // (h // sc + 1)), max(2, w // (w // sc + 1)))).astype(np.float32)
        acc += cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC) / (1.7 ** k)
    acc = (acc - acc.min()) / (np.ptp(acc) + 1e-6)
    acc = cv2.GaussianBlur(acc, (0, 0), w / 120) ** 2.2
    X, Y = _grid(h, w)
    cx = (box[0] + box[2]) / 2 / w
    rim = np.exp(-(((X - cx) / 0.5) ** 2 + ((Y - 0.45) / 0.55) ** 2))
    out = np.array([8, 8, 11], np.float32) + (acc * (0.5 + 0.8 * rim))[..., None] * (col * 0.7 + 25)
    return out


def bg_mo(h, w, col, box, old_bg):
    b = cv2.GaussianBlur(old_bg, (0, 0), max(8, w / 60))
    return b * 0.55


def bg_toi(h, w, col, box):
    X, Y = _grid(h, w)
    cx = (box[0] + box[2]) / 2 / w
    d = np.sqrt(((X - cx) / 0.7) ** 2 + ((Y - 0.45) / 0.8) ** 2)
    return np.zeros((h, w, 3), np.float32) + (np.exp(-d ** 2 * 2) * 22)[..., None] + 3


def bg_phong(h, w, col, box, am=False, seed=7):
    """Phong toi co den bokeh (kieu video mau 7513): tuong xanh dam, den cam/xanh mo phia sau, san bong.
    am=True: ban am (vang cam) cho canh ket."""
    X, Y = _grid(h, w)
    floor = min(0.93, box[3] / h)                       # chan mo hinh = mep ban/san
    if am:
        top, mid, flo = np.array([38, 20, 10.]), np.array([120, 66, 28.]), np.array([30, 16, 8.])
        pal = [np.array([255, 190, 110.]), np.array([255, 150, 70.]), np.array([255, 230, 180.])]
    else:
        top, mid, flo = np.array([8, 22, 48.]), np.array([22, 70, 130.]), np.array([6, 12, 24.])
        pal = [np.array([255, 150, 60.]), np.array([60, 200, 255.]), np.array([255, 120, 40.])]
    t = np.clip(Y / max(floor, 1e-3), 0, 1)[..., None]
    wall = top + (mid - top) * t ** 1.6
    out = np.where((Y < floor)[..., None], wall, flo + (mid - flo) * 0.25 * np.exp(-(Y - floor) / 0.05)[..., None])
    # vet sang cheo tren tuong (nhu den chieu qua cua)
    streak = np.exp(-(((X * 0.8 + Y * 0.6) % 0.22 - 0.11) / 0.025) ** 2) * np.clip(1 - Y / floor, 0, 1) * 0.10
    out = out + streak[..., None] * (mid + 60)
    # den bokeh: chu yeu o tang ngang tam ban, mo manh
    rng = np.random.default_rng(seed)
    bok = np.zeros((h, w, 3), np.float32)
    for i in range(16):
        cx = rng.uniform(0.02, 0.98) * w
        cy = (floor - rng.uniform(0.04, 0.30)) * h
        r = rng.uniform(0.018, 0.045) * w
        c = pal[i % len(pal)] * rng.uniform(0.6, 1.0)
        d = np.sqrt((X * w - cx) ** 2 + (Y * h - cy) ** 2) / r
        bok += (np.clip(1.15 - d, 0, 1) ** 0.7)[..., None] * c
    bok = cv2.GaussianBlur(bok, (0, 0), max(2, w / 300))
    out = out + bok * 0.9
    # phan chieu mo cua den xuong san
    refl = cv2.GaussianBlur(np.flip(bok, 0), (0, 0), w / 60)
    shift = int((2 * floor - 1) * h)
    refl = np.roll(refl, shift, axis=0) * (Y > floor)[..., None] * 0.35
    return out + refl


def bg_image(h, w, path, z=0., dx=0., dy=0., lat=False):
    """z 0..1 = phong 1..2.5 lan; dx, dy -1..1 = doi cho trong phan thua"""
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if lat: im = ImageOps.mirror(im)
    s = max(w / im.width, h / im.height) * (1 + 1.5 * z)
    im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
    x0, y0 = int((im.width - w) * (1 - dx) / 2), int((im.height - h) * (1 - dy) / 2)
    return np.asarray(im.crop((x0, y0, x0 + w, y0 + h))).astype(np.float32)


# ------------------------------------------------------------------ ghep
def contact_shadow(a, box, strength):
    """Bong mem duoi chan: lay phan day mo hinh, ep det, lam mo."""
    h, w = a.shape
    x0, y0, x1, y1 = box
    hh = y1 - y0
    band = np.zeros_like(a)
    top = int(y1 - hh * 0.08)
    band[top:y1 + 1] = a[top:y1 + 1]
    sq = cv2.resize(band[top:y1 + 1], (w, max(2, int((y1 - top) * 0.6))))
    sh = np.zeros_like(a)
    yy = min(h - sq.shape[0], int(y1 - sq.shape[0] * 0.5))
    sh[yy:yy + sq.shape[0]] = sq
    sh = cv2.GaussianBlur(sh, (0, 0), max(4, (x1 - x0) / 25)) * 1.6
    soft = cv2.GaussianBlur(a, (0, 0), max(6, (x1 - x0) / 12))
    soft = np.roll(soft, int(hh * 0.02), axis=0) * 0.35          # bong do mo sau lung
    return np.clip(sh + soft, 0, 1) * strength


def replace(img, nen="studio", mau="tu_dong", bong=0.6, alpha=None, light_wrap=0.35, hoa_mau=0.15, them=None):
    import chinh_them as CT
    them = CT.sach(them); mau = them.get("mau", mau); bong = them.get("bong", bong)
    img = img.convert("RGB")
    rgb = np.asarray(img)
    h, w = rgb.shape[:2]
    a = soft_alpha(img) if alpha is None else alpha
    ys, xs = np.nonzero(a > 0.5)
    box = (xs.min(), ys.min(), xs.max(), ys.max()) if len(ys) else (0, 0, w, h)
    col = np.array(CS.auto_color(img, (a > 0.5).astype(np.float32)) if mau in (None, "tu_dong") else hexrgb(mau),
                   np.float32)
    fg, old_bg = decontaminate(rgb, a)
    if nen == "studio":
        B = bg_studio(h, w, col, box)
    elif nen == "neon":
        B = bg_neon(h, w, col, box)
    elif nen == "khoi":
        B = bg_khoi(h, w, col, box)
    elif nen == "mo":
        B = bg_mo(h, w, col, box, old_bg)
    elif nen == "toi":
        B = bg_toi(h, w, col, box)
    elif nen in ("phong_xanh", "phong_am"):
        B = bg_phong(h, w, col, box, am=(nen == "phong_am"))
    elif nen.startswith("mau:"):
        B = np.zeros((h, w, 3), np.float32) + hexrgb(them.get("mau", nen[4:]))
    else:
        p = nen if os.path.isfile(nen) else os.path.join(NEN_DIR, nen)
        B = bg_image(h, w, p, them.get("nz", 0), them.get("nx", 0), them.get("ny", 0), them.get("lat", 0) > .5)
        hoa_mau = them.get("khop", hoa_mau)
    B = CT.nen(np.clip(B, 0, 255), them)
    if bong and nen not in ("mo",):
        B = B * (1 - contact_shadow(a, box, bong))[..., None]
    # hoa mau: dua do sang/sac mo hinh nhe ve phia nen
    if hoa_mau:
        A3 = a[..., None]
        m_fg = (fg * A3).sum((0, 1)) / (A3.sum() + 1)
        m_bg = B.mean((0, 1))
        fg = fg + (m_bg - m_fg) * hoa_mau * 0.5
        fg = fg * (1 - hoa_mau * 0.3) + fg * (B.mean() / max(fg.mean(), 1)) * hoa_mau * 0.3
    # light wrap: anh sang nen tran nhe vao mep mo hinh
    if light_wrap:
        blurB = cv2.GaussianBlur(B, (0, 0), max(6, w / 120))
        inner = a - cv2.erode(a, np.ones((max(3, w // 150),) * 2, np.uint8))
        inner = cv2.GaussianBlur(inner, (0, 0), max(2, w / 400))[..., None]
        fg = fg + (blurB - fg) * inner * light_wrap * (blurB.mean() / 255 + 0.3)
    A = a[..., None]
    out = fg * A + B * (1 - A)
    return Image.fromarray(np.clip(CT.ca_anh(out, them), 0, 255).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vao")
    ap.add_argument("--nen", default="studio")
    ap.add_argument("--mau", default="tu_dong")
    ap.add_argument("--bong", type=float, default=0.6)
    ap.add_argument("--ra", default=None)
    ap.add_argument("--vung_file", default="")
    ap.add_argument("--them", default="", help="json cac thanh chinh them, xem chinh_them.py")
    a = ap.parse_args()
    files = [a.vao] if os.path.isfile(a.vao) else [os.path.join(a.vao, f) for f in sorted(os.listdir(a.vao))
                                                     if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
    out_dir = a.ra or os.path.join(os.path.join(_GOC, r"ket qua"), "doi nen")
    os.makedirs(out_dir, exist_ok=True)
    import tu_dong
    a.nen = tu_dong.anh_nen(a.nen) or a.nen
    for f in files:
        img = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        import mat_na_chu                       # kho mat na chung (BiRefNet, giu duoc sung, phu kien)
        alpha = np.asarray(mat_na_chu.chung(f, img.size), np.float32) / 255
        if a.vung_file:
            import json, xem_cc
            alpha = xem_cc.sua_mat_na(alpha, json.load(open(a.vung_file, encoding="utf-8")))[0]
        alpha = gon(alpha)
        kinds = KIEU if a.nen == "tat_ca" else [a.nen]
        outs = []
        for k in kinds:
            res = replace(img, k, a.mau, a.bong, alpha=alpha, them=a.them)
            tag = k if not os.path.isfile(k) else os.path.splitext(os.path.basename(k))[0]
            dst = os.path.join(out_dir, os.path.splitext(os.path.basename(f))[0][:40] + f"_NEN_{tag.replace(':', '')}.jpg")
            res.save(dst, quality=95)
            outs.append(res)
            print("Xong:", dst, flush=True)
        if len(outs) > 1:
            th = [o.resize((int(560 * o.width / o.height), 560)) for o in [img] + outs]
            sheet = Image.new("RGB", (sum(t.width for t in th), 560))
            x = 0
            for t in th:
                sheet.paste(t, (x, 0)); x += t.width
            sheet.save(os.path.join(out_dir, os.path.splitext(os.path.basename(f))[0][:40] + "_SO_SANH_NEN.jpg"), quality=90)


if __name__ == "__main__":
    main()
