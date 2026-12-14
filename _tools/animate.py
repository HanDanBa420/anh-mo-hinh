"""ANH DONG TU ANH TINH - toc bay + chu bat len (pop-up) + ngoi sao nhap nhay.

Cach dung:
  python _tools/animate.py <anh> [--ten professional]
Ket qua: ket qua/gif/<ten>.gif + <ten>.mp4 (3 giay, lap lai). Khung hinh trung gian: _work/anh_dong_<ten>/
Luu y: toa do vung toc / chu / ngoi sao dang canh cho anh 'PROFESSIONAL' (960x916);
anh khac thi phai canh lai cac vung trong file.
"""
import sys, math, os, argparse, subprocess
import numpy as np
from PIL import Image, ImageFilter
import imageio_ffmpeg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ff = imageio_ffmpeg.get_ffmpeg_exe()

ap = argparse.ArgumentParser()
ap.add_argument("anh")
ap.add_argument("--ten", default=None, help="ten file ket qua (mac dinh = ten anh)")
args = ap.parse_args()
SRC = args.anh
TEN = args.ten or os.path.splitext(os.path.basename(SRC))[0]
OUT = os.path.join(ROOT, "_work", "anh_dong_" + TEN)
KQ = os.path.join(ROOT, "ket qua", "gif")
os.makedirs(OUT, exist_ok=True)
os.makedirs(KQ, exist_ok=True)
FPS, N = 24, 72  # 3 s loop

