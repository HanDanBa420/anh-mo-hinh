"""LUT mau (.cube 33^3): tao LUT kieu moi va ap LUT len anh.
  python lut.py tao                 -> ghi cac LUT G.. vao preset/
  python lut.py ap <LUT> <vao> <ra> -> ap LUT (chu cai "G" hoac duong dan .cube) len 1 anh
Dung trong code: import lut; img2 = lut.apply(img_uint8_rgb, "G", do_manh=1.0)"""
import os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESET = os.path.join(ROOT, "preset")
N = 33


def _luma(x):
    return x[..., 0:1] * 0.2126 + x[..., 1:2] * 0.7152 + x[..., 2:3] * 0.0722


def _sat(x, k):
    y = _luma(x)
    return y + (x - y) * k


def _s_curve(x, k):
    return x + k * (x - 0.5) * x * (1 - x) * 2


def _split(x, shadow, high, amt=1.0):
    """day bong toi ve mau 'shadow', vung sang ve mau 'high' (giu do sang)"""
    y = _luma(x)
    ws = np.clip((0.5 - y) / 0.5, 0, 1) ** 1.2
    wh = np.clip((y - 0.45) / 0.55, 0, 1) ** 1.2
    off = ws * np.array(shadow) + wh * np.array(high)
    off = off - _luma(off)          # chi doi mau, khong doi sang
    edge = np.clip(y / 0.06, 0, 1) * np.clip((1 - y) / 0.06, 0, 1)   # khong nhuom den/trang tuyet doi
    return x + amt * off * edge


def g_teal_orange(x):
    x = _s_curve(x, 0.25)
    x = _split(x, (-0.05, 0.02, 0.06), (0.06, 0.02, -0.05))
    return _sat(x, 1.08)


def h_anime_ruc(x):
    x = _s_curve(x, 0.30)
    x = _sat(x, 1.35)
    y = _luma(x)
    x = x + 0.04 * np.clip((y - 0.6) / 0.4, 0, 1)        # trang sang, sach
    return _split(x, (-0.01, 0.0, 0.03), (0, 0, 0))


def i_toi_ngau(x):
    y = _luma(x)
    x = x * np.clip(y, 1e-4, 1) ** 0.25          # ha vung toi/trung tinh, giu vung sang
    x = np.clip(x, 0, 1) ** 1.10
    x = _sat(x, 0.78)
    x = _s_curve(x, 0.20)
    return _split(x, (-0.03, 0.0, 0.04), (0.02, 0.01, -0.01))


def j_film_co(x):
    x = 0.055 + x * (0.94 - 0.055)                         # den nang, trang dịu
    x = _sat(x, 0.85)
    x = _split(x, (-0.02, 0.025, 0.0), (0.05, 0.02, -0.04))
    return _s_curve(x, 0.12)


def k_lanh_kim_loai(x):
    x = x * np.array([0.94, 0.99, 1.06])
    x = _sat(x, 0.70)
    x = _s_curve(x, 0.32)
    return _split(x, (-0.02, 0.0, 0.03), (-0.01, 0.0, 0.02))


MOI = {
    "G": ("teal_orange_dien_anh", g_teal_orange),
    "H": ("anime_ruc", h_anime_ruc),
    "I": ("toi_ngau", i_toi_ngau),
    "J": ("film_co", j_film_co),
    "K": ("lanh_kim_loai", k_lanh_kim_loai),
}


