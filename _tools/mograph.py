"""Motion graphic cho anh mo hinh.

1) MAT SANG (Gundam / figure):
    eye_glow(rgb, eyes, mau, muc, streak) -> rgb       eyes = [(x, y, r), ...] (pixel tren anh)
    eye_level(t)                                       -> do sang theo thoi gian: tat -> chop 2 lan -> bung sang
    python mograph.py mat <anh> --mat "x,y,r;x,y,r" [--mau #7dff5a] [--toi 0.5] [--ra out.jpg]

2) CANH MO DAU (poster chuyen dong, 9:16):
    intro_frames(img, lines, phu, dur, ...) -> generator khung RGB 1080x1920
      - mo hinh tach nen, nen + mo hinh zoom lech toc do (2.5D, mo hinh noi khoi)
      - chu lon nam SAU mo hinh truot len tung chu, chu de len nguoi -> vien ve dan
      - vet sang quet qua chu, chu phu gian ra, mat sang bung len (neu co toa do mat)
    python mograph.py intro <anh> "TOKIWA|KAZUNE" --phu "RA-02" [--mat ...] [--dai 3] [--ra out.mp4]
"""
import os, sys, math, argparse, subprocess
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
import cv2
from PIL import Image, ImageOps
import chu_sau as CS

W, H, FPS = 1080, 1920, 30


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


# ===================================================================== MAT SANG
def eye_glow(rgb, eyes, mau="#7dff5a", muc=1.0, streak=1.0):
    """Cong anh sang vao mat: loi trang nong + quang mau + bloom rong + vet loe ngang (anamorphic)."""
    if muc <= 0.001 or not eyes:
        return rgb
    h, w = rgb.shape[:2]
    col = hexrgb(mau) / 255
    acc = np.zeros((h, w, 3), np.float32)
    for (x, y, r) in eyes:
        r = max(2.0, float(r))
        R = int(r * 16)
        x0, x1 = int(max(0, x - R)), int(min(w, x + R))
        y0, y1 = int(max(0, y - R)), int(min(h, y + R))
        if x1 <= x0 or y1 <= y0:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx, dy = (xx - x) / r, (yy - y) / r
        d2 = dx * dx + dy * dy
        core = np.exp(-d2 / 0.35)                          # loi
        inner = np.exp(-d2 / 2.2)                          # quang sat mat
        bloom = np.exp(-d2 / 30.0) * 0.45                  # vang sang rong
        st = np.exp(-(dy * dy) / 0.10) * np.exp(-np.abs(dx) / 5.5) * 0.9 * streak   # vet ngang
        st2 = np.exp(-(dx * dx) / 0.08) * np.exp(-np.abs(dy) / 1.8) * 0.25 * streak  # vet doc ngan
        a = acc[y0:y1, x0:x1]
        a += (core * 1.6)[..., None] * (0.55 + 0.45 * col)        # loi gan trang
        a += (inner + bloom + st + st2)[..., None] * col
    acc *= muc
    f = rgb.astype(np.float32) / 255
    out = 1 - (1 - f) * np.exp(-acc * 1.25)                      # cong kieu "screen" mem, khong chay trang
    return np.clip(out * 255, 0, 255).astype(np.uint8)


def eye_level(t, t_on=0.0):
    """0 truoc t_on; chop 2 lan (nhu den khoi dong); roi bung len 1.35 va dung o 1.0, tho nhe."""
    s = t - t_on
    if s < 0:
        return 0.0
    if s < 0.08:
        return 0.7
    if s < 0.16:
        return 0.05
    if s < 0.22:
        return 0.9
    if s < 0.32:
        return 0.1
    if s < 0.55:
        return 0.1 + 1.25 * ((s - 0.32) / 0.23) ** 0.6
    return 1.0 + 0.35 * math.exp(-(s - 0.55) * 5) + 0.06 * math.sin(s * 7)


def darken(rgb, mask, nen=0.45, vat=0.85):
    """Lam toi nen (va toi nhe mo hinh) de mat sang noi bat."""
    k = (mask[..., None] * vat + (1 - mask[..., None]) * nen) if mask is not None else nen
    return (rgb.astype(np.float32) * k).astype(np.uint8)


