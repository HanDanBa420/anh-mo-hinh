"""ANH DONG SLOW MOTION v2 - tach lop toc + va nen sau toc (LaMa) + chop mat giu nguyen mi.

Cach dung:
  python _tools/anh_dong.py <cau_hinh.json>
Cau hinh (vd _work/anh_dong_toc_cam/cau_hinh.json):
  anh, ten, giay, fps, tam_mat [x,y], mat_rx, mat_ry, bien_do_toc, zoom,
  chop: [[giay_bat_dau, nham, giu, mo], ...],
  mat: [{mi_tren: [[x,y]..] (mep tren day mi), tren: [[x,y]..] (mep duoi day mi = dinh long trang),
         duoi: [[x,y]..] (day long trang)}]  - 3 duong chung diem dau / cuoi.
Ket qua: ket qua/gif/<ten>.gif (480px) + <ten>.mp4. Trung gian + anh kiem tra: _work/anh_dong_<ten>/

Cach lam:
  1. Tach lop toc (mau cam/vang theo HSV, dong cac net vien ben trong), giu net mi mat khong bi tinh la toc.
  2. LaMa (xoa_vat.inpaint) ve lai nen phia sau phan toc se bay + ve lai da mi (vung long trang + day mi).
  3. Chop mat: day mi tren goc (giu nguyen hinh dang, do day, mau) truot xuong theo duong 'duoi';
     phan tren duoc phu da mi da va + do bong (shading) dam dan ve phia mep mi.
  4. Toc bay: lop toc bi bien dang theo song cham, dan len nen da va; mat yen.
  5. Zoom day vao cham roi lui ra -> vong lap kin.
"""
import os, sys, json, math, subprocess, shutil
import numpy as np
import cv2
from PIL import Image
import imageio_ffmpeg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "_tools"))
from xoa_vat import inpaint  # LaMa dung chung

ff = imageio_ffmpeg.get_ffmpeg_exe()
cfg = json.load(open(sys.argv[1], encoding="utf8"))
TEN = cfg["ten"]
WD = os.path.join(ROOT, "_work", "anh_dong_" + TEN)
OUT = os.path.join(WD, "frames")
KQ = os.path.join(ROOT, "ket qua", "gif")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT); os.makedirs(KQ, exist_ok=True)

src = cfg["anh"] if os.path.isabs(cfg["anh"]) else os.path.join(ROOT, cfg["anh"])
img8 = np.asarray(Image.open(src).convert("RGB")).copy()
img = img8.astype(np.float32)
H, W = img.shape[:2]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
CX, CY = cfg["tam_mat"]
FPS = cfg.get("fps", 24)
N = int(round(cfg.get("giay", 6) * FPS))


def dbg(name, arr):
    a = arr if arr.dtype == np.uint8 else np.clip(arr, 0, 255).astype(np.uint8)
    Image.fromarray(a).save(os.path.join(WD, name))


# ---------------- 1. Mat: 3 duong cong ----------------
eyes = []
eye_zone = np.zeros((H, W), np.uint8)
for e in cfg["mat"]:
    xa, xb = e["tren"][0][0], e["tren"][-1][0]
    xs = np.arange(xa, xb + 1, dtype=np.float32)
    f = lambda pts: np.interp(xs, [p[0] for p in pts], [p[1] for p in pts]).astype(np.float32)
    L, T, B = f(e["mi_tren"]), f(e["tren"]), f(e["duoi"])
    poly = np.array([(x, y) for x, y in zip(xs, L - 1)] + [(x, y) for x, y in zip(xs[::-1], B[::-1] + 1)], np.int32)
    m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [poly], 255)
    eye_zone |= m
    eyes.append(dict(xs=xs, L=L, T=T, B=B, mask=m,
                     box=(int(xa) - 6, int(L.min()) - 8, int(xb) + 7, int(B.max()) + 8)))

