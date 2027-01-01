"""THU VIEN CHUYEN CANH
Moi kieu la ham f(A, B, p) -> khung hinh, voi:
  A = khung cuoi cua canh cu, B = khung dau cua canh moi (numpy uint8 HxWx3, cung kich thuoc)
  p = tien do 0..1 (0 = toan A, 1 = toan B)
LIB[ten] = (ham, do_dai_goi_y_giay, nhom, mo_ta)
Nhom: "manh" (nhanh, giat, hop nhac soi dong) / "nhe" (mem, hop nhac cham).
PRESETS: "manh", "nhe", "tat_ca" + the loai: "chill", "dien_anh", "phonk", "cong_nghe", "co_dien", "anime"."""
import math
import os
import numpy as np
import cv2

_cache = {}


# ================= tien ich =================
def ease(p):
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_in(p):
    return p ** 3


def ease_out(p):
    return 1 - (1 - p) ** 3


def bump(p):
    """0 o hai dau, 1 o giua."""
    return math.sin(math.pi * min(max(p, 0), 1))


def size(img):
    return img.shape[1], img.shape[0]


def affine(img, angle=0.0, scale=1.0, dx=0.0, dy=0.0, border=cv2.BORDER_REFLECT):
    w, h = size(img)
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
    M[0, 2] += dx
    M[1, 2] += dy
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=border)


def scale_xy(img, sx, sy, border=cv2.BORDER_REFLECT):
    w, h = size(img)
    M = np.float32([[sx, 0, (1 - sx) * w / 2], [0, sy, (1 - sy) * h / 2]])
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=border)


def mblur(img, kx=0, ky=0):
    kx, ky = int(kx), int(ky)
    if kx < 3 and ky < 3:
        return img
    return cv2.blur(img, (max(kx, 1), max(ky, 1)))


def mix(A, B, t):
    t = float(min(max(t, 0), 1))
    if t <= 0:
        return A
    if t >= 1:
        return B
    return cv2.addWeighted(A, 1 - t, B, t, 0)


def avg(frames):
    acc = np.zeros(frames[0].shape, np.float32)
    for f in frames:
        acc += f
    return (acc / len(frames)).astype(np.uint8)


def grid(w, h):
    k = ("grid", w, h)
    if k not in _cache:
        _cache[k] = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return _cache[k]


def blend_mask(A, B, m):
    m = m[..., None].astype(np.float32)
    return (A.astype(np.float32) * (1 - m) + B.astype(np.float32) * m).astype(np.uint8)


# ================= TRUOT =================
def slide(A, B, p, d, blur=90):
    """d: 'trai' (B vao tu phai), 'phai', 'len' (B vao tu duoi), 'xuong'."""
    w, h = size(A)
    e = ease(p)
    if d in ("trai", "phai"):
        strip = np.concatenate([A, B] if d == "trai" else [B, A], axis=1)
        s = int(e * w) if d == "trai" else w - int(e * w)
        return mblur(strip[:, s:s + w], kx=1 + bump(p) * blur)
    strip = np.concatenate([A, B] if d == "len" else [B, A], axis=0)
    s = int(e * h) if d == "len" else h - int(e * h)
    return mblur(strip[s:s + h], ky=1 + bump(p) * blur * 1.3)


def whip(A, B, p, d):
    """Lia nhanh (whip pan): truot rat nhanh + nhoe manh + sang nhe."""
    out = slide(A, B, p, d, blur=260)
    return cv2.convertScaleAbs(out, alpha=1 + 0.15 * bump(p), beta=10 * bump(p))


# ================= XOAY =================
def rotate(A, B, p, sign=1, amax=70, zoom=0.35, n=11):
    src, q = (A, p * 2) if p < 0.5 else (B, (p - 0.5) * 2)
    if p < 0.5:
        ang, sc = sign * amax * q ** 2, 1 + zoom * q ** 2
    else:
        ang, sc = -sign * amax * (1 - q) ** 2, 1 + zoom * (1 - q) ** 2
    spread = sign * (amax / 5) * bump(p)
    return avg([affine(src, ang + spread * (i / (n - 1) - 0.5), sc) for i in range(n)])


def spin360(A, B, p):
    return rotate(A, B, p, 1, amax=180, zoom=0.55, n=15)


def zoom_rotate(A, B, p, sign=1):
    if p < 0.5:
        q = p * 2
        src, sc, ang = A, 1 + 0.7 * q ** 2, sign * 25 * q ** 2
    else:
        q = (p - 0.5) * 2
        src, sc, ang = B, 1 + 0.7 * (1 - q) ** 2, -sign * 25 * (1 - q) ** 2
    spread = 0.1 * bump(p)
    return avg([affine(src, ang * (1 + i * 0.05), sc * (1 + spread * i / 8)) for i in range(8)])


# ================= ZOOM =================
def zoom_in(A, B, p):
    if p < 0.5:
        q = p * 2
        src, sc = A, 1 + 0.6 * q ** 2
    else:
        q = (p - 0.5) * 2
        src, sc = B, 1 + 0.6 * (1 - q) ** 2
    spread = 0.12 * bump(p)
    return avg([affine(src, 0, sc * (1 + spread * i / 8)) for i in range(8)])


def zoom_out(A, B, p):
    """A thu nho (vien phan chieu guong), B tu nho phong ra."""
    if p < 0.5:
        q = p * 2
        src, sc = A, 1 - 0.45 * ease_in(q)
    else:
        q = (p - 0.5) * 2
        src, sc = B, 0.55 + 0.45 * ease_out(q)
    spread = 0.08 * bump(p)
    return avg([affine(src, 0, sc * (1 - spread * i / 6)) for i in range(6)])


def bounce(A, B, p):
    """Dap (punch): A phong nhe, cat; B bat ra to roi nay ve + chop sang."""
    if p < 0.5:
        return affine(A, 0, 1 + 0.08 * ease_in(p * 2))
    q = (p - 0.5) * 2
    sc = 1 + 0.28 * math.exp(-5 * q) * math.cos(10 * q)
    out = affine(B, 0, max(sc, 0.9))
    return cv2.convertScaleAbs(out, alpha=1, beta=90 * max(0, 1 - q * 5))


# ================= SANG / TOI / HOA =================
def flash(A, B, p, color=255):
    base = A if p < 0.5 else B
    w = (1 - abs(p - 0.5) * 2) ** 2  # chop nhanh, dinh ngan
    if color == 255:
        return np.clip(base.astype(np.float32) + 255 * 0.85 * w, 0, 255).astype(np.uint8)
    return (base.astype(np.float32) * (1 - w)).astype(np.uint8)