# ===================================================================== CANH MO DAU
def _cover(img, mask, cx, cy, margin=1.12):
    """Cat 9:16 quanh (cx, cy) lon hon khung margin lan (de zoom/lia). Tra ve rgb, mask, ham doi toa do."""
    iw, ih = img.size
    ch = min(ih, iw * 16 / 9)
    cw = ch * 9 / 16
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
    BW, BH = int(W * margin), int(H * margin)
    rgb = np.asarray(img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((BW, BH), Image.LANCZOS))
    m = cv2.resize(mask[int(y0):int(y0 + ch), int(x0):int(x0 + cw)], (BW, BH), interpolation=cv2.INTER_LINEAR)
    sc = BW / cw
    return rgb, m, (lambda x, y: ((x - x0) * sc, (y - y0) * sc)), sc


def _zoom(a, s, center, out_wh, interp=cv2.INTER_LINEAR):
    """Phong a theo ti le s quanh center roi cat out_wh o giua."""
    bh, bw = a.shape[:2]
    M = np.float32([[s, 0, out_wh[0] / 2 - s * center[0]], [0, s, out_wh[1] / 2 - s * center[1]]])
    return cv2.warpAffine(a, M, out_wh, flags=interp, borderMode=cv2.BORDER_REFLECT)


def ease_out(p):
    p = min(max(p, 0), 1)
    return 1 - (1 - p) ** 3


def back_out(p, s=1.6):
    p = min(max(p, 0), 1) - 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