def write_cube(letter):
    ten, fn = MOI[letter]
    r, g, b = np.meshgrid(*[np.linspace(0, 1, N)] * 3, indexing="ij")
    out = np.clip(fn(np.stack([r, g, b], -1)), 0, 1)
    path = os.path.join(PRESET, f"LUT_{letter}_{ten}.cube")
    with open(path, "w") as f:
        f.write(f'TITLE "{letter} {ten}"\nLUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        for bi in range(N):
            for gi in range(N):
                for ri in range(N):
                    v = out[ri, gi, bi]
                    f.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
    return path


def find(lut):
    if os.path.isfile(str(lut)):
        return str(lut)
    lut = giai_ma(lut)
    if os.path.isfile(lut):
        return lut
    for f in sorted(os.listdir(PRESET)):
        if f.upper().startswith(f"LUT_{str(lut).upper()}_") and f.lower().endswith(".cube"):
            return os.path.join(PRESET, f)
    raise FileNotFoundError(f"Khong thay LUT '{lut}' trong {PRESET}")


CU = "ABCDEFGHIJK"      # so 1-11 (bo cu)
MOI = "LMNOPQRSUVWX"    # MOI 1-12 (chep tu huong dan Lightroom Douyin)


def giai_ma(ten):
    """'so 8' / '8' -> H, 'MOI 3' / 'mới 3' -> N, 'MAU 6' / 'mẫu 6' -> T06; chu/ma/duong dan giu nguyen."""
    import unicodedata
    s = str(ten).strip()
    if os.path.isfile(s):
        return s
    k = "".join(c for c in unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
                if unicodedata.category(c) != "Mn").upper().replace("SỐ", "SO")
    k = " ".join(k.split())
    import re
    m = re.fullmatch(r"(?:SO\s*)?(\d+)", k)
    if m and 1 <= int(m.group(1)) <= len(CU):
        return CU[int(m.group(1)) - 1]
    m = re.fullmatch(r"MOI\s*(\d+)", k)
    if m and 1 <= int(m.group(1)) <= len(MOI):
        return MOI[int(m.group(1)) - 1]
    m = re.fullmatch(r"MAU\s*(\d+)", k)
    if m:
        return f"T{int(m.group(1)):02d}"
    return k


_cache = {}


def load(lut):
    p = find(lut)
    if p not in _cache:
        rows, n = [], None
        for line in open(p):
            s = line.strip().split()
            if not s or s[0].startswith("#"):
                continue
            if s[0] == "LUT_3D_SIZE":
                n = int(s[1])
            elif len(s) == 3:
                try:
                    rows.append([float(v) for v in s])
                except ValueError:
                    pass
        t = np.array(rows, np.float32).reshape(n, n, n, 3)   # [b][g][r]
        _cache[p] = t.transpose(2, 1, 0, 3).copy()            # -> [r][g][b]
    return _cache[p]


def apply(img, lut, do_manh=1.0):
    """img: uint8 RGB (H,W,3). Noi suy 3 chieu (trilinear)."""
    t = load(lut)
    n = t.shape[0]
    x = img.astype(np.float32) / 255 * (n - 1)
    i0 = np.clip(np.floor(x).astype(np.int32), 0, n - 2)
    f = x - i0
    r0, g0, b0 = i0[..., 0], i0[..., 1], i0[..., 2]
    fr, fg, fb = f[..., 0:1], f[..., 1:2], f[..., 2:3]
    c = lambda dr, dg, db: t[r0 + dr, g0 + dg, b0 + db]
    out = ((c(0, 0, 0) * (1 - fr) + c(1, 0, 0) * fr) * (1 - fg) + (c(0, 1, 0) * (1 - fr) + c(1, 1, 0) * fr) * fg) * (1 - fb) \
        + ((c(0, 0, 1) * (1 - fr) + c(1, 0, 1) * fr) * (1 - fg) + (c(0, 1, 1) * (1 - fr) + c(1, 1, 1) * fr) * fg) * fb
    if do_manh != 1.0:
        out = img.astype(np.float32) / 255 * (1 - do_manh) + out * do_manh
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def ghi_pha(lut, do_manh, path):
    """ghi file .cube = LUT tron voi anh goc theo do_manh (0..1), dung cho ffmpeg lut3d"""
    t = load(lut)
    n = t.shape[0]
    g = np.stack(np.meshgrid(*[np.linspace(0, 1, n)] * 3, indexing="ij"), -1)
    out = g * (1 - do_manh) + t * do_manh
    with open(path, "w") as f:
        f.write(f"LUT_3D_SIZE {n}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n")
        for bi in range(n):
            for gi in range(n):
                for ri in range(n):
                    v = out[ri, gi, bi]
                    f.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
    return path


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "tao":
        for k in MOI:
            print(write_cube(k))
    elif len(sys.argv) in (5, 6) and sys.argv[1] == "ap":          # ap <lut> <vao> <ra> [do_manh]
        from PIL import Image, ImageOps
        im = np.asarray(ImageOps.exif_transpose(Image.open(sys.argv[3])).convert("RGB"))
        Image.fromarray(apply(im, sys.argv[2], float(sys.argv[5]) if len(sys.argv) == 6 else 1.0)).save(sys.argv[4], quality=95)
        print(sys.argv[4])
    else:
        print(__doc__)