def dip_black(A, B, p):
    return flash(A, B, p, color=0)


def dissolve(A, B, p):
    return mix(A, B, ease(p))


def blur_dissolve(A, B, p):
    s = bump(p) * 30
    a = cv2.GaussianBlur(A, (0, 0), s) if s > 0.5 else A
    b = cv2.GaussianBlur(B, (0, 0), s) if s > 0.5 else B
    return mix(a, b, ease(p))


def light_leak(A, B, p):
    """Lot sang am (film burn) quet ngang."""
    w, h = size(A)
    X, Y = grid(w, h)
    cx, cy = -0.2 * w + p * 1.4 * w, 0.35 * h
    d = np.sqrt((X - cx) ** 2 + ((Y - cy) * 0.6) ** 2) / (0.7 * w)
    g = np.clip(1 - d, 0, 1) ** 1.5 * bump(p) * 0.95
    leak = np.stack([g * 255, g * 150, g * 60], -1)
    base = mix(A, B, ease(p)).astype(np.float32)
    return (255 - (255 - base) * (255 - leak) / 255).astype(np.uint8)


# ================= HIEU UNG LOI / RUNG =================
def glitch(A, B, p):
    s = bump(p)
    base = A if p < 0.5 else B
    out = base.copy()
    w, h = size(A)
    rng = np.random.default_rng(int(p * 997) + 7)
    for _ in range(int(4 + 14 * s)):
        y0 = int(rng.integers(0, h - 10))
        hh = int(rng.integers(8, max(9, int(h * 0.08))))
        sh = int(rng.integers(-1, 2) * rng.integers(10, 30 + int(160 * s)))
        out[y0:y0 + hh] = np.roll(out[y0:y0 + hh], sh, axis=1)
    dx = int(40 * s)
    if dx:
        out[..., 0] = np.roll(out[..., 0], dx, axis=1)
        out[..., 2] = np.roll(out[..., 2], -dx, axis=1)
    return out


def rgb_split(A, B, p):
    s = bump(p)
    base = mix(A, B, min(max((p - 0.4) / 0.2, 0), 1))
    base = affine(base, 0, 1 + 0.05 * s)
    dx = int(70 * s)
    out = base.copy()
    if dx:
        out[..., 0] = np.roll(base[..., 0], dx, axis=1)
        out[..., 2] = np.roll(base[..., 2], -dx, axis=0)
    return out


def shake(A, B, p):
    s = bump(p)
    base = A if p < 0.5 else B
    rng = np.random.default_rng(int(p * 991) + 3)
    w, h = size(A)
    dx, dy = rng.uniform(-1, 1, 2) * w * 0.05 * s
    out = affine(base, rng.uniform(-1, 1) * 4 * s, 1.08, dx, dy)
    return mblur(out, kx=1 + abs(dx) * 0.8, ky=1 + abs(dy) * 0.8)