def intro_frames(img, lines, phu="", dur=3.0, mau="tu_dong", font="bodoni", bo_cuc="tu_dong",
                 eyes=None, mau_mat="#7dff5a", toi_nen=0.0, cx=0.5, cy=0.5, mask=None, start_t=0.0):
    """Sinh khung canh mo dau. eyes: toa do tren anh goc (x, y, r)."""
    img = img.convert("RGB")
    if mask is None:
        mask = CS.cutout(img)
    rgb, m, to_c, sc = _cover(img, mask, cx, cy)
    BH, BW = rgb.shape[:2]
    # nen khong co mo hinh (va lap lo) de lia 2.5D khong bi lap vien
    small = cv2.resize(rgb, (BW // 4, BH // 4))
    hole = (cv2.resize(m, (BW // 4, BH // 4)) > 0.2).astype(np.uint8)
    hole = cv2.dilate(hole, np.ones((9, 9), np.uint8))
    bg = cv2.inpaint(small, hole, 6, cv2.INPAINT_TELEA)
    bg = cv2.GaussianBlur(cv2.resize(bg, (BW, BH), interpolation=cv2.INTER_CUBIC), (0, 0), 3)
    hard = (cv2.resize(m, (BW // 4, BH // 4)) > 0.2)
    bg = np.where(cv2.resize(hard.astype(np.uint8), (BW, BH))[..., None] > 0, bg, rgb)
    if toi_nen:
        bg = (bg.astype(np.float32) * (1 - toi_nen)).astype(np.uint8)
    lay = CS.render(Image.fromarray(rgb), m, lines, phu, bo_cuc, mau, font, tra_lop=True)
    items = lay["items"]
    order = sorted(range(len(items)), key=lambda i: items[i]["thu_tu"])
    eyes_c = [(*to_c(x, y), r * sc) for (x, y, r) in (eyes or [])]
    ctr = (BW / 2, BH / 2)
    n = int(round(dur * FPS))
    col = np.array(lay["mau"], np.float32)
    for f in range(n):
        t = f / FPS
        q = t / dur
        # camera: nen zoom cham, mo hinh zoom nhanh hon -> noi khoi
        s_bg = 1 / 1.12 * (1.0 + 0.035 * ease_out(q))
        s_fg = 1 / 1.12 * (1.0 + 0.075 * ease_out(q))
        fill = np.zeros((BH, BW), np.float32)
        stroke = np.zeros((BH, BW), np.float32)
        for k, i in enumerate(order):
            it = items[i]
            if it["kieu"] == "dac":
                p = (t - 0.15 - k * 0.045) / 0.45
                if p <= 0:
                    continue
                CS._paste(fill, it, a=min(1.0, p * 1.6), dy=(1 - back_out(p)) * it["m"].shape[0] * 0.9)
            else:
                p = (t - 0.75 - k * 0.04) / 0.35
                if p <= 0:
                    continue
                # vien ve dan tu trai sang phai
                cut = it.copy()
                wpx = max(1, int(it["m"].shape[1] * min(1.0, p)))
                mm = np.zeros_like(it["m"])
                mm[:, :wpx] = it["m"][:, :wpx]
                cut["m"] = mm
                CS._paste(stroke, cut)
        # vet sang quet qua chu dac (t ~ 1.4s)
        sw = (t - 1.35) / 0.5
        if 0 < sw < 1:
            yy, xx = np.mgrid[0:BH:4, 0:BW:4]
            band = np.exp(-(((xx + yy * 0.5) / (BW * 1.5) - sw) / 0.05) ** 2).astype(np.float32)
            band = cv2.resize(band, (BW, BH))
        else:
            band = None
        bgz = _zoom(bg, s_bg, ctr, (W, H))
        fgz = _zoom(rgb, s_fg, ctr, (W, H))
        mz = _zoom(m, s_fg, ctr, (W, H))[..., None]
        fz = _zoom(fill, s_bg, ctr, (W, H))[..., None]
        stz = _zoom(stroke, s_fg, ctr, (W, H))[..., None]
        out = bgz.astype(np.float32)
        tcol = col if band is None else col + (255 - col) * _zoom(band, s_bg, ctr, (W, H))[..., None] * 0.8
        out = out * (1 - fz) + tcol * fz
        out = out * (1 - mz) + fgz.astype(np.float32) * mz
        out = out * (1 - stz) + np.array(lay["vien"], np.float32) * stz
        if eyes_c:
            lvl = eye_level(t, 0.55)
            pts = [(W / 2 + s_fg * (x - ctr[0]), H / 2 + s_fg * (y - ctr[1]), r * s_fg) for x, y, r in eyes_c]
            out = eye_glow(np.clip(out, 0, 255).astype(np.uint8), pts, mau_mat, lvl).astype(np.float32)
        # chu phu: hien + gian chu sau 1.0s
        pp = (t - 1.0) / 0.8
        if lay["phu"] and pp > 0:
            pl = CS.phu_layer(lay, ease_out(pp))
            if pl is not None:
                txt, blur = (_zoom(a, s_bg, ctr, (W, H)) for a in pl)
                a = min(1.0, pp * 2.5)
                out = out * (1 - blur[..., None] * a)
                out = out * (1 - txt[..., None] * a) + 255 * txt[..., None] * a
        # mo dau tu den
        if t < 0.25 and start_t == 0:
            out *= t / 0.25
        yield np.clip(out, 0, 255).astype(np.uint8)


def _write(frames, out, audio=None):
    ff = __import__("imageio_ffmpeg").get_ffmpeg_exe()
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", *__import__("clip_fx").XUAT709,
            "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in frames:
        p.stdin.write(np.ascontiguousarray(fr).tobytes())
    p.stdin.close(); p.wait()


def parse_eyes(s):
    if not s:
        return None
    return [tuple(float(v) for v in e.split(",")) for e in s.split(";") if e.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lenh", choices=["mat", "intro"])
    ap.add_argument("anh")
    ap.add_argument("chu", nargs="?", default="")
    ap.add_argument("--phu", default=""); ap.add_argument("--mat", default="")
    ap.add_argument("--mau", default="tu_dong"); ap.add_argument("--mau_mat", default="#7dff5a")
    ap.add_argument("--toi", type=float, default=0.0); ap.add_argument("--dai", type=float, default=3.0)
    ap.add_argument("--bo_cuc", default="tu_dong"); ap.add_argument("--font", default="bodoni")
    ap.add_argument("--cx", type=float, default=0.5); ap.add_argument("--cy", type=float, default=0.5)
    ap.add_argument("--ra", default=None)
    a = ap.parse_args()
    img = ImageOps.exif_transpose(Image.open(a.anh)).convert("RGB")
    eyes = parse_eyes(a.mat)
    base = os.path.splitext(os.path.basename(a.anh))[0][:40]
    if a.lenh == "mat":
        rgb = np.asarray(img)
        if a.toi:
            rgb = darken(rgb, CS.cutout(img), nen=1 - a.toi, vat=1 - a.toi * 0.35)
        out = eye_glow(rgb, eyes, a.mau_mat, 1.0)
        dst = a.ra or os.path.join(os.path.join(_GOC, r"ket qua"), base + "_MAT_SANG.jpg")
        Image.fromarray(out).save(dst, quality=95)
    else:
        dst = a.ra or os.path.join(os.path.join(_GOC, r"ket qua\video"), base + "_MO_DAU.mp4")
        _write(intro_frames(img, a.chu.split("|"), a.phu, a.dai, a.mau, a.font, a.bo_cuc, eyes, a.mau_mat,
                            a.toi, a.cx, a.cy), dst)
    print("Xong:", dst)


if __name__ == "__main__":
    main()
