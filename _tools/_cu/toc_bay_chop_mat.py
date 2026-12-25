"""ANH DONG SLOW MOTION - toc bay cham + mat chop + zoom day vao cham, lap lien tuc.

Cach dung:
  python _tools/toc_bay_chop_mat.py <anh> [--ten toc_bay_chop_mat] [--giay 6] [--fps 24]
Ket qua: ket qua/gif/<ten>.gif + <ten>.mp4. Khung hinh trung gian: _work/anh_dong_<ten>/frames
Cau hinh vung mat / tam mat o phan CAU HINH ben duoi (dang canh cho anh 640x640 toc xanh).
"""
import os, math, argparse, subprocess, shutil
import numpy as np
from PIL import Image, ImageFilter
import imageio_ffmpeg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ff = imageio_ffmpeg.get_ffmpeg_exe()

ap = argparse.ArgumentParser()
ap.add_argument("anh")
ap.add_argument("--ten", default="toc_bay_chop_mat")
ap.add_argument("--giay", type=float, default=6.0)
ap.add_argument("--fps", type=int, default=24)
args = ap.parse_args()

# ---------------- CAU HINH (toa do theo anh goc 640x640) ----------------
# Moi mat: duong bien tren (mep long trang / day mi) va duoi, dang [(x, y), ...] chung diem dau-cuoi.
# 'day_mi': do day mi tren goc can xoa khi chop (px), 'net': do day duong mi ve lai.
MAT = [dict(tren=[(178, 254), (183, 240), (190, 230), (200, 225), (212, 222), (225, 222), (237, 224), (244, 230), (248, 245)],
            duoi=[(178, 254), (185, 262), (195, 270), (210, 276), (225, 277), (238, 274), (244, 266), (248, 245)],
            day_mi=1, net=3.0),
       dict(tren=[(386, 240), (390, 220), (397, 210), (415, 205), (435, 205), (450, 211), (458, 220), (464, 235)],
            duoi=[(386, 240), (392, 256), (405, 264), (420, 266), (435, 264), (450, 256), (458, 246), (464, 235)],
            day_mi=7, net=5.0)]
TAM_MAT = (320, 300)           # tam khuon mat (goc toc)
MAT_RX, MAT_RY = 165, 150      # vung mat duoc giu yen (elip)
BIEN_DO_TOC = 9.0              # px o ngon toc
CHOP = [(1.6, 0.30, 0.10, 0.45), (4.3, 0.26, 0.06, 0.40)]  # (giay bat dau, nham, giu, mo)
ZOOM = 0.05                    # zoom day vao toi da (5%)
# -------------------------------------------------------------------------

OUT = os.path.join(ROOT, "_work", "anh_dong_" + args.ten, "frames")
KQ = os.path.join(ROOT, "ket qua", "gif")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT); os.makedirs(KQ, exist_ok=True)

img = np.array(Image.open(args.anh).convert("RGB")).astype(np.float32)
H, W = img.shape[:2]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
R, G, B = img[..., 0], img[..., 1], img[..., 2]


def blur(m, r):
    return np.array(Image.fromarray(np.clip(m * 255, 0, 255).astype(np.uint8))
                    .filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255


def dilate(m, k):
    return np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(k))) > 127