def pixelate(A, B, p):
    s = bump(p)
    base = A if p < 0.5 else B
    w, h = size(A)
    blk = max(1, int(1 + s * 50))
    if blk == 1:
        return base
    small = cv2.resize(base, (max(1, w // blk), max(1, h // blk)), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)


# ================= MAT NA (HE LO) =================
def circle(A, B, p):
    w, h = size(A)
    X, Y = grid(w, h)
    d = np.sqrt((X - w / 2) ** 2 + (Y - h / 2) ** 2)
    r = ease(p) * math.hypot(w, h) / 2
    m = np.clip((r - d) / 40 + 0.5, 0, 1)
    return blend_mask(A, affine(B, 0, 1.12 - 0.12 * ease(p)), m)


def wipe_diag(A, B, p):
    w, h = size(A)
    X, Y = grid(w, h)
    proj = (X / w + Y / h) / 2
    t = ease(p) * 1.2 - 0.1
    return blend_mask(A, B, np.clip((t - proj) / 0.06, 0, 1))


def blinds(A, B, p, n=10):
    w, h = size(A)
    out = A.copy()
    bh = int(math.ceil(h / n))
    for i in range(n):
        f = ease(min(max((p - i * 0.5 / n) / 0.5, 0), 1))
        y0 = i * bh
        y1 = min(h, y0 + int(bh * f))
        if y1 > y0:
            out[y0:y1] = B[y0:y1]
    return out


# ================= 3D =================
# ================= BO MOI THEO THE LOAI =================
def _noise(w, h, seed, scale=8):
    """Truong nhieu muot 0..1 (cache) cho mat na huu co (muc loang, chay phim)."""
    k = ("noise", w, h, seed, scale)
    if k not in _cache:
        rng = np.random.default_rng(seed)
        acc = np.zeros((h, w), np.float32)
        for i, s in enumerate([scale, scale * 2, scale * 4, scale * 8]):
            n = rng.random((s * h // w + 2, s + 2)).astype(np.float32)
            acc += cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC) / (2 ** i)
        acc = (acc - acc.min()) / (np.ptp(acc) + 1e-6)
        _cache[k] = acc
    return _cache[k]


def _blur(img, s):
    return cv2.GaussianBlur(img, (0, 0), s) if s > 0.6 else img


def _screen(base, add):
    b = base.astype(np.float32)
    return np.clip(255 - (255 - b) * (255 - np.clip(add, 0, 255)) / 255, 0, 255).astype(np.uint8)


# ---------- CHILL ----------
def soft_zoom_blur(A, B, p):
    """A troi vao + mo dan, B tu mo ro dan - em nhu tho."""
    e = ease(p)
    a = _blur(affine(A, 0, 1 + 0.08 * e), 18 * e)
    b = _blur(affine(B, 0, 1.08 - 0.08 * e), 18 * (1 - e))
    return mix(a, b, e)


def soft_slide(A, B, p, d=1):
    """Truot mem: 2 canh lech nhau 15% kem hoa tan (parallax nhe)."""
    w, h = size(A)
    e = ease(p)
    a = affine(A, 0, 1.0, -d * 0.15 * w * e, 0)
    b = affine(B, 0, 1.0, d * 0.15 * w * (1 - e), 0)
    return mix(mblur(a, kx=1 + 30 * bump(p)), mblur(b, kx=1 + 30 * bump(p)), e)


def ink(A, B, p):
    """Loang muc: B loang ra theo vet nhieu huu co, mep mem."""
    w, h = size(A)
    n = _noise(w, h, 11, 3)
    X, Y = grid(w, h)
    rad = np.sqrt((X / w - 0.5) ** 2 + (Y / h - 0.5) ** 2) / 0.7
    field = 0.55 * n + 0.45 * rad
    t = ease(p) * 1.25 - 0.1
    return blend_mask(A, B, np.clip((t - field) / 0.08, 0, 1))


def dreamy(A, B, p):
    """Mo mong: vung sang loe phat sang, hoa tan, giam bao hoa o giua."""
    s = bump(p)
    base = mix(A, B, ease(p))
    small = cv2.resize(base, (base.shape[1] // 4, base.shape[0] // 4))
    glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 10), (base.shape[1], base.shape[0])).astype(np.float32)
    out = _screen(base, glow * 0.9 * s)
    if s > 0.05:
        g = cv2.cvtColor(cv2.cvtColor(out, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
        out = mix(out, g, 0.25 * s)
    return out


def drift(A, B, p):
    """Troi mem: A troi len mo di, B troi tu duoi len."""
    w, h = size(A)
    e = ease(p)
    a = affine(A, 0, 1.0, 0, -0.06 * h * e)
    b = affine(B, 0, 1.0, 0, 0.06 * h * (1 - e))
    return mix(a, b, e)


def rack_focus(A, B, p):
    """Keo net (rack focus): A nhoe dan, B tu nhoe ve net, co 'tho' ong kinh."""
    if p < 0.5:
        q = p * 2
        return _blur(affine(A, 0, 1 + 0.03 * q), 22 * ease_in(q))
    q = (p - 0.5) * 2
    return _blur(B, 22 * (1 - ease_out(q)))   # 2026-12-19: bo "tho" thu nho o nua sau (lam hinh troi nguoc chieu zoom)


# ---------- DIEN ANH ----------
def cine_whip(A, B, p):
    """Lia dien anh: cham hon whip, nhoe dai, hoa tan giua."""
    w, h = size(A)
    e = ease(p)
    a = affine(A, 0, 1.0, -0.5 * w * e, 0)
    b = affine(B, 0, 1.0, 0.5 * w * (1 - e), 0)
    out = mix(a, b, min(max((p - 0.35) / 0.3, 0), 1))
    return mblur(out, kx=1 + 220 * bump(p))


def anamorphic(A, B, p):
    """Vet loe ngang (anamorphic flare) bung ra o giua man hinh, doi canh tai dinh."""
    w, h = size(A)
    s = bump(p)
    base = A if p < 0.5 else B
    X, Y = grid(w, h)
    k = ("flare", w, h)
    if k not in _cache:
        dy = (Y - h * 0.5) / h
        dx = (X - w * 0.5) / w
        streak = np.exp(-(dy / 0.006) ** 2) * np.exp(-np.abs(dx) / 0.5)
        halo = np.exp(-(dy / 0.05) ** 2) * np.exp(-np.abs(dx) / 0.25) * 0.5
        core = np.exp(-((dx / 0.05) ** 2 + (dy / 0.03) ** 2))
        _cache[k] = (streak + halo + core).astype(np.float32)
    f = _cache[k][..., None] * np.array([150, 200, 255], np.float32) * 2.2 * s
    out = _screen(base, f)
    return cv2.convertScaleAbs(out, alpha=1, beta=60 * s ** 3)


def object_wipe(A, B, p):
    """Che vat: mot khoi toi mo (nhu may lia qua sau cot) chay ngang, doi canh sau no."""
    w, h = size(A)
    X, _ = grid(w, h)
    c = (1.4 - 1.8 * ease(p)) * w
    band = np.exp(-((X[0] - c) / (0.28 * w)) ** 2)
    dark = 1 - 0.97 * np.clip(band * 1.6, 0, 1)
    m = np.clip((X[0] - c) / (0.05 * w) + 0.5, 0, 1)    # vat chay phai -> trai: ben phai (da di qua) = canh moi
    out = blend_mask(A, B, np.broadcast_to(m, (h, w)))
    out = mblur(out, kx=1 + 60 * bump(p))
    return (out.astype(np.float32) * dark[None, :, None]).astype(np.uint8)


# ---------- SOI DONG / PHONK ----------
def double_punch(A, B, p):
    """Dap zoom 2 nhip: A giat vao, B bat ra 2 lan."""
    if p < 0.4:
        q = p / 0.4
        return affine(A, 0, 1 + 0.12 * ease_in(q))
    q = (p - 0.4) / 0.6
    sc = 1 + 0.22 * math.exp(-6 * q) + 0.08 * max(0, math.sin(q * math.pi * 2.2)) * (1 - q)
    out = affine(B, 0, sc)
    return cv2.convertScaleAbs(out, alpha=1, beta=70 * max(0, 1 - q * 6))


def strips3(A, B, p):
    """B vao bang 3 dai doc lech nhip (len - xuong - len)."""
    w, h = size(A)
    out = A.copy()
    bw = w // 3
    for i in range(3):
        q = ease(min(max((p - i * 0.12) / 0.76, 0), 1))
        sgn = 1 if i % 2 == 0 else -1
        off = int(sgn * (1 - q) * h)
        x0, x1 = i * bw, (w if i == 2 else (i + 1) * bw)
        col = np.roll(B[:, x0:x1], off, axis=0)
        if q < 1:
            mask = np.zeros(h, bool)
            if off > 0:
                mask[off:] = True
            else:
                mask[:h + off] = True
            out[mask, x0:x1] = col[mask]
        else:
            out[:, x0:x1] = B[:, x0:x1]
    return mblur(out, ky=1 + 80 * bump(p))


def zoom_chroma(A, B, p):
    """Soc zoom + vien mau loe (chromatic aberration) toa ra tu tam."""
    s = bump(p)
    base = A if p < 0.5 else B
    sc = 1 + 0.25 * (ease_in(p * 2) if p < 0.5 else (1 - ease_out((p - 0.5) * 2)))
    r = affine(base, 0, sc * (1 + 0.04 * s))
    g = affine(base, 0, sc)
    b = affine(base, 0, sc * (1 - 0.04 * s))
    out = np.stack([r[..., 0], g[..., 1], b[..., 2]], -1)
    return mblur(out, kx=1 + 20 * s, ky=1 + 20 * s)


# ---------- CONG NGHE ----------
# ---------- CO DIEN / FILM ----------
def film_burn(A, B, p):
    """Chay phim: dom chay lan rong, mep cam ruc, lo canh moi."""
    w, h = size(A)
    n = _noise(w, h, 23, 2)
    t = ease(p) * 1.3 - 0.15
    m = np.clip((t - n) / 0.04, 0, 1)
    edge = np.exp(-((t - n) / 0.06) ** 2) * (bump(p) ** 0.5)
    out = blend_mask(A, B, m)
    add = np.stack([edge * 255, edge * 140, edge * 40], -1) * 1.4
    return _screen(out, add)


def film_roll(A, B, p):
    """Cuon phim doc: khung phim truot len, co vach den giua 2 khung, nhap nhay sang."""
    w, h = size(A)
    gap = int(h * 0.05)
    strip = np.concatenate([A, np.zeros((gap, w, 3), np.uint8), B], axis=0)
    s = int(ease(p) * (h + gap))
    out = mblur(strip[s:s + h], ky=1 + 120 * bump(p))
    fl = 1 + 0.12 * math.sin(p * 40) * bump(p)
    return cv2.convertScaleAbs(out, alpha=fl, beta=0)


def vhs(A, B, p):
    """VHS: lech dong song ngang, tran mau, vach nhieu - doi canh o giua."""
    s = bump(p)
    base = A if p < 0.5 else B
    w, h = size(A)
    X, Y = grid(w, h)
    off = (np.sin(Y / h * 30 + p * 25) * 18 + np.sin(Y / h * 7 + p * 9) * 30) * s
    mx = (X + off).astype(np.float32)
    out = cv2.remap(base, mx, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    d = int(14 * s)
    if d:
        out[..., 0] = np.roll(out[..., 0], d, axis=1)
        out[..., 2] = np.roll(out[..., 2], -d // 2, axis=1)
    rng = np.random.default_rng(int(p * 500))
    for _ in range(int(6 * s)):
        y0 = int(rng.integers(0, h - 6))
        out[y0:y0 + int(rng.integers(2, 6))] = 220
    return out


# ---------- ANIME ----------
# ================= KIEU RIENG TU VIDEO MAU 7513 =================
def lens_bubble(A, B, p):
    """Bong bong kinh: giua khung phong to nhu nhin qua giot nuoc/kinh lup, doi canh o dinh."""
    w, h = size(A)
    X, Y = grid(w, h)
    k = ("bubble", w, h)
    if k not in _cache:
        R = 0.48 * w
        dx, dy = (X - w / 2) / R, (Y - h * 0.5) / R
        _cache[k] = (dx, dy, dx * dx + dy * dy, R)
    dx, dy, r2, R = _cache[k]
    if p < 0.5:
        src, s = A, ease(p * 2)
    else:
        src, s = B, 1 - ease((p - 0.5) * 2)
    mag = 0.7 * s
    f = (1 - mag * np.clip(1 - r2, 0, 1) ** 1.5).astype(np.float32)
    mx = (w / 2 + dx * R * f).astype(np.float32)
    my = (h * 0.5 + dy * R * f).astype(np.float32)
    out = cv2.remap(src, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    ring = np.exp(-((np.sqrt(r2) - 1) / 0.025) ** 2) * s          # vien kinh mo
    edge = cv2.GaussianBlur(out, (0, 0), 6)
    rr = ring[..., None]
    out = (out.astype(np.float32) * (1 - rr * 0.6) + edge.astype(np.float32) * rr * 0.6) * (1 - 0.25 * rr)
    return np.clip(out, 0, 255).astype(np.uint8)


def scope(A, B, p):
    """Ong ngam: vong den khep lai quanh tam, canh moi hien trong vong tron, roi vong mo rong ra."""
    w, h = size(A)
    X, Y = grid(w, h)
    k = ("scope_r", w, h)
    if k not in _cache:
        _cache[k] = np.sqrt((X - w / 2) ** 2 + (Y - h * 0.5) ** 2).astype(np.float32)
    rr = _cache[k]
    full = math.hypot(w, h) / 2 + 20
    small = 0.36 * w
    if p < 0.35:
        q = ease(p / 0.35)
        src, rad, z = A, full + (small - full) * q, 1.0
    elif p < 0.6:
        q = (p - 0.35) / 0.25
        src, rad, z = B, small * (1 + 0.04 * q), 1.12 - 0.04 * q
    else:
        q = ease((p - 0.6) / 0.4)
        src, rad, z = B, small + (full - small) * q, 1.08 - 0.08 * q
    img = affine(src, 0, z).astype(np.float32)
    inside = np.clip((rad - rr) / 3 + 0.5, 0, 1)
    ring = np.exp(-((rr - rad) / 7) ** 2) * 0.6
    out = img * inside[..., None] * (1 - ring[..., None])
    return np.clip(out, 0, 255).astype(np.uint8)





# ================= khung long (ve tay nguoi dung 2026-12-13) =================
def _seg(p, a, b):
    return min(max((p - a) / (b - a), 0.0), 1.0)


def frame_square(A, B, p):
    """Popup khung vuong (nguoi dung chon 2026-12-13): o vuong canh moi bat hien giua canh cu, o dung yen,
    hinh ben trong troi ngang sang trai; nua sau doi han sang canh moi va hinh van troi tiep lien mach
    (cung vi tri, cung toc do) roi cham dan, dung dung khung dau canh moi o p=1 nen khong giat."""
    w, h = size(A)
    side = int(round(0.72 * w))
    x0, y0 = (w - side) // 2, (h - side) // 2
    d = 0.04 * w * (1 - p) ** 1.6                 # do lech con lai -> 0 o cuoi
    Bi = affine(B, scale=1 + 2 * d / w, dx=d)      # phong nhe vua du de khong ho mep khi troi
    if p >= 0.5:
        return Bi
    out = A.copy()
    out[y0:y0 + side, x0:x0 + side] = Bi[y0:y0 + side, x0:x0 + side]
    return out


# ================= HOC TU MAU V-THOR / 爽掰 (2026-12-18, nguoi dung giu ca 4 - nhom manh) =================
def _sang_len(img, k):
    """bung sang: vung sang no hao quang rong dan, ca khung sang len; k=1 gan trang"""
    w, h = size(img)
    f = img.astype(np.float32)
    small = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
    thr = 210 - 170 * k
    hi = np.clip((small - thr) / (255 - thr), 0, 1) * 255
    glow = cv2.GaussianBlur(hi, (0, 0), 3 + 10 * k) * 0.7 + cv2.GaussianBlur(hi, (0, 0), 12 + 30 * k) * 0.9
    glow = cv2.resize(glow, (w, h), interpolation=cv2.INTER_LINEAR) * (0.3 + 1.4 * k)
    base = np.clip(f * (1 + 0.8 * k) + 30 * k * k, 0, 255)
    out = 255 - (255 - base) * (255 - np.clip(glow, 0, 255)) / 255
    wk = min(max((k - 0.85) / 0.15, 0), 1)
    return np.clip(out * (1 - wk) + 255 * wk, 0, 255).astype(np.uint8)


def glow_burst(A, B, p):
    """Bung sang (mau V-Thor 1.2s/36.6s/44.6s): vung sang canh cu no hao quang toi trang xoa,
    canh moi hien ra tu trang, hao quang tat dan, day vao nhe."""
    if p < 0.45:
        return _sang_len(A, ease_in(p / 0.45))
    q = (p - 0.45) / 0.55
    return _sang_len(affine(B, 0, 1.06 - 0.06 * ease_out(q)), (1 - q) ** 2)


def _tat_den(img, e):
    """e=0: binh thuong, e=1: den. Vung toi chim truoc, vung sang tat sau cung (nhu tat den)."""
    f = img.astype(np.float32) / 255
    return np.clip(f ** (1 + 3 * e) * (1 - e) * 255, 0, 255).astype(np.uint8)


def light_switch(A, B, p, t_tat=0.3, t_bat=0.42):
    """Tat den - bat den (mau V-Thor 3.0s/5.5s + 6 lan, 爽掰 mo dau): canh cu toi nhanh (vung toi chim truoc),
    den han mot nhip, canh moi hien ra nhu bat den: cho sang nhat hien truoc, day vao nhe."""
    if p < t_tat:
        return _tat_den(A, ease_in(p / t_tat))
    if p < t_bat:
        return np.zeros_like(A)
    q = (p - t_bat) / (1 - t_bat)
    return _tat_den(affine(B, 0, 1.05 - 0.05 * ease_out(q)), 1 - ease_out(q))


def _nhoe_huong(img, n, ang):
    """nhoe chuyen dong dai n px theo goc ang (do) - tinh o nua do phan giai cho nhanh"""
    if n < 3:
        return img
    w, h = size(img)
    sm = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    m = int(0.35 * max(w, h) / 2)
    pad = cv2.copyMakeBorder(sm, m, m, m, m, cv2.BORDER_REFLECT)
    r = affine(pad, ang)
    r = cv2.blur(r, (max(3, n // 2), 1))
    r = affine(r, -ang)[m:m + h // 2, m:m + w // 2]
    return cv2.resize(r, (w, h), interpolation=cv2.INTER_LINEAR)


def whip_diag(A, B, p, ang=-35.0):
    """Lia cheo (mau V-Thor 39.2s): lia rat nhanh theo duong cheo, nhoe theo huong lia, nghieng nhe 6 do."""
    w, h = size(A)
    a = math.radians(ang)
    vx, vy = math.cos(a), -math.sin(a)
    L = 0.3 * math.hypot(w, h)
    if p < 0.5:
        q = ease_in(p * 2)
        src = affine(A, 6 * q, 1 + 0.05 * q, -vx * L * q, -vy * L * q)
    else:
        q = 1 - ease_out((p - 0.5) * 2)
        src = affine(B, -6 * q, 1 + 0.05 * q, vx * L * q, vy * L * q)
    out = _nhoe_huong(src, int(bump(p) ** 2 * 0.3 * h), ang)
    return cv2.convertScaleAbs(out, alpha=1 + 0.08 * bump(p), beta=4 * bump(p))


def whip_black(A, B, p):
    """Lia nhoe roi tat den (mau 爽掰 10.9s): canh cu lia ngang nhoe va toi han, den mot nhip,
    canh moi bat den hien ra."""
    if p < 0.25:
        q = ease_in(p / 0.25)
        w, h = size(A)
        a = mblur(affine(A, 0, 1 + 0.04 * q, -0.25 * w * q, 0), kx=1 + 0.35 * w * q)
        return _tat_den(a, q)
    return light_switch(A, B, p, t_tat=0.0, t_bat=0.45)


# ================= DANG KY =================
LIB = {
    # ten: (ham, giay, nhom, mo ta)
    "truot_trai":    (lambda A, B, p: slide(A, B, p, "trai"), 0.22, "manh", "Truot sang trai, nhoe ngang"),
    "truot_phai":    (lambda A, B, p: slide(A, B, p, "phai"), 0.22, "manh", "Truot sang phai, nhoe ngang"),
    "truot_len":     (lambda A, B, p: slide(A, B, p, "len"), 0.22, "manh", "Truot len, nhoe doc"),
    "truot_xuong":   (lambda A, B, p: slide(A, B, p, "xuong"), 0.22, "manh", "Truot xuong, nhoe doc"),
    "lia_nhanh_trai": (lambda A, B, p: whip(A, B, p, "trai"), 0.18, "manh", "Whip pan rat nhanh sang trai"),
    "lia_nhanh_phai": (lambda A, B, p: whip(A, B, p, "phai"), 0.18, "manh", "Whip pan rat nhanh sang phai"),
    "xoay_phai":     (lambda A, B, p: rotate(A, B, p, 1), 0.24, "manh", "Xoay cung chieu + zoom"),
    "xoay_trai":     (lambda A, B, p: rotate(A, B, p, -1), 0.24, "manh", "Xoay nguoc chieu + zoom"),
    "xoay_manh":     (lambda A, B, p: rotate(A, B, p, 1, 120), 0.26, "manh", "Xoay manh 120 do"),
    "xoay_360":      (spin360, 0.32, "manh", "Xoay tron 360 do"),
    "zoom_xoay":     (lambda A, B, p: zoom_rotate(A, B, p, 1), 0.24, "manh", "Zoom xuyen + xoay nhe"),
    "zoom_vao":      (zoom_in, 0.22, "manh", "Zoom xuyen vao canh moi"),
    "zoom_ra":       (zoom_out, 0.28, "nhe", "Thu nho guong roi mo ra"),
    "dap_nay":       (bounce, 0.26, "manh", "Cat dap: canh moi bat ra roi nay ve"),
    "chop_trang":    (flash, 0.20, "manh", "Chop trang"),
    "chop_den":      (dip_black, 0.30, "nhe", "Toi den roi sang lai"),
    "hoa_tan":       (dissolve, 0.35, "nhe", "Hoa tan mem"),
    "hoa_tan_mo":    (blur_dissolve, 0.35, "nhe", "Hoa tan + lam mo"),
    "lot_sang":      (light_leak, 0.40, "nhe", "Lot sang am (film burn)"),
    "glitch":        (glitch, 0.24, "manh", "Loi hinh, xe dong + tach mau"),
    "tach_mau":      (rgb_split, 0.24, "manh", "Tach mau RGB"),
    "rung":          (shake, 0.22, "manh", "Rung may manh"),
    "vo_pixel":      (pixelate, 0.28, "nhe", "Vo o vuong pixel"),
    "vong_tron":     (circle, 0.32, "nhe", "Mo vong tron tu giua"),
    "quet_cheo":     (wipe_diag, 0.30, "nhe", "Quet cheo mem"),
    "rem_sao":       (blinds, 0.35, "nhe", "Rem sao lo dan"),
    "bong_kinh":      (lens_bubble, 0.34, "mau", "Mau 7513: bong bong kinh phong to giua"),
    "ong_ngam":       (scope, 0.50, "mau", "Mau 7513: ong ngam vong tron"),
    # ----- bo moi theo the loai -----
    "mo_nhoe_zoom":   (soft_zoom_blur, 0.45, "nhe", "Chill: troi vao + mo dan, canh moi ro dan"),
    "truot_mem_trai": (lambda A, B, p: soft_slide(A, B, p, 1), 0.45, "nhe", "Chill: truot mem lech nhau + hoa tan"),
    "truot_mem_phai": (lambda A, B, p: soft_slide(A, B, p, -1), 0.45, "nhe", "Chill: truot mem sang phai"),
    "loang_muc":      (ink, 0.55, "nhe", "Chill: loang muc huu co"),
    "mo_mong":        (dreamy, 0.50, "nhe", "Chill: phat sang mo mong"),
    "troi_mem":       (drift, 0.45, "nhe", "Chill: troi len nhe nhang"),
    "keo_net":        (rack_focus, 0.45, "nhe", "Dien anh: keo net (rack focus)"),
    "lia_dien_anh":   (cine_whip, 0.40, "nhe", "Dien anh: lia ngang cham, nhoe dai"),
    "che_vat":        (object_wipe, 0.40, "nhe", "Dien anh: vat toi lia qua che canh"),
    "dap_kep":        (double_punch, 0.30, "manh", "Phonk: dap zoom 2 nhip"),
    "ba_dai":         (strips3, 0.32, "manh", "Phonk: 3 dai doc lech nhip"),
    "soc_mau":        (zoom_chroma, 0.26, "manh", "Phonk: soc zoom + loe vien mau"),
    "chay_phim":      (film_burn, 0.50, "nhe", "Co dien: chay phim"),
    "cuon_phim":      (film_roll, 0.35, "nhe", "Co dien: cuon khung phim doc"),
    "vhs":            (vhs, 0.32, "manh", "Co dien: nhieu bang VHS"),
    # ----- khung vuong (ve tay nguoi dung 2026-12-13) -----
    "khung_vuong":    (frame_square, 0.60, "manh", "Popup o vuong, hinh trong o troi ngang, doi canh van troi tiep"),
    # ----- hoc tu mau V-Thor / 爽掰 (2026-12-18), nguoi dung giu ca 4, cho vao nhom manh -----
    "bung_sang":      (glow_burst, 0.45, "manh", "Mau V-Thor: bung sang hao quang toi trang roi hien canh moi"),
    "bat_den":        (light_switch, 0.60, "manh", "Mau V-Thor: tat den - bat den, cho sang hien truoc"),
    "lia_cheo":       (whip_diag, 0.24, "manh", "Mau V-Thor: lia cheo nhanh, nhoe theo huong lia"),
    "lia_tat_den":    (whip_black, 0.60, "manh", "Mau 爽掰: lia nhoe roi tat den, bat den canh moi"),


}

# The loai: chon bo chuyen canh theo khong khi nhac ("chuyen_canh": "chill" ...)
THE_LOAI = {
    "chill": ["mo_nhoe_zoom", "truot_mem_trai", "truot_mem_phai", "loang_muc", "mo_mong", "troi_mem", "hoa_tan", "hoa_tan_mo", "zoom_ra", "keo_net"],
    "dien_anh": ["keo_net", "lia_dien_anh", "che_vat", "chop_den", "hoa_tan_mo", "lot_sang"],
    "phonk": ["dap_kep", "ba_dai", "soc_mau", "dap_nay", "zoom_vao", "xoay_manh", "rung", "lia_nhanh_trai", "lia_nhanh_phai", "glitch", "chop_trang"],
    "cong_nghe": ["glitch", "tach_mau", "vo_pixel", "soc_mau"],
    "co_dien": ["chay_phim", "cuon_phim", "vhs", "lot_sang", "chop_den", "hoa_tan"],
    "anime": ["chop_trang", "dap_nay", "zoom_xoay", "truot_trai", "truot_phai"],
}

# Phan loai theo KIEU CHUYEN DONG (nguoi dung duyet 2026-12-14). Moi kieu nam dung 1 nhom.
# Dung trong plan: "chuyen_canh": "nhom_truot" hoac ["nhom_truot", "nhom_khung"] (gop nhieu nhom).
NHOM = {
    "nhom_truot": ["truot_trai", "truot_phai", "lia_nhanh_trai", "lia_nhanh_phai", "lia_dien_anh", "truot_mem_trai", "truot_mem_phai", "lia_cheo", "lia_tat_den"],
    "nhom_zoom_xoay": ["zoom_vao", "zoom_ra", "zoom_xoay", "xoay_phai", "xoay_trai", "xoay_manh", "dap_kep", "mo_nhoe_zoom"],
    "nhom_khung": ["khung_vuong", "vong_tron", "quet_cheo", "rem_sao", "che_vat", "bong_kinh", "ong_ngam"],
    "nhom_mem": ["hoa_tan", "hoa_tan_mo", "mo_mong", "loang_muc", "troi_mem", "keo_net", "chop_den", "bung_sang", "bat_den"],
    "nhom_ky_thuat_so": ["glitch", "tach_mau", "soc_mau", "vo_pixel"],
    "nhom_phim_co": ["lot_sang", "chay_phim", "cuon_phim"],
}
TEN_NHOM = {"nhom_truot": "1 Truot / lia", "nhom_zoom_xoay": "2 Zoom / xoay", "nhom_khung": "3 Khung / hinh khoi",
            "nhom_mem": "4 Mem / hoa tan", "nhom_ky_thuat_so": "5 Ky thuat so", "nhom_phim_co": "6 Phim co"}

# Kieu TAT (khong xoa, code van giu): nguoi dung tat 2026-12-11. Muon bat lai: xoa ten khoi TAT.
TAT = ["truot_len", "truot_xuong", "xoay_360", "dap_nay", "chop_trang", "rung", "ba_dai", "vhs", "khung_vuong", "bong_kinh", "ong_ngam", "mo_mong", "loang_muc", "chop_den",
       "bung_sang", "bat_den", "lia_tat_den",
       "vo_pixel", "vong_tron", "chay_phim", "cuon_phim",
       "quet_cheo"]   # quet cheo mem tat 2026-12-20 (nguoi dung)   # 4 kieu nhe tat 2026-12-18 (demo nhom nhe 05 06 16 17)   # 6 kieu (bong_kinh..chop_den) tat 2026-12-14; 3 kieu V-Thor tat 2026-12-18 (giu lia_cheo)
for _k in TAT:
    LIB[_k] = (LIB[_k][0], LIB[_k][1], "an", LIB[_k][3])
# Hai thanh tren duoi (2026-12-22, tu kieu lyric 04): nhom "tay" = chi dung khi nguoi dung chon tay, bo dung khong tu lay.
# Mau + chu: plan "canh"[i]["hai_thanh"] = {"mau", "tren", "duoi"} (xem hai_thanh.py)
import hai_thanh as _HT
for _k, _d, _n, _m in (("hai_thanh_vao", 1.8, "tay", "01 Hai thanh khép, hình zoom vào, ảnh mới trượt vào khe"), ("hai_thanh_ra", 1.8, "tay", "02 Hai thanh khép, hình zoom ra, ảnh mới trượt vào khe"),
                       ("hai_thanh_zoom", 2.2, "tay", "03 Thanh khép thì zoom vào, thanh mở thì zoom ra"), ("hai_thanh_truot", 1.0, "tay", "06 Hai thanh khép, ảnh mới trượt ngang vào khe, mở ra (nhanh)"),
                       ("hai_thanh_doc", 1.5, "an", "Hai thanh khép, ảnh mới trượt dọc vào khe, mở ra"), ("hai_thanh", 1.0, "an", "Hai thanh khép, đổi ảnh trong khe, mở ra")):     # 2 kieu cuoi TAT 2026-12-22
    LIB[_k] = (_HT.chuyen_den(_k), _d, _n, _m)
# 10 kieu tu MV do hoa (2026-12-31, nguoi dung duyet demo, bo dia quay): cung nhom "tay". Mau tam: plan "canh"[i]["mau_tam"] = "#rrggbb"
import chuyen_mv as _MV
for _k, _i in _MV.TEN.items():
    LIB[_k] = (_MV.KIEU[_i][1], _MV.KIEU[_i][2], "an" if _k in ("mv_net_pixel",) else "tay", _MV.KIEU[_i][0])     # net muc TAT 2026-12-31 (nguoi dung)
# Nhom "nhe" KHONG dung mac dinh (mac dinh "chuyen_canh": "manh"); chi dung khi nguoi dung keu
# ("chuyen_canh": "nhe" / "chill" / "dien_anh" / "co_dien" / "tat_ca").

PRESETS = {
    "manh": [k for k, v in LIB.items() if v[2] == "manh"],
    "nhe": [k for k, v in LIB.items() if v[2] == "nhe"],
    "tat_ca": [k for k, v in LIB.items() if v[2] not in ("an", "thu", "tay")],  # "an" = da tat, "thu" = dang cho duyet
}
PRESETS.update(THE_LOAI)
PRESETS.update(NHOM)


def sequence(choice, n, seed=0):
    """Tra ve n ten chuyen canh: tron ngau nhien, khong lap lai lien tiep, dung het roi moi lap."""
    if isinstance(choice, str):
        names = PRESETS.get(choice, [choice])
    else:                                   # danh sach: ten kieu hoac ten nhom/bo, gop lai
        names = []
        for c in choice:
            for x in PRESETS.get(c, [c]):
                if x not in names:
                    names.append(x)
    names = [x for x in names if x in LIB and LIB[x][2] != "an"]
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        bag = list(rng.permutation(names))
        if out and len(bag) > 1 and bag[0] == out[-1]:
            bag.append(bag.pop(0))
        out += bag
    return out[:n]


def beat_strength(info, offset=0.0):
    """Ham do manh nhip tai giay t (tinh tu offset trong file nhac). info = beat.analyze(...)."""
    env, fps = info["env"], info["fps"]

    def f(tt):
        k = int(round((tt + offset) * fps))
        seg = env[max(0, k - 3):k + 4]
        return float(seg.max()) if len(seg) else 0.0
    return f


def plan_cuts(times, strength=None, choice="manh", ti_le=None, so_kieu=5, seed=0):
    """Chon diem cat nao co hieu ung chuyen canh (beat manh nhat, cach deu), cac diem con lai cat thang.
    times: giay cac diem cat (1..n-1). Tra ve {chi so 1..n-1: ten chuyen canh}.
    ti_le: phan tram diem cat co hieu ung (mac dinh 0.35; bo chill/nhe = 1.0). so_kieu: so kieu khac nhau toi da."""
    n = len(times)
    if n == 0:
        return {}
    if ti_le is None:
        ti_le = 1.0 if choice in ("chill", "nhe") else 0.35
    k = max(1, int(round(n * ti_le)))
    if k >= n:
        chosen = list(range(1, n + 1))
    else:
        st = np.array([strength(x) if strength else 1.0 for x in times], np.float64)
        st = st / (st.max() + 1e-9)
        order = list(np.argsort(-st))
        chosen = []
        for i in order:                      # uu tien beat manh, tranh 2 hieu ung sat nhau
            if all(abs(i - j) > 1 for j in chosen):
                chosen.append(i)
            if len(chosen) >= k:
                break
        for i in order:
            if len(chosen) >= k:
                break
            if i not in chosen:
                chosen.append(i)
        chosen = sorted(int(c) + 1 for c in chosen)
    names = PRESETS.get(choice, choice) if isinstance(choice, str) else list(choice)
    names = [x for x in names if x in LIB and LIB[x][2] != "an"]
    rng = np.random.default_rng(seed)
    if so_kieu and len(names) > so_kieu:
        names = list(rng.choice(names, so_kieu, replace=False))
    seq = sequence(names, len(chosen), seed)
    return {int(c): str(s) for c, s in zip(chosen, seq)}


# ---------------------------------------------------------------------------
# PHONG CACH CHUYEN CANH (2026-12-18): moi clip 1 phong cach rieng de 10 clip khong giong nhau.
#   chinh = dung cho phan lon diem cat; nhan = beat manh nhat (~30%); diem = cham pha (~15%).
#   Moi clip chon 3-4 kieu chinh + 1-2 nhan + 0-1 diem (5-7 kieu). Tron ca nhom manh lan nhom nhe.
PHONG_CACH = {
    "phonk":     {"chinh": ["lia_nhanh_trai", "lia_nhanh_phai", "xoay_manh", "zoom_vao", "glitch"],
                  "nhan": ["dap_kep", "soc_mau"], "diem": ["tach_mau"]},
    "hanh_dong": {"chinh": ["lia_cheo", "truot_trai", "truot_phai", "xoay_phai", "xoay_trai"],
                  "nhan": ["zoom_vao", "zoom_xoay"], "diem": ["keo_net", "che_vat"]},
    "cong_nghe": {"chinh": ["glitch", "tach_mau", "vo_pixel", "zoom_xoay"],
                  "nhan": ["soc_mau", "zoom_vao"], "diem": ["lia_nhanh_trai", "lia_nhanh_phai"]},
    "dien_anh":  {"chinh": ["lia_dien_anh", "che_vat", "keo_net", "hoa_tan_mo"],
                  "nhan": ["truot_trai", "truot_phai"], "diem": ["lot_sang"]},   # khong zoom (nguoi dung 2026-12-19)
    "chill":     {"chinh": ["hoa_tan", "truot_mem_trai", "truot_mem_phai", "troi_mem"],
                  "nhan": ["hoa_tan_mo", "keo_net"], "diem": []},   # khong zoom (2026-12-19); quet_cheo tat 2026-12-20
}
PHONG_CACH_TEN = {"phonk": "Phonk / dồn dập", "hanh_dong": "Hành động", "cong_nghe": "Công nghệ",
                  "dien_anh": "Điện ảnh", "chill": "Chill"}
NHAT_KY_PC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_work", "phong_cach_log.txt")


def chon_phong_cach(bpm, seed=0, ra=""):
    """Tu chon phong cach theo nhip nhac, tranh 2 phong cach cua 2 clip gan nhat (khac ten file ra)."""
    if bpm >= 135:
        cand = ["phonk", "cong_nghe", "hanh_dong"]
    elif bpm >= 115:
        cand = ["hanh_dong", "cong_nghe", "dien_anh", "phonk"]
    else:
        cand = ["chill", "dien_anh", "hanh_dong"]
    gan = []
    try:
        for ln in reversed(open(NHAT_KY_PC, encoding="utf-8").read().splitlines()):
            p = ln.split("\t")
            if len(p) >= 3 and p[1] != ra and p[2] not in gan:
                gan.append(p[2])
            if len(gan) >= 2:
                break
    except OSError:
        pass
    rng = np.random.default_rng(seed)
    cand = list(rng.permutation(cand[:2])) + cand[2:]          # 2 phong cach hop nhat xep truoc, dao ngau nhien
    for c in cand:
        if c not in gan:
            return c
    return cand[0]


def ghi_phong_cach(ra, pc):
    import datetime
    try:
        with open(NHAT_KY_PC, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M}\t{os.path.basename(ra)}\t{pc}\n")
    except OSError:
        pass


def plan_style(times, strength, pc, seed=0):
    """Gan kieu chuyen canh cho MOI diem cat theo phong cach pc. Tra ve ({chi so: ten}, danh sach kieu da chon)."""
    n = len(times)
    st = PHONG_CACH[pc]
    ok = lambda xs: [x for x in xs if x in LIB and LIB[x][2] != "an"]
    rng = np.random.default_rng(seed)
    chinh, nhan, diem = ok(st["chinh"]), ok(st["nhan"]), ok(st["diem"])
    chinh = list(rng.permutation(chinh))[:int(rng.integers(3, 5))] if len(chinh) > 3 else chinh
    nhan = list(rng.permutation(nhan))[:int(rng.integers(1, 3))] if len(nhan) > 1 else nhan
    diem = list(rng.permutation(diem))[:int(rng.integers(0, 2))] if diem else []
    if not n:
        return {}, chinh + nhan + diem
    s = np.array([strength(x) if strength else 1.0 for x in times], np.float64)
    top = set(int(i) for i in np.argsort(-s)[:max(1, int(round(n * 0.3)))])
    out, prev = {}, None
    bags = {"c": [], "n": [], "d": []}
    src = {"c": chinh, "n": nhan or chinh, "d": diem or chinh}

    def lay(k):
        if not bags[k]:
            bags[k] = list(rng.permutation(src[k]))
        for j, x in enumerate(bags[k]):
            if x != prev or len(src[k]) == 1:
                return bags[k].pop(j)
        return bags[k].pop(0)
    for i in range(n):
        k = "n" if i in top else ("d" if diem and rng.random() < 0.15 else "c")
        nm = lay(k)
        if nm == prev:                                       # tranh 2 kieu giong nhau lien tiep
            nm = lay("c")
        out[i + 1] = str(nm)
        prev = nm
    return out, chinh + nhan + diem


def chon_theo_plan(plan, times, strength, bpm):
    """Dung phong cach khi plan de chuyen_canh 'manh' (mac dinh) va khong tat phong_cach.
    plan "phong_cach": "tu_dong" (mac dinh) | ten phong cach | false (cach cu: rai deu ca nhom manh).
    Tra ve None khi khong dung phong cach."""
    pc = plan.get("_pc") or giai_phong_cach(plan, bpm)
    if not pc:
        return None
    if pc not in PHONG_CACH:
        print("(Khong co phong cach", pc, "-> dung cach cu)")
        return None
    picked, ds = plan_style(times, strength, pc, plan.get("seed", 1))
    if not (plan.get("xem_truoc") or plan.get("xem_khung")):    # xem truoc / xem khung (phan mem) khong ghi nhat ky
        ghi_phong_cach(plan.get("ra", ""), pc)
    print(f"Phong cach chuyen canh: {pc} ({PHONG_CACH_TEN[pc]}, {bpm:.0f} BPM) - {len(ds)} kieu: {', '.join(ds)}")
    return picked


def giai_phong_cach(plan, bpm):
    """Tra ve ten phong cach se dung cho plan (None = cach cu). Goi som de bo dung biet chill -> cat thua."""
    pc = plan.get("phong_cach", "tu_dong")
    if not pc or plan.get("chuyen_canh", "manh") != "manh":
        return None
    if pc == "tu_dong":
        pc = chon_phong_cach(bpm, plan.get("seed", 1), plan.get("ra", ""))
    return pc
