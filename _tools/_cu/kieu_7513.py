"""Dung video theo mau SnapTik.Net_7513069741175573790.mp4 (21.1s, 140 BPM).
Cau truc mau:
  0-0.6s   can mat -> lia nhanh
  0.6-3.2  3 canh toan than, cat thang dung beat (chop trang o 2.33)
  3.2-5.7  canh nhom: tat den (bong toi) -> bat den -> chu tieu de 2 dong + chu duoi
  5.73     bong bong kinh -> doan cat nhanh moi beat (0.43s), co ong ngam o 7.47, bong kinh o 12.6,
           chop trang o 10.9 va 14.3
  17.73-   canh ket: phong xanh -> nhap nhay sang phong am (vang) + tieu de lai
Moi canh: zoom day vao cham. Giu nen goc (chi doi nen khi nguoi dung yeu cau: dat ten kieu nen vao cot nen).
Cach dung: python kieu_7513.py [ten_ra.mp4]
"""
import os, sys, hashlib, subprocess
import numpy as np
import cv2
from PIL import Image, ImageOps, ImageDraw, ImageFont, ImageFilter

import transitions as TL
import lam_net as LN
import doi_nen as DN
from beat_edit2 import crop_916, kenburns, audio_filter
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1080, 1920, 30
ROOT = r"G:\anh mo hinh"
SRC = os.path.join(ROOT, "anh lam edit")
MAU = os.path.join(ROOT, "mau video", "1 edit mo hinh", "SnapTik.Net_7513069741175573790.mp4")
CACHE = os.path.join(ROOT, "_work", "nen_cache")
TOTAL = 21.13
FILES = sorted(os.listdir(SRC))

TITLE1, TITLE2 = "NEKO", "MAID"
SUB_SMALL, SUB_BIG = "TACTICAL MAID", "Neko & School Girl"

# (bat dau, anh #, cx, cy, zoom, nen)  - toa do theo anh goc
SHOTS = [
    (0.00, 31, .36, .22, 1.7, None),
    (0.60, 15, .50, .50, 1.0, None),
    (1.43, 27, .50, .50, 1.0, None),
    (2.33, 11, .50, .50, 1.0, None),
    (3.23, 13, .50, .50, 1.0, None),     # nhom + tat/bat den + tieu de
    (5.73, 16, .27, .40, 2.3, None),
    (6.17, 10, .50, .50, 1.15, None),
    (6.60, 18, .45, .35, 1.6, None),
    (7.47, 29, .62, .27, 2.0, None),
    (8.30, 25, .50, .45, 1.2, None),
    (8.73, 23, .60, .55, 1.7, None),
    (9.17, 3, .45, .30, 1.5, None),
    (9.60, 26, .42, .45, 1.8, None),
    (10.03, 8, .45, .30, 1.4, None),
    (10.90, 30, .50, .50, 1.1, None),
    (11.33, 24, .50, .45, 1.15, None),
    (11.73, 21, .45, .35, 1.5, None),
    (12.17, 7, .55, .30, 2.0, None),
    (12.60, 14, .50, .40, 1.3, None),
    (13.03, 17, .50, .30, 1.5, None),
    (13.43, 22, .50, .50, 1.1, None),
    (14.30, 6, .50, .45, 1.1, None),
    (14.73, 2, .50, .25, 1.6, None),
    (15.17, 12, .50, .55, 1.7, None),
    (15.60, 20, .55, .50, 1.8, None),
    (16.03, 9, .55, .55, 1.6, None),
    (16.47, 19, .62, .50, 1.1, None),
    (16.87, 1, .45, .30, 1.6, None),
    (17.73, 14, .50, .50, 1.05, None),
    (18.40, 14, .50, .50, 1.08, "am"),            # nhap nhay sang tong am (chinh mau, khong doi nen)
]
# chuyen canh tai diem cat (giay -> ten); con lai cat thang
TRANS = {0.60: "lia_nhanh_trai", 2.33: "chop_trang", 5.73: "bong_kinh", 7.47: "ong_ngam",
         10.90: "chop_trang", 12.60: "bong_kinh", 14.30: "chop_trang", 18.40: "chop_trang"}


def prep(idx, nen):
    """Lam net AI -> mo rong thanh 9:16 -> thay nen. Tra ve (anh PIL, ham doi toa do y)."""
    p = os.path.join(SRC, FILES[idx])
    p2 = LN.ensure(p, "that", 2)
    doi = nen not in (None, "am")          # chi doi nen khi nguoi dung yeu cau (nen = ten kieu nen)
    key = hashlib.md5(f"{p2}|{os.path.getmtime(p2)}|{nen if doi else 'goc'}|pad916|v2".encode()).hexdigest()[:12]
    os.makedirs(CACHE, exist_ok=True)
    q = os.path.join(CACHE, f"m7513_{idx}_{key}.jpg")
    im = ImageOps.exif_transpose(Image.open(p2)).convert("RGB")
    w, h = im.size
    h2 = max(h, int(round(w * 16 / 9)))
    top = int((h2 - h) * 0.6)
    if not os.path.exists(q):
        can = Image.new("RGB", (w, h2), im.getpixel((4, 4)))
        can.paste(im, (0, top))
        # dien vung mo rong bang mau mep anh (de AI tach nen de hon)
        if h2 > h:
            a = np.asarray(can).copy()
            a[:top] = np.asarray(im)[:1]
            a[top + h:] = np.asarray(im)[-1:]
            can = Image.fromarray(a)
        (DN.replace(can, nen, hoa_mau=0.3) if doi else can).save(q, quality=95)
    out = Image.open(q).convert("RGB")
    if nen == "am":                         # tong am vang cho canh ket (chi chinh mau)
        a = np.asarray(out).astype(np.float32)
        a = a * np.array([1.10, 0.96, 0.78], np.float32) * 0.92 + np.array([18, 6, 0], np.float32)
        out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return out, (lambda cy: (top + cy * h) / h2)