def sample(src, mx, my):
    mx = np.clip(mx, 0, W - 1.001); my = np.clip(my, 0, H - 1.001)
    x0 = mx.astype(np.int32); y0 = my.astype(np.int32)
    fx = (mx - x0)[..., None]; fy = (my - y0)[..., None]
    a = src[y0, x0]; b = src[y0, x0 + 1]; c = src[y0 + 1, x0]; d = src[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


# ---------------- 1. Mat: mi tren truot xuong theo duong cong canh tay ----------------
from PIL import ImageDraw
hair = (B > R + 45) & (B > 150)                      # toc xanh
hair_keep = dilate(hair, 5)
skin_col = np.median(img[(R > 215) & (G > 165) & (G < 195) & (B > 165) & (B < 195)
                         & (np.abs(xx - TAM_MAT[0]) < 120) & (yy > 180) & (yy < 330)], axis=0)
LASH_COL = (48, 18, 26)
SS = 4  # ve sieu mau cho net muot

eyes = []
for e in MAT:
    xs = np.arange(e["tren"][0][0], e["tren"][-1][0] + 0.01, 0.5)
    top = np.interp(xs, *zip(*e["tren"]))
    bot = np.interp(xs, *zip(*e["duoi"]))
    u = (xs - xs[0]) / (xs[-1] - xs[0])
    taper = np.sin(np.pi * u) ** 0.6                  # mong o hai khoe mat
    bx0, by0 = int(xs[0]) - 12, int(top.min()) - e["day_mi"] - 10
    bx1, by1 = int(xs[-1]) + 12, int(bot.max()) + 12
    # mau da lay ngay quanh mat nay (khop sac do hon mau da chung)
    sk = img[by0:by1, bx0:bx1]
    sr, sg, sb = sk[..., 0], sk[..., 1], sk[..., 2]
    sel = (sr > 210) & (sg > 160) & (sg < 196) & (sb > 160) & (sb < 196) & ~hair[by0:by1, bx0:bx1]
    col = np.median(sk[sel], axis=0) if sel.sum() > 30 else skin_col
    print("mau da quanh mat:", col)
    eyes.append(dict(xs=xs, top=top, bot=bot, taper=taper, box=(bx0, by0, bx1, by1), skin=col, **e))


# 'mi nham' duoc va bang inpaint tu vung da xung quanh -> mau da lien mach, khong lo mang
import cv2
eye_full = np.zeros((H, W), np.uint8)
for e in eyes:
    pts = np.array([(x, y - e["day_mi"] * t - 2) for x, y, t in zip(e["xs"], e["top"], e["taper"])] +
                   [(x, y + 2) for x, y in zip(e["xs"][::-1], e["bot"][::-1])], np.int32)
    cv2.fillPoly(eye_full, [pts], 255)
eye_full = cv2.dilate(eye_full, np.ones((5, 5), np.uint8))
# mau da mi = mat phang mau (bac 2) noi suy tu cac pixel da quanh mat, khong lay toc / net den
skin_like = (R > 200) & (G > 150) & (G < 197) & (B > 150) & (B < 200) & (np.abs(G - B) < 22) & (R - B > 25)
lid_plate = img.copy()
for e in eyes:
    bx0, by0, bx1, by1 = e["box"]
    X0, Y0, X1, Y1 = bx0 - 12, by0 - 12, bx1 + 12, by1 + 12
    sel = skin_like[Y0:Y1, X0:X1] & (eye_full[Y0:Y1, X0:X1] == 0)
    py, px = np.nonzero(sel)
    u, v = px / 50.0, py / 50.0
    A = np.stack([np.ones_like(u), u, v, u * u, v * v, u * v], 1)
    coef, *_ = np.linalg.lstsq(A, img[Y0:Y1, X0:X1][sel], rcond=None)
    gy, gx = np.mgrid[0:Y1 - Y0, 0:X1 - X0] / 50.0
    Ag = np.stack([np.ones_like(gx), gx, gy, gx * gx, gy * gy, gx * gy], -1)
    fit = Ag @ coef
    m = eye_full[Y0:Y1, X0:X1, None] > 0
    lid_plate[Y0:Y1, X0:X1] = np.where(m, fit, lid_plate[Y0:Y1, X0:X1])


def blink(frame, c):
    """c = 0 mo, 1 nham."""
    if c <= 0.001:
        return frame
    out = frame.copy()
    for e in eyes:
        xs, top, bot, taper = e["xs"], e["top"], e["bot"], e["taper"]
        bx0, by0, bx1, by1 = e["box"]
        w, h = (bx1 - bx0) * SS, (by1 - by0) * SS
        edge = top + c * (bot - top)
        up = top - e["day_mi"] * taper - 1.5
        P = lambda X, Y: [((x - bx0) * SS, (y - by0) * SS) for x, y in zip(X, Y)]
        m_skin = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m_skin).polygon(P(xs, up) + P(xs[::-1], edge[::-1]), fill=255)
        m_line = Image.new("L", (w, h), 0)
        dl = ImageDraw.Draw(m_line)
        th = e["net"] * (0.6 + 0.4 * c)
        pts = P(xs, edge)
        for i in range(len(pts) - 1):           # net day giua, mong hai dau
            r_ = max(0.25, th * taper[i] ** 2.2) * SS / 2   # khoe mat mong dan -> khong bi gay
            dl.line([pts[i], pts[i + 1]], fill=255, width=int(2 * r_) + 1)
            dl.ellipse([pts[i][0] - r_, pts[i][1] - r_, pts[i][0] + r_, pts[i][1] + r_], fill=255)
        ms = np.array(m_skin.resize((bx1 - bx0, by1 - by0), Image.LANCZOS)
                      .filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.3))
                      ).astype(np.float32)[..., None] / 255   # noi 2px che het vien trang
        ml = np.array(m_line.resize((bx1 - bx0, by1 - by0), Image.LANCZOS)).astype(np.float32)[..., None] / 255
        reg = out[by0:by1, bx0:bx1]
        # da mi hoi toi o sat mep mi cho co khoi
        shade = np.clip(1 - (edge.max() - yy[by0:by1, bx0:bx1, None] + 0) / 30, 0, 1) * 0.06
        lid = lid_plate[by0:by1, bx0:bx1] * (1 - shade)
        reg = reg * (1 - ms) + lid * ms
        reg = reg * (1 - ml) + np.array(LASH_COL, np.float32) * ml
        keep = hair_keep[by0:by1, bx0:bx1, None]       # toc nam tren mat giu nguyen
        out[by0:by1, bx0:bx1] = np.where(keep, out[by0:by1, bx0:bx1], reg)
    return out