# ---------------- 2. Lop toc ----------------
hsv = cv2.cvtColor(img8, cv2.COLOR_RGB2HSV)
h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
orange = (h <= 24) & (s > 140) & (v > 95) & (img8[..., 1] > 30)      # toc cam (bo do bo do G~0)
orange = cv2.morphologyEx(orange.astype(np.uint8) * 255, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
closed = cv2.morphologyEx(orange, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
closed = cv2.dilate(closed, np.ones((5, 5), np.uint8))                  # an ca net vien ngoai
near_eye = cv2.dilate(eye_zone, np.ones((9, 9), np.uint8))
hair = np.where(near_eye > 0, orange, closed)                           # quanh mat chi lay dung mau toc
hair_a = cv2.GaussianBlur(hair.astype(np.float32) / 255, (0, 0), 0.8)
dbg("kt_toc.png", hair)

# trong so bay: ngon toc bay nhieu, gan mat dung yen
dx0, dy0 = xx - CX, yy - CY
r = np.hypot(dx0, dy0) + 1e-3
theta = np.arctan2(dy0, dx0)
face = (((dx0 / cfg["mat_rx"]) ** 2 + (dy0 / cfg["mat_ry"]) ** 2) < 1).astype(np.float32)
for e in eyes:
    x0, y0, x1, y1 = e["box"]
    face[y0 - 30:y1 + 20, x0 - 25:x1 + 25] = 1
face = cv2.GaussianBlur(face, (0, 0), 25)
wgt = np.clip((r - 150) / 380, 0, 1) ** 1.1 * (1 - 0.9 * face)
wgt = np.maximum(wgt, 0.10 * (1 - face))
wgt = cv2.GaussianBlur(wgt, (0, 0), 6)
AMP = cfg.get("bien_do_toc", 12.0)
# huong: tren dau lac theo tiep tuyen, hai ben toc dai lac ngang
side = np.clip(dy0 / 220, 0, 1)
ux, uy = -np.sin(theta) * (1 - side) + side, np.cos(theta) * (1 - side)
nrm = np.hypot(ux, uy) + 1e-6
ux, uy = ux / nrm, uy / nrm

# ---------------- 3. LaMa: nen sau toc + da mi ----------------
moving = ((hair > 0) & (wgt > 0.03)).astype(np.uint8) * 255
k = int(AMP * 1.6) | 1
reveal = cv2.dilate(moving, np.ones((k, k), np.uint8)) & cv2.bitwise_not(cv2.erode(moving, np.ones((k, k), np.uint8)))
lid_mask = cv2.dilate(eye_zone, np.ones((5, 5), np.uint8))
print("LaMa: va nen sau toc + da mi ...")
plate8 = inpaint(img8.copy(), np.maximum(reveal, lid_mask))
plate = img.copy()
plate[reveal > 0] = plate8[reveal > 0]                                  # chi va o vien toc se ho
# da mi = be mat mau bac 2 noi suy tu pixel DA quanh moi mat (LaMa hay ve da nhat mau long trang)
hsv_s = hsv[..., 1].astype(int)
R_, G_, B_ = img[..., 0], img[..., 1], img[..., 2]
skin_like = (R_ > 190) & (R_ >= G_) & (G_ >= B_ - 5) & (R_ - B_ > 12) & (R_ - B_ < 90) & (hsv_s < 110) & (hair == 0)
lid_skin = img.copy()
for e in eyes:
    x0, y0, x1, y1 = e["box"]
    X0, Y0, X1, Y1 = max(0, x0 - 25), max(0, y0 - 25), min(W, x1 + 25), min(H, y1 + 25)
    sel = skin_like[Y0:Y1, X0:X1] & (lid_mask[Y0:Y1, X0:X1] == 0)
    pix = img[Y0:Y1, X0:X1][sel]
    lum = pix @ np.array([0.3, 0.59, 0.11])
    bright = pix[lum >= np.percentile(lum, 55)]      # bo phan da nam trong bong toc
    col = np.median(bright, 0)
    # lap vung mi bang mang mem noi tu mau da sat vien (net den/toc o vien thay bang mau da) -> khop sang toi tung cho
    tmp = img[Y0:Y1, X0:X1].copy()
    lm = lid_mask[Y0:Y1, X0:X1]
    tmp[~skin_like[Y0:Y1, X0:X1] & (lm == 0)] = col
    # khuech tan (membrane): lap di lap lai lam mo, giu nguyen pixel da ben ngoai -> mat mau tron, khong vet
    known = (lm == 0)[..., None]
    fill = np.where(known, tmp, col).astype(np.float32)
    for it in range(400):
        fill = cv2.GaussianBlur(fill, (0, 0), 3)
        fill = np.where(known, tmp, fill)
    lid_skin[Y0:Y1, X0:X1] = np.where(lm[..., None] > 0, fill, col)
    px = bright
    print("da mi quanh mat:", np.round(col), "so diem", len(px))
dbg("kt_nen_sau_toc.png", np.where(moving[..., None] > 0, plate8, img8 // 3))
dbg("kt_da_mi.png", plate8)


# ---------------- 4. Chop mat ----------------
def band(y, a, b):
    """do phu (0..1) cua pixel y trong doan [a, b] - khu rang cua."""
    return np.clip(y - a + 0.5, 0, 1) * np.clip(b - y + 0.5, 0, 1)


def blink(fr, c):
    if c <= 0.002:
        return fr
    out = fr.copy()
    for e in eyes:
        x0, y0, x1, y1 = e["box"]
        xs = np.arange(x0, x1, dtype=np.float32)
        Lc = np.interp(xs, e["xs"], e["L"], left=np.nan, right=np.nan)
        Tc = np.interp(xs, e["xs"], e["T"], left=np.nan, right=np.nan)
        Bc = np.interp(xs, e["xs"], e["B"], left=np.nan, right=np.nan)
        ok = ~np.isnan(Lc)
        Lc, Tc, Bc = [np.nan_to_num(a, nan=-1000.0) for a in (Lc, Tc, Bc)]
        S = c * (Bc - Tc)                                   # quang duong mi tren truot xuong
        Y = yy[y0:y1, x0:x1]
        X = xx[y0:y1, x0:x1]
        reg = out[y0:y1, x0:x1]
        # da mi: tu mep tren day mi goc toi mep tren day mi moi, do bong dam dan ve phia mep mi
        a_lid = band(Y, Lc - 0.5, Lc + S) * ok
        prox = np.clip(1 - ((Lc + S) - Y) / 7.0, 0, 1) ** 1.5   # bong mong sat mep mi
        lid = lid_skin[y0:y1, x0:x1] * (1.0 - 0.07 * prox[..., None] * c)
        # mep da mi lan mem ra ngoai ~3px (vung ngoai cung mau da -> khong lo mang)
        a_lid = a_lid.astype(np.float32)
        spread = cv2.GaussianBlur(cv2.dilate(a_lid, np.ones((5, 5), np.uint8)), (0, 0), 1.6)
        a_lid = np.maximum(a_lid, spread * min(1.0, c * 4))
        reg = reg * (1 - a_lid[..., None]) + lid * a_lid[..., None]
        # nep mi mo phia tren (giu cam giac co mi khi nham)
        u = np.clip((X - e["xs"][0]) / (e["xs"][-1] - e["xs"][0]), 0, 1)
        taper = np.abs(np.sin(np.pi * u)) ** 1.2
        crease_y = Lc + 0.25 * S - 1.0
        a_cr = np.exp(-((Y - crease_y) ** 2) / (2 * 0.9 ** 2)) * taper * 0.30 * np.clip(c * 1.5 - 0.2, 0, 1) * ok
        a_cr *= (Y < Lc + S - 3)
        crease_col = np.array([150, 90, 70], np.float32)
        reg = reg * (1 - a_cr[..., None]) + crease_col * a_cr[..., None]
        # khe mat con lai duoi day mi khi gan nham -> phu da (khong lo vien long trang)
        a_under = band(Y, Tc + S - 2.5, Bc + 1.5) * ok * c ** 4
        reg = reg * (1 - a_under[..., None]) + lid * a_under[..., None]
        # day mi tren goc (giu hinh dang that) dich xuong S
        sy = (Y - S).astype(np.float32)
        lash = cv2.remap(img, X.astype(np.float32), sy, cv2.INTER_LINEAR)
        a_lash = band(Y, Lc + S, Tc + S - 1.5) * ok        # bo vien sang duoi day mi
        reg = reg * (1 - a_lash[..., None]) + lash * a_lash[..., None]
        # lam diu do net cho dong deu voi anh goc (anh goc mem)
        soft = cv2.GaussianBlur(reg.astype(np.float32), (0, 0), 0.8)
        m = cv2.GaussianBlur(np.clip(a_lid + a_lash, 0, 1).astype(np.float32), (0, 0), 2)[..., None]
        out[y0:y1, x0:x1] = reg * (1 - m) + soft * m
    return out


def ease(u):
    return 0.5 - 0.5 * math.cos(math.pi * min(max(u, 0.0), 1.0))


def closure(sec):
    for t0, cl, hold, op in cfg["chop"]:
        if t0 <= sec < t0 + cl:
            return ease((sec - t0) / cl)
        if t0 + cl <= sec < t0 + cl + hold:
            return 1.0
        if t0 + cl + hold <= sec < t0 + cl + hold + op:
            return 1 - ease((sec - t0 - cl - hold) / op)
    return 0.0


# anh kiem tra mat nham / nua nham
for cc, nm in ((0.5, "kt_mat_nua.png"), (1.0, "kt_mat_nham.png")):
    t = blink(img, cc)
    x0 = min(e["box"][0] for e in eyes) - 30; x1 = max(e["box"][2] for e in eyes) + 30
    y0 = min(e["box"][1] for e in eyes) - 30; y1 = max(e["box"][3] for e in eyes) + 30
    dbg(nm, cv2.resize(np.clip(t[y0:y1, x0:x1], 0, 255).astype(np.uint8), None, fx=2, fy=2,
                       interpolation=cv2.INTER_CUBIC))

if "--thu" in sys.argv:   # chi xuat anh kiem tra
    sys.exit("da xuat anh kiem tra kt_*.png")

# ---------------- 5. Dung khung hinh ----------------
ZOOM = cfg.get("zoom", 0.04)
for f in range(N):
    sec = f / FPS
    ph = 2 * math.pi * f / N
    wave = (np.sin(2 * ph + 2.2 * theta - r / 70) * 0.75 + np.sin(3 * ph - 3.5 * theta + r / 110 + 1.3) * 0.35)
    amp = AMP * (0.85 + 0.15 * math.sin(ph)) * wgt * wave
    lift = 0.25 * AMP * wgt * (0.5 + 0.5 * np.sin(2 * ph + theta * 1.5))
    mx = (xx - amp * ux - lift * dx0 / r).astype(np.float32)
    my = (yy - amp * uy - lift * dy0 / r).astype(np.float32)

    base = blink(plate, closure(sec))
    hair_rgb = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    a = cv2.remap(hair_a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)[..., None]
    fr = base * (1 - a) + hair_rgb * a
    # mat nam duoi toc: toc vat ngang mat van nam tren (da nam trong lop toc)

    z = 1 + ZOOM * (0.5 - 0.5 * math.cos(ph))
    zx, zy = CX, CY - 60
    fr = cv2.remap(fr.astype(np.float32), (zx + (xx - zx) / z).astype(np.float32),
                   (zy + (yy - zy) / z).astype(np.float32), cv2.INTER_CUBIC)
    Image.fromarray(np.clip(fr, 0, 255).astype(np.uint8)).save(os.path.join(OUT, f"f{f:03d}.png"))
print("frames:", N)

seq = os.path.join(OUT, "f%03d.png")
gif = os.path.join(KQ, TEN + ".gif")
mp4 = os.path.join(KQ, TEN + ".mp4")
subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", seq,
                "-vf", "scale=480:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=full[p];"
                       "[b][p]paletteuse=dither=sierra2_4a", "-loop", "0", gif], check=True)
subprocess.run([ff, "-y", "-loglevel", "error", "-stream_loop", "1", "-framerate", str(FPS), "-i", seq,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", mp4], check=True)
print("xong:", gif, "|", mp4)