def text_layer(t0, t, sub=True):
    """Chu tieu de kieu mau: 2 dong chu dam trang goc tren trai (dong 2 can phai), chu co chan o duoi."""
    s = t - t0
    if s < 0:
        return None
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    f1 = ImageFont.truetype(r"C:\Windows\Fonts\seguibl.ttf", 120)
    f2 = ImageFont.truetype(r"C:\Windows\Fonts\seguibl.ttf", 76)
    x1, y1 = 70, 110
    w1 = d.textlength(TITLE1, font=f1)

    def pop(txt, font, x, y, st):
        if st < 0:
            return
        a = int(255 * min(1, st / 0.08))
        sw = max(2, font.size // 30)       # vien toi mo: doc duoc ca tren nen trang
        d.text((x + 3, y + 4), txt, font=font, fill=(0, 0, 0, int(a * 0.45)), stroke_width=sw,
               stroke_fill=(0, 0, 0, int(a * 0.45)))
        d.text((x, y), txt, font=font, fill=(255, 255, 255, a), stroke_width=sw, stroke_fill=(20, 24, 40, int(a * 0.55)))
    pop(TITLE1, f1, x1, y1, s)
    w2 = d.textlength(TITLE2, font=f2)
    pop(TITLE2, f2, x1 + w1 - w2, y1 + 128, s - 0.45)
    if sub:
        fs = ImageFont.truetype(r"C:\Windows\Fonts\georgiab.ttf", 46)
        fb = ImageFont.truetype(r"C:\Windows\Fonts\georgiab.ttf", 96)
        for txt, font, y in ((SUB_SMALL, fs, int(H * 0.78)), (SUB_BIG, fb, int(H * 0.78) + 62)):
            tw = d.textlength(txt, font=font)
            pop(txt, font, (W - tw) / 2, y, s)
    rgba = np.asarray(ov).astype(np.float32)
    return rgba[..., :3], rgba[..., 3:] / 255


def main(out):
    starts = [s[0] for s in SHOTS] + [TOTAL]
    print("Chuan bi anh (lam net + thay nen)...", flush=True)
    bigs = []
    for i, (t0, idx, cx, cy, z, nen) in enumerate(SHOTS):
        im, ymap = prep(idx, nen)
        bigs.append(crop_916(im, cx, ymap(cy), z, margin=1.08))
        print(f"  canh {i + 1}/{len(SHOTS)} anh #{idx}", flush=True)
    halves = {}
    for c, nm in TRANS.items():
        k = starts.index(c)
        halves[k] = min(TL.LIB[nm][1], 0.8 * min(starts[k] - starts[k - 1], starts[k + 1] - starts[k])) / 2

    def shot_frame(j, t):
        q = np.clip((t - starts[j]) / (starts[j + 1] - starts[j]), 0, 1)
        if j == len(SHOTS) - 1:                    # canh am noi tiep canh xanh: zoom lien mach
            q = np.clip((t - starts[j - 1]) / (TOTAL - starts[j - 1]), 0, 1)
        elif j == len(SHOTS) - 2:
            q = np.clip((t - starts[j]) / (TOTAL - starts[j]), 0, 1)
        return kenburns(bigs[j], q, 1)

    cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", MAU, "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-vf", "scale=out_range=tv",
           "-c:a", "aac", "-b:a", "192k", "-af", audio_filter({}, TOTAL), "-t", f"{TOTAL:.3f}",
           "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round(TOTAL * FPS))
    t_group = SHOTS[4][0]
    for f in range(n):
        t = f / FPS
        i = max(j for j in range(len(SHOTS)) if starts[j] <= t + 1e-9)
        ci = None
        if i in halves and t - starts[i] < halves[i]:
            ci = i
        elif i + 1 in halves and starts[i + 1] - t < halves[i + 1]:
            ci = i + 1
        if ci is not None:
            c, hh = starts[ci], halves[ci]
            p = (t - (c - hh)) / (2 * hh)
            frame = TL.LIB[TRANS[c]][0](shot_frame(ci - 1, c - 1e-3), shot_frame(ci, c), p)
        else:
            frame = shot_frame(i, t)
        fr = frame.astype(np.float32)
        # tat den -> bat den o canh nhom
        if t_group <= t < 3.70:
            fr = fr * 0.22 * np.array([0.7, 0.85, 1.2], np.float32)
        elif 3.70 <= t < 3.95:
            fr = fr * (1 + 0.45 * (1 - (t - 3.70) / 0.25))
        # chu tieu de: canh nhom (3.95 -> 5.73) va canh ket (tu 19.47)
        lay = None
        if 3.95 <= t < SHOTS[5][0] - 0.12:
            lay = text_layer(3.95, t, sub=True)
        elif t >= 19.47:
            lay = text_layer(19.47, t, sub=False)
        if lay is not None:
            rgb, a = lay
            fr = fr * (1 - a) + rgb * a
        if t < 0.25:
            fr *= t / 0.25
        if t > TOTAL - 0.8:
            fr *= max(0, (TOTAL - t) / 0.8)
        proc.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close(); proc.wait()
    print("Xong:", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "ket qua", "video", "NEKO_kieu_7513069741175573790.mp4"))