img = np.array(Image.open(SRC).convert("RGB")).astype(np.float32)
H, W = img.shape[:2]
PINK = np.array([255, 206, 230], np.float32)
WHITE = np.array([255, 255, 255], np.float32)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def is_bg(a):
    """White or one of the background pinks (box fill / speed lines)."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    white = (r > 245) & (g > 245) & (b > 245)
    pinks = (r > 240) & (g > 130) & (g < 225) & (b > 185) & (b < 240) & (np.abs(b - g - 30) < 30)
    return white | pinks


def dilate(mask, k=3):
    m = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(k))
    return np.array(m) > 127


def soft(m, r=4):
    return np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(r))).astype(np.float32) / 255.0


# ---------- 1. Title "PROFESSIONAL" -----------------------------------------
TY0, TY1, TX0, TX1 = 10, 190, 90, 910
title_mask = np.zeros((H, W), bool)
reg = img[TY0:TY1, TX0:TX1]
title_mask[TY0:TY1, TX0:TX1] = ~is_bg(reg)
title_mask[TY0:TY1, TX0:TX1] &= ~((yy[TY0:TY1, TX0:TX1] > 183))  # keep head top out
title_mask = dilate(title_mask, 5)
title_mask[TY1:] = False

# background guess under title: pink inside box, white outside
BOX = (85, 66, 905)  # top, left, right of pink box
in_box = (yy >= BOX[0]) & (xx >= BOX[1]) & (xx <= BOX[2])
bg_fill = np.where(in_box[..., None], PINK, WHITE)

# split title into letters: connected components of the coloured fill
from collections import deque
reg = img[TY0:TY1]
rh = TY1 - TY0
fill = title_mask[TY0:TY1] & (reg.sum(-1) > 380) & ~is_bg(reg)
lab = np.zeros(fill.shape, np.int32)
comps = []
for sy, sx in zip(*np.nonzero(fill)):
    if lab[sy, sx]:
        continue
    cid = len(comps) + 1
    q = deque([(sy, sx)]); lab[sy, sx] = cid; pts = []
    while q:
        cy, cx = q.popleft(); pts.append((cy, cx))
        for ny, nx in ((cy+1, cx), (cy-1, cx), (cy, cx+1), (cy, cx-1)):
            if 0 <= ny < rh and 0 <= nx < W and fill[ny, nx] and not lab[ny, nx]:
                lab[ny, nx] = cid; q.append((ny, nx))
    p = np.array(pts)
    comps.append((len(p), p[:, 1].min(), p[:, 1].max(), p[:, 0].min(), p[:, 0].max()))
boxes = sorted([c[1:] for c in comps if c[0] > 150], key=lambda c: c[0])
mb = []  # merge components that share most of their x-range (e.g. two-tone fill)
for bx in boxes:
    if mb:
        p = mb[-1]
        ov = min(p[1], bx[1]) - max(p[0], bx[0])
        if ov > 0.6 * min(p[1] - p[0], bx[1] - bx[0]):
            mb[-1] = (min(p[0], bx[0]), max(p[1], bx[1]), min(p[2], bx[2]), max(p[3], bx[3]))
            continue
    mb.append(bx)
ry, rx = np.mgrid[0:rh, 0:W]
dist = np.stack([np.hypot(np.clip(np.maximum(x0 - rx, rx - x1), 0, None),
                          np.clip(np.maximum(y0 - ry, ry - y1), 0, None))
                 for x0, x1, y0, y1 in mb])
letter_id = np.full((H, W), -1, np.int32)
letter_id[TY0:TY1] = np.where(title_mask[TY0:TY1], dist.argmin(0), -1)
print("title letters:", len(mb))
# ---------- 2. Katakana (white SFX on pink) + sparkle ------------------------
kata_mask = np.zeros((H, W), bool)
white = (img[..., 0] > 240) & (img[..., 1] > 240) & (img[..., 2] > 240)
kata_boxes = []  # each glyph gets its own box (x0,y0,x1,y1)
for box in [(95, 205, 215, 420),   # ド
            (175, 420, 245, 500),  # ャ
            (140, 505, 215, 570),  # ァ
            (205, 565, 265, 620),  # ァ
            (680, 595, 750, 660),  # ァ
            (755, 550, 815, 615),  # ァ
            (820, 505, 885, 575)]:  # ァ
    x0, y0, x1, y1 = box
    m = np.zeros((H, W), bool)
    m[y0:y1, x0:x1] = white[y0:y1, x0:x1]
    if m.sum() > 30:
        kata_boxes.append((box, dilate(m, 3)))
        kata_mask |= dilate(m, 3)

SP = (757, 461)  # sparkle centre
sp_r = 36
sp_mask = np.zeros((H, W), bool)
sy0, sy1, sx0, sx1 = SP[1] - sp_r, SP[1] + sp_r, SP[0] - sp_r, SP[0] + sp_r
sp_mask[sy0:sy1, sx0:sx1] = ~is_bg(img[sy0:sy1, sx0:sx1])
sp_mask = dilate(sp_mask, 3)

# clean plate: remove title, katakana, sparkle
plate = img.copy()
plate[title_mask] = bg_fill[title_mask]
plate[kata_mask] = PINK
plate[sp_mask] = PINK
# stray white SFX residue inside the box but away from the character
char_zone = ((xx > 250) & (xx < 718) & (yy > 185)) | ((xx > 165) & (xx < 835) & (yy > 585) & (yy < 805))
stray = dilate(white & in_box & (yy > 190) & (yy < 850) & ~char_zone, 3)
plate[stray] = PINK


def layer(mask):
    rgba = np.zeros((H, W, 4), np.float32)
    rgba[..., :3] = img
    rgba[..., 3] = mask * 255
    return Image.fromarray(rgba.astype(np.uint8))


title_layers = []
for i in range(len(mb)):
    m = letter_id == i
    ys, xs = np.nonzero(m)
    bx0, by0, bx1, by1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    title_layers.append((layer(m).crop((bx0, by0, bx1, by1)), bx0, by0))
kata_layers = []
for (x0, y0, x1, y1), m in kata_boxes:
    kata_layers.append((layer(m).crop((x0 - 3, y0 - 3, x1 + 3, y1 + 3)), x0 - 3, y0 - 3))
sp_layer = layer(sp_mask).crop((sx0, sy0, sx1, sy1))

# ---------- 3. Hair sway weight map -------------------------------------------
hw = np.zeros((H, W), np.float32)
# left strand (beside headphone, down to the gun)
hw += soft((xx > 248) & (xx < 352) & (yy > 360) & (yy < 640), 14) * np.clip((yy - 360) / 220, 0, 1)
# right strand
hw += soft((xx > 590) & (xx < 712) & (yy > 360) & (yy < 600), 14) * np.clip((yy - 360) / 200, 0, 1)
# fringe/bangs: very slight
hw += soft((xx > 330) & (xx < 680) & (yy > 230) & (yy < 330), 20) * 0.18
# protect face, gun, body centre
protect = soft(((xx - 505) ** 2 / 150 ** 2 + (yy - 420) ** 2 / 110 ** 2) < 1, 10)
protect = np.maximum(protect, soft((yy > 600) & (xx > 170) & (xx < 830) & (yy < 800), 10))
protect = np.maximum(protect, soft((xx > 355) & (xx < 600) & (yy > 500), 10))
hw = np.clip(hw, 0, 1) * (1 - protect)


def sample(src, mx, my):
    """bilinear sampling src at float coords."""
    mx = np.clip(mx, 0, W - 1.001)
    my = np.clip(my, 0, H - 1.001)
    x0 = mx.astype(np.int32); y0 = my.astype(np.int32)
    fx = (mx - x0)[..., None]; fy = (my - y0)[..., None]
    a = src[y0, x0]; b = src[y0, x0 + 1]; c = src[y0 + 1, x0]; d = src[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def ease_back(t, s=2.2):
    t = min(max(t, 0), 1) - 1
    return t * t * ((s + 1) * t + s) + 1


def paste_scaled(canvas, L, ox, oy, scale, rot=0.0, dy=0.0, alpha=1.0):
    if scale <= 0.02 or alpha <= 0:
        return
    w, h = L.size
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    S = L.resize((nw, nh), Image.BICUBIC)
    if rot:
        S = S.rotate(rot, Image.BICUBIC, expand=True)
    if alpha < 1:
        a = S.getchannel("A").point(lambda v: int(v * alpha))
        S.putalpha(a)
    cx, cy = ox + w / 2, oy + h / 2 + dy
    canvas.alpha_composite(S, (int(cx - S.size[0] / 2), int(cy - S.size[1] / 2)))


frames = []
for f in range(N):
    t = f / N
    ph = 2 * math.pi * t * 2  # two sway cycles per loop
    # hair: travelling sine wave, amplitude grows down the strand
    dx = hw * (7.0 * np.sin(ph - yy / 70.0) + 2.0 * np.sin(2 * ph - yy / 33.0))
    dy = hw * 1.5 * np.sin(ph - yy / 90.0 + 1.0)
    frame = sample(plate, xx - dx, yy - dy)
    canvas = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8)).convert("RGBA")

    # title letters pop in one by one, then bob in a wave
    for i, (L, ox, oy) in enumerate(title_layers):
        start = 2 + i * 2
        k = (f - start) / 8.0
        if f < start:
            continue
        sc = ease_back(k) if k < 1 else 1.0
        bob = -5 * math.sin(2 * math.pi * (f - 30) / 24 - i * 0.6) if f > 30 else 0
        wob = 8 * (1 - min(k, 1)) * (1 if i % 2 else -1)
        paste_scaled(canvas, L, ox, oy, sc, rot=wob, dy=bob)

    # katakana SFX pop after title, then pulse
    for j, (L, ox, oy) in enumerate(kata_layers):
        start = 20 + j * 3
        if f < start:
            continue
        k = (f - start) / 7.0
        sc = ease_back(k, 3.0) if k < 1 else 1 + 0.06 * math.sin(2 * math.pi * f / 12 + j)
        paste_scaled(canvas, L, ox, oy, sc)

    # sparkle twinkle
    tw = 1.0 + 0.22 * math.sin(2 * math.pi * f / 18)
    paste_scaled(canvas, sp_layer, sx0, sy0, tw, rot=15 * math.sin(2 * math.pi * f / 36))

    frames.append(canvas.convert("RGB"))
    frames[-1].save(os.path.join(OUT, f"f{f:03d}.png"))

Image.fromarray(plate.astype(np.uint8)).save(os.path.join(OUT, "nen_sach.png"))
print("frames:", len(frames))

# ---------- 4. Xuat GIF + MP4 ---------------------------------------------------
seq = os.path.join(OUT, "f%03d.png")
gif = os.path.join(KQ, TEN + ".gif")
mp4 = os.path.join(KQ, TEN + ".mp4")
subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", seq,
                "-vf", "split[a][b];[a]palettegen=max_colors=128:stats_mode=full[p];"
                       "[b][p]paletteuse=dither=bayer:bayer_scale=4",
                "-loop", "0", gif], check=True)
subprocess.run([ff, "-y", "-loglevel", "error", "-stream_loop", "2", "-framerate", str(FPS), "-i", seq,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", mp4], check=True)
print("xong:", gif, "|", mp4)