# ---------------- 2. Toc: ban do do dich chuyen ----------------
dx0, dy0 = xx - TAM_MAT[0], yy - TAM_MAT[1]
r = np.hypot(dx0, dy0) + 1e-3
theta = np.arctan2(dy0, dx0)
hair_zone = blur(dilate(hair, 11), 6)
face = ((dx0 / MAT_RX) ** 2 + ((yy - 270) / MAT_RY) ** 2) < 1
face_soft = blur(face.astype(np.float32), 18)
for x0, y0, x1, y1 in [e["box"] for e in eyes]:   # giu mat yen tuyet doi
    face_soft[y0 - 15:y1 + 10, x0 - 10:x1 + 10] = 1
face_soft = blur(np.clip(face_soft, 0, 1), 4)
weight = hair_zone * np.clip((r - 90) / 220, 0, 1) ** 1.2 * (1 - 0.85 * face_soft)
weight = np.maximum(weight, hair_zone * 0.12 * (1 - face_soft))  # mai toc rung nhe
# huong tiep tuyen (cac ngon toc lac qua lai quanh dau)
tx, ty = -np.sin(theta), np.cos(theta)


def ease(u):
    return 0.5 - 0.5 * math.cos(math.pi * min(max(u, 0), 1))


N = int(round(args.giay * args.fps))
for f in range(N):
    s = f / args.fps
    ph = 2 * math.pi * f / N          # 1 vong lap = toan bo video -> cham, muot
    # toc: 2 song cham chong nhau, lech pha theo goc -> tung chum toc bay khac nhau
    wave = (np.sin(2 * ph + 2.5 * theta - r / 55) * 0.75 + np.sin(3 * ph - 4 * theta + r / 90 + 1.3) * 0.35)
    gust = 0.8 + 0.2 * math.sin(ph)
    amp = BIEN_DO_TOC * gust * weight * wave
    lift = 2.5 * weight * (0.5 + 0.5 * np.sin(2 * ph + theta * 1.5))     # phong ra ngoai nhe
    mx = xx - amp * tx - lift * dx0 / r
    my = yy - amp * ty - lift * dy0 / r
    frame = sample(img, mx, my)

    # chop mat (cham, kieu slow motion)
    c = 0.0
    for t0, close, hold, open_ in CHOP:
        if t0 <= s < t0 + close:
            c = ease((s - t0) / close)
        elif t0 + close <= s < t0 + close + hold:
            c = 1.0
        elif t0 + close + hold <= s < t0 + close + hold + open_:
            c = 1 - ease((s - t0 - close - hold) / open_)
    frame = blink(frame, c)

    # zoom day vao cham roi lui ra (vong lap kin)
    z = 1 + ZOOM * (0.5 - 0.5 * math.cos(ph))
    cx, cy = TAM_MAT[0], TAM_MAT[1] - 40
    frame = sample(frame, cx + (xx - cx) / z, cy + (yy - cy) / z)

    Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8)).save(os.path.join(OUT, f"f{f:03d}.png"))
print("frames:", N)

seq = os.path.join(OUT, "f%03d.png")
gif = os.path.join(KQ, args.ten + ".gif")
mp4 = os.path.join(KQ, args.ten + ".mp4")
subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(args.fps), "-i", seq,
                "-vf", "scale=480:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=full[p];"
                       "[b][p]paletteuse=dither=sierra2_4a", "-loop", "0", gif], check=True)
subprocess.run([ff, "-y", "-loglevel", "error", "-stream_loop", "1", "-framerate", str(args.fps), "-i", seq,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", mp4], check=True)
print("xong:", gif, "|", mp4)
