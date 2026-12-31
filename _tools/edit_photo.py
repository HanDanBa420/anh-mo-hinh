"""Chinh anh trong goc/: buoc co ban (can bang trang, phoi sang, tuong phan cuc bo, lam net),
sau do ap tung LUT trong preset/. Xuat ra "ket qua/<ten anh>/" va bang so sanh.
Cach dung: python edit_photo.py [ten_file ...]   (bo trong = tat ca anh trong goc)"""
import os, sys, glob, subprocess
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageOps
import imageio_ffmpeg

ROOT = _GOC
GOC = os.path.join(ROOT, "anh goc RAW")
OUT = os.path.join(ROOT, "ket qua")
PRESET = os.path.join(ROOT, "preset")
ff = imageio_ffmpeg.get_ffmpeg_exe()
EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".dng")


def develop_raw(path):
    """Rua file RAW (.dng): can bang trang cua may, 16-bit, keo phan sang nhat ve ~97%, giam nhieu mau nhe."""
    import rawpy
    with rawpy.imread(path) as r:
        rgb = r.postprocess(use_camera_wb=True, output_bps=16, no_auto_bright=True,
                            demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD,
                            highlight_mode=rawpy.HighlightMode.Blend)
    f = rgb.astype(np.float32) / 65535
    Y = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    f = np.clip(f * (0.97 / max(np.percentile(Y, 99.9), 1e-3)), 0, 1)
    lab = cv2.cvtColor(f, cv2.COLOR_RGB2LAB)
    for c in (1, 2):  # giam nhieu mau (khong dong vao do sang -> giu chi tiet)
        lab[..., c] = cv2.GaussianBlur(lab[..., c], (0, 0), 1.8)
    f = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
    return (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)


def base_correct(rgb):
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0] * 100 / 255
    a = lab[..., 1] - 128
    b = lab[..., 2] - 128
    # 1) can bang trang: lay trung binh cac vung gan trung tinh, sang vua (vai trang, nhua trang)
    chroma = np.sqrt(a * a + b * b)
    m = (L > 35) & (L < 92) & (chroma < 14)
    if m.sum() > 2000:
        ca, cb = a[m].mean(), b[m].mean()
    else:
        ca, cb = a.mean(), b.mean()
    w = np.clip(L / 30, 0, 1)  # khong doi mau vung den sau
    a = a - 0.85 * ca * w
    b = b - 0.85 * cb * w
    # 2) phoi sang: keo diem den / diem trang, nang trung tinh nhe
    lo, hi = np.percentile(L, 0.5), np.percentile(L, 99.7)
    Ln = np.clip((L - lo) / max(hi - lo, 1) * 96 + 1, 0, 100)
    x = Ln / 100
    x = x ** 0.85                                       # nang vung giua
    x = x + 0.12 * (x - x * x) * (2 * x - 1) * 2       # S-curve nhe
    Ln = np.clip(x * 100, 0, 100)
    # 3) tuong phan cuc bo (lam ro khoi, panel line)
    L8 = (Ln * 2.55).astype(np.uint8)
    cl = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8)).apply(L8).astype(np.float32) / 2.55
    Ln = 0.6 * Ln + 0.4 * cl
    # 4) lam net vua phai tren kenh sang
    blur = cv2.GaussianBlur(Ln, (0, 0), 1.6)
    Ln = np.clip(Ln + 0.7 * (Ln - blur), 0, 100)
    # 5) mau dam hon chut
    a, b = a * 1.08, b * 1.08
    out = np.stack([Ln * 2.55, a + 128, b + 128], -1)
    return cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)


def apply_lut(src, dst, lut):
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-vf",
                    f"lut3d=file={os.path.basename(lut)}:interp=tetrahedral", "-q:v", "2", dst],
                   cwd=PRESET, check=True)


def process(path):
    name = os.path.splitext(os.path.basename(path))[0]
    od = os.path.join(OUT, name)
    os.makedirs(od, exist_ok=True)
    if path.lower().endswith(".dng"):
        rgb = develop_raw(path)
        goc_view = os.path.join(od, f"{name}_RAW_rua_tho.jpg")
        Image.fromarray(rgb).save(goc_view, quality=95)
    else:
        rgb = np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB"))
        goc_view = path
    base = base_correct(rgb)
    base_path = os.path.join(od, f"{name}_0_co_ban.jpg")
    Image.fromarray(base).save(base_path, quality=95)
    results = [("Goc", goc_view), ("Co ban", base_path)]
    for lut in sorted(glob.glob(os.path.join(PRESET, "*.cube"))):
        tag = os.path.basename(lut)[4:-5]
        dst = os.path.join(od, f"{name}_{tag}.jpg")
        apply_lut(base_path, dst, lut)
        results.append((tag, dst))
    # bang so sanh
    W = 360
    cells = []
    for tag, p in results:
        t = Image.open(p).convert("RGB")
        t.thumbnail((W, W * 2))
        cells.append((tag, t))
    H = max(c[1].height for c in cells)
    cols = 4
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (W + 6), rows * (H + 28)), (25, 25, 25))
    dr = ImageDraw.Draw(sheet)
    for i, (tag, t) in enumerate(cells):
        x, y = (i % cols) * (W + 6), (i // cols) * (H + 28)
        sheet.paste(t, (x, y + 26))
        dr.text((x + 6, y + 8), tag, fill=(255, 230, 0))
    sp = os.path.join(od, f"{name}_SO_SANH.jpg")
    sheet.save(sp, quality=90)
    return sp


if __name__ == "__main__":
    files = [os.path.join(GOC, f) for f in sys.argv[1:]] or \
            [p for p in sorted(glob.glob(os.path.join(GOC, "*"))) if p.lower().endswith(EXT)]
    for f in files:
        print(process(f))
