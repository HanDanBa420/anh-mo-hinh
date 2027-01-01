"""Beat edit v2: dung video tu anh, cat dung diem cat cua video mau, co chuyen canh
xoay (rotate) / truot (slide) / zoom / flash, zoom nhe trong moi canh, dung am thanh video mau.
Ve tung khung hinh bang Python roi day vao FFmpeg.
Cach dung: python beat_edit2.py <plan.json>"""
import os, sys, json, re, math, subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageOps
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1080, 1920, 30
FONT = r"C:\Windows\Fonts\impact.ttf"
TR = 0.22   # do dai chuyen canh (giay), nam giua diem cat


# ---------- tien ich ----------

# ================= LOP PHU (vet sang tu WORKSHOP) =================
LOP_PHU_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lop_phu")
LOP_PHU = ["vet_sang_nhieu_mau", "vet_sang_am_1", "vet_sang_am_6"]   # 2026-12-18 bo vet_sang_phim (demo so 02)
LOP_PHU_DO = {"vet_sang_nhieu_mau": 0.5, "vet_sang_am_1": 0.25, "vet_sang_am_6": 0.5}   # do manh rieng tung vet (nguoi dung chon)
LOP_PHU_TAT_CA = sorted(os.path.splitext(f)[0] for f in os.listdir(LOP_PHU_DIR) if f.lower().endswith((".mp4", ".mov", ".webm"))) if os.path.isdir(LOP_PHU_DIR) else LOP_PHU


def load_leak(name, start, dur, fps=30, huong=0, muot=0.0):
    """Doc mot doan video vet sang, cat day khung 9:16 (1/4 do phan giai - vet sang von mo).
    Sua 2026-12-18 (nguoi dung bao loi lop phu):
    - lay mau theo thoi gian that cua video goc (24/25/30 fps) thay vi doc tung khung roi phat o 30 fps
    - lam muot theo thoi gian (trung binh ~0.4 giay): het nhap nhay tung khung (vet_sang_phim co chop kieu phim cu)
    - tu chon doan co anh sang quanh 'start'
    Mac dinh (huong = 0, "kieu B" nguoi dung chon 2026-12-18): giu nguyen vet sang goc phu ca khung.
    huong = 1 / -1: chi cho 1 dai sang mem quet cheo qua khung (plan "lop_phu_kieu": "dai_quet")."""
    cap = cv2.VideoCapture(os.path.join(LOP_PHU_DIR, name + ".mp4"))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    # chon doan co anh sang (vd vet_sang_am_6 sang/tat theo nhip ~3 giay): quet do sang tho, lay doan sang nhat quanh 'start'
    # do sang tung khung: quet 1 lan roi luu (_work/lop_phu_sang.json, theo ten + gio sua + dung luong) - truoc day moi lan dung deu quet lai ca file
    fp = os.path.join(LOP_PHU_DIR, name + ".mp4")
    st_ = os.stat(fp)
    k_ = "%s|%d|%d" % (name, int(st_.st_mtime), st_.st_size)
    cp_ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_work", "lop_phu_sang.json")
    try:
        bang = json.load(open(cp_, encoding="utf-8"))
    except Exception:
        bang = {}
    if k_ in bang:
        sang = bang[k_]
    else:
        sang = []
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            sang.append(round(float(cv2.resize(fr, (32, 18), interpolation=cv2.INTER_AREA).mean()), 2))
        bang[k_] = sang
        try:
            json.dump(bang, open(cp_, "w", encoding="utf-8"))
        except Exception:
            pass
    sang = np.array(sang or [0.0])
    cs1 = np.concatenate([[0.0], np.cumsum(sang)])
    m = max(1, int(round(dur * src_fps)))
    t_max = max(0.0, len(sang) / src_fps - dur - 0.4)
    def _tb(t0):
        i = int(t0 * src_fps)
        j = min(i + m, len(sang))
        return (cs1[j] - cs1[i]) / max(1, j - i)
    ung = [min(max(start + d, 0.0), t_max) for d in np.arange(-2.0, 2.01, 0.25)]
    start = max(ung, key=_tb)
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    raw, need = [], int(np.ceil((dur + 0.3) * src_fps)) + 1
    while len(raw) < need:
        ok, fr = cap.read()
        if not ok:
            break
        fr = __import__("clip_fx").cv2_709(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))   # giu dung ve cu cua vet sang
        h, w = fr.shape[:2]
        sc = max(270 / w, 480 / h)
        fr = cv2.resize(fr, (int(w * sc + 0.5), int(h * sc + 0.5)), interpolation=cv2.INTER_AREA)
        y0, x0 = (fr.shape[0] - 480) // 2, (fr.shape[1] - 270) // 2
        raw.append(fr[y0:y0 + 480, x0:x0 + 270].astype(np.float32))
    cap.release()
    if not raw:
        return []
    a = np.stack(raw)                                          # (n, 480, 270, 3)
    r = int(round(muot * src_fps))                             # lam muot +-muot giay; 0 = giu nguyen (nguoi dung thich tach mau cua ban goc, 2026-12-18)
    cs = np.concatenate([np.zeros_like(a[:1]), np.cumsum(a, 0)])
    idx = np.arange(len(a))
    lo, hi = np.maximum(idx - r, 0), np.minimum(idx + r + 1, len(a))
    a = (cs[hi] - cs[lo]) / (hi - lo)[:, None, None, None]
    if not huong:
        return [a[min(int(round(k * src_fps / fps)), len(a) - 1)].astype(np.uint8)
                for k in range(int(round(dur * fps)))]
    yy, xx = np.mgrid[0:480, 0:270].astype(np.float32)
    sd = (xx / 270 * 0.6 + yy / 480 * 0.8) / 1.4               # toa do theo duong cheo 0..1
    if huong < 0:
        sd = 1 - sd
    out, n = [], int(round(dur * fps))
    for k in range(n):                                        # lay mau theo thoi gian that
        j = min(int(round(k * src_fps / fps)), len(a) - 1)
        c = -0.35 + 1.7 * (k + 0.5) / n                       # tam dai sang chay tu ngoai khung qua het khung
        band = np.exp(-((sd - c) / 0.28) ** 2)[..., None]
        out.append(np.clip(a[j] * band, 0, 255).astype(np.uint8))
    return out


def screen(frame, leak, k, gamma=1.0):
    """chong vet sang kieu Screen. gamma > 1 nen bot vung mo sang lan rong (giu vet sang dam, hinh khong bi phu trang)."""
    L = cv2.resize(leak, (frame.shape[1], frame.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255
    L = (L ** gamma if gamma != 1.0 else L) * k
    a = frame.astype(np.float32) / 255
    return ((1 - (1 - a) * (1 - L)) * 255).astype(np.uint8)


def ease(p):  # easeInOutCubic
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def crop_916(im, cx, cy, zoom, margin=1.08):
    """Cat 9:16 quanh (cx,cy), tra ve anh lon hon khung margin lan (de zoom nhe khong bi ho vien)."""
    iw, ih = im.size
    ch = min(ih, iw * 16 / 9) / zoom
    cw = ch * 9 / 16
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
    out = im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((int(W * margin), int(H * margin)), Image.LANCZOS)
    return np.asarray(out)


def crop_face(im, fx, fy, zoom, margin=1.08, pos=0.42):
    """Cat 9:16 sao cho MAT nam o giua ngang va o ~42% chieu cao khung (bo cuc chan dung).
    Tra ve (anh lon, u, v) voi (u, v) = vi tri mat trong anh lon (0..1) de zoom huong vao mat."""
    iw, ih = im.size
    ch = min(ih, iw * 16 / 9) / zoom
    cw = ch * 9 / 16
    x0 = min(max(fx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(fy * ih - pos * ch, 0), ih - ch)
    out = im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((int(W * margin), int(H * margin)), Image.LANCZOS)
    return np.asarray(out), (fx * iw - x0) / cw, (fy * ih - y0) / ch


def kenburns_at(big, q, u, v, direction=1):
    """Zoom cham ma diem (u, v) (mat) dung yen tren man hinh -> khong troi lech khoi mat."""
    bh, bw = big.shape[:2]
    s = 1 + (bw / W - 1) * (q if direction > 0 else 1 - q)
    cw, ch = bw / s, bh / s
    x0 = min(max(u * bw - u * cw, 0), bw - cw)
    y0 = min(max(v * bh - v * ch, 0), bh - ch)
    return crop_subpx(big, x0, y0, cw, ch)



# so = so trong demo DEMO_hieu_ung_trong_canh. Nguoi dung xoa 05 lia_doc, 08 nhip_beat (2026-12-19; ham van giu)
SO_CHUYEN_DONG = {"zoom_vao": "01", "zoom_ra": "02", "zoom_muot": "03", "day_vao": "04", "lia_doc": "05",
                  "lia_ngang": "06", "ken_burns": "07", "nhip_beat": "08", "lia_cheo": "07b"}
CHUYEN_DONG = ["zoom_vao", "zoom_ra", "lia_ngang"]   # 2026-12-19 tat 03 zoom_muot, 04 day_vao, 05, 07, 07b, 08 (ham van giu)


LIA_NGANG_DO = 0.03      # quang lia ngang = 3% chieu rong khung (nguoi dung chon muc 01, 2026-12-20)


def chuyen_dong_at(big, q, u, v, kind, nhip=0.0, dai=2.0, huong=1):
    """Chuyen dong trong canh (2026-12-19, demo DEMO_hieu_ung_trong_canh): big lon hon khung ~1.22 lan.
    q = tien do canh 0..1; (u, v) = mat; nhip = pha beat 0..1 (cho 'nhip_beat')."""
    bh, bw = big.shape[:2]
    sm = bw / W - 1
    ez = q * q * (3 - 2 * q)
    eo = 1 - (1 - q) ** 3
    def fix(sc):                      # zoom giu mat dung yen
        cw, ch = bw / sc, bh / sc
        return crop_subpx(big, min(max(u * bw - u * cw, 0), bw - cw), min(max(v * bh - v * ch, 0), bh - ch), cw, ch)
    def ctr(cx, cy, sc):              # khung tam (cx, cy)
        cw, ch = bw / sc, bh / sc
        return crop_subpx(big, min(max(cx * bw - cw / 2, 0), bw - cw), min(max(cy * bh - ch / 2, 0), bh - ch), cw, ch)
    if kind == "zoom_vao":
        return fix(1 + sm * 0.36 * q)
    if kind == "zoom_ra":
        return fix(1 + sm * 0.36 * (1 - q))
    if kind == "zoom_muot":
        return fix(1 + sm * 0.75 * ez)
    if kind == "day_vao":
        return fix(1 + sm * 0.75 * eo)
    if kind == "lia_doc":             # tu than len mat
        return ctr(u, min(v + 0.12, 0.62) - (min(v + 0.12, 0.62) - v) * ez, 1 + sm * 0.9)
    if kind == "lia_ngang":           # 2026-12-19: cham hon (nguoi dung): toc do deu ~0.035 khung/giay, toi da 0.08
        sc = 1 + sm * 0.9
        cw, ch = bw / sc, bh / sc
        room = bw - cw                                   # khoang trong de lia (khong bi kep o mep anh -> dung yen)
        d = min(0.9 * room, LIA_NGANG_DO * W)            # quang lia ngan, co dinh (khong phu thuoc do dai canh)
        h = -1 if huong < 0 else 1
        xm = min(max(u * bw - cw / 2, d / 2), room - d / 2)
        y0 = min(max(v * bh - ch / 2, 0), bh - ch)
        return crop_subpx(big, xm - h * d / 2 + h * d * ez, y0, cw, ch)   # em dau/cuoi -> cham, mem
    if kind == "ken_burns":
        return ctr(u - 0.05 + 0.10 * q, v + 0.05 - 0.10 * q, 1 + sm * (0.4 + 0.5 * q))
    if kind == "lia_cheo":            # 07 ban sua: chi lia cheo, khong zoom (2026-12-19)
        return ctr(u - 0.07 + 0.14 * ez, v + 0.06 - 0.12 * ez, 1 + sm * 0.9)
    if kind == "nhip_beat":
        return fix(1 + sm * (0.25 * q + 0.18 * float(np.exp(-nhip * 6))))
    return fix(1 + sm * 0.36 * q)


def crop_subpx(big, x0, y0, cw, ch):
    """Cat vung (x0, y0, cw, ch) toa do so thuc -> W x H, muot den duoi 1 pixel (cat nguyen pixel lam zoom cham bi rung giat)."""
    bh, bw = big.shape[:2]
    ix0, iy0 = int(np.floor(x0)), int(np.floor(y0))
    fx, fy = x0 - ix0, y0 - iy0
    ix1, iy1 = min(bw, int(np.ceil(x0 + cw)) + 1), min(bh, int(np.ceil(y0 + ch)) + 1)
    crop = big[iy0:iy1, ix0:ix1]
    sx, sy = W / cw, H / ch
    ow, oh = max(W, int(round(crop.shape[1] * sx))), max(H, int(round(crop.shape[0] * sy)))
    r = cv2.resize(crop, (ow, oh), interpolation=cv2.INTER_AREA)
    rx, ry = ow / crop.shape[1], oh / crop.shape[0]
    M = np.float32([[1, 0, -fx * rx], [0, 1, -fy * ry]])
    return cv2.warpAffine(r, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def kenburns(big, q, direction):
    """q 0..1 trong canh; zoom nhe vao hoac ra trong pham vi margin."""
    bh, bw = big.shape[:2]
    s = 1 + (bw / W - 1) * (q if direction > 0 else 1 - q)  # muc cat
    cw, ch = int(bw / s), int(bh / s)
    x0, y0 = (bw - cw) // 2, (bh - ch) // 2
    return cv2.resize(big[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_AREA)


def affine(img, angle, scale, dx=0.0, dy=0.0):
    M = cv2.getRotationMatrix2D((W / 2, H / 2), angle, scale)
    M[0, 2] += dx
    M[1, 2] += dy
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def motion_blur_h(img, k):
    k = int(k)
    if k < 3:
        return img
    return cv2.blur(img, (k, 1))


def motion_blur_v(img, k):
    k = int(k)
    if k < 3:
        return img
    return cv2.blur(img, (1, k))


# ---------- chuyen canh: p 0..1, A = canh cu, B = canh moi ----------
def tr_slide(A, B, p, dirx, diry):
    e = ease(p)
    speed = math.sin(math.pi * p)  # nhanh nhat o giua
    if dirx:
        off = int(round(e * W)) * dirx
        canvas = np.empty_like(A)
        # A troi ra, B troi vao (lien nhau)
        sa = affine(A, 0, 1, -off, 0)
        sb = affine(B, 0, 1, dirx * W - off, 0)
        mask = np.zeros((H, W), bool)
        if dirx > 0:
            mask[:, max(0, W - abs(off)):] = True
        else:
            mask[:, :min(W, abs(off))] = True
        canvas[:] = sa
        canvas[mask] = sb[mask]
        return motion_blur_h(canvas, 1 + speed * 90)
    off = int(round(e * H)) * diry
    sa = affine(A, 0, 1, 0, -off)
    sb = affine(B, 0, 1, 0, diry * H - off)
    canvas = sa.copy()
    mask = np.zeros((H, W), bool)
    if diry > 0:
        mask[max(0, H - abs(off)):, :] = True
    else:
        mask[:min(H, abs(off)), :] = True
    canvas[mask] = sb[mask]
    return motion_blur_v(canvas, 1 + speed * 120)


def tr_rotate(A, B, p, sign, amax=70):
    """Xoay: A quay di + phong to, B quay toi tu goc nguoc lai. Mo xoay bang trung binh nhieu goc."""
    src, q = (A, p * 2) if p < 0.5 else (B, (p - 0.5) * 2)
    if p < 0.5:
        ang = sign * amax * (q ** 2)
        sc = 1 + 0.35 * q ** 2
    else:
        ang = -sign * amax * ((1 - q) ** 2)
        sc = 1 + 0.35 * (1 - q) ** 2
    spread = sign * 14 * math.sin(math.pi * p)  # do mo theo toc do
    acc = np.zeros((H, W, 3), np.float32)
    n = 11
    for i in range(n):
        acc += affine(src, ang + spread * (i / (n - 1) - 0.5), sc)
    return (acc / n).astype(np.uint8)


def tr_zoom(A, B, p):
    """Zoom xuyen: A phong to nhanh, B tu to ve vua + mo huong tam."""
    if p < 0.5:
        q = p * 2
        src, sc = A, 1 + 0.6 * q ** 2
    else:
        q = (p - 0.5) * 2
        src, sc = B, 1 + 0.6 * (1 - q) ** 2
    acc = np.zeros((H, W, 3), np.float32)
    n = 8
    spread = 0.12 * math.sin(math.pi * p)
    for i in range(n):
        acc += affine(src, 0, sc * (1 + spread * i / n))
    return (acc / n).astype(np.uint8)


def tr_flash(A, B, p):
    base = A if p < 0.5 else B
    w = 1 - abs(p - 0.5) * 2
    return np.clip(base.astype(np.float32) + 255 * 0.85 * w, 0, 255).astype(np.uint8)


TRANSITIONS = [
    lambda A, B, p: tr_slide(A, B, p, 1, 0),      # truot trai
    lambda A, B, p: tr_rotate(A, B, p, 1),        # xoay cung chieu
    lambda A, B, p: tr_slide(A, B, p, 0, 1),      # truot len
    lambda A, B, p: tr_zoom(A, B, p),             # zoom xuyen
    lambda A, B, p: tr_rotate(A, B, p, -1),       # xoay nguoc chieu
    lambda A, B, p: tr_slide(A, B, p, -1, 0),     # truot phai
    lambda A, B, p: tr_flash(A, B, p),            # chop trang
    lambda A, B, p: tr_slide(A, B, p, 0, -1),     # truot xuong
    lambda A, B, p: tr_rotate(A, B, p, 1, 120),   # xoay manh
]


def title_overlay(big, small):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    size = 400
    while size > 60 and d.textlength(big, font=ImageFont.truetype(FONT, size)) > W * 0.9:
        size -= 10
    f1, f2 = ImageFont.truetype(FONT, size), ImageFont.truetype(FONT, 44)
    small = " ".join(small)
    bw, sw = d.textlength(big, font=f1), d.textlength(small, font=f2)
    y = int(H * 0.52)
    d.text(((W - bw) / 2 + 6, y + 6), big, font=f1, fill=(0, 0, 0, 150))
    st = max(3, size // 40)              # vien toi: doc ro tren ca nen trang
    d.text(((W - bw) / 2, y), big, font=f1, fill=(255, 255, 255, 255), stroke_width=st, stroke_fill=(20, 22, 30, 230))
    d.text(((W - sw) / 2, y + int(size * 1.08)), small, font=f2, fill=(240, 240, 240, 255), stroke_width=2,
           stroke_fill=(20, 22, 30, 220))
    a = np.asarray(ov).astype(np.float32)
    return a[..., :3], a[..., 3:] / 255


def sample_cuts(video):
    r = subprocess.run([ff, "-hide_banner", "-i", video, "-vf", "select='gt(scene,0.25)',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True, errors="ignore").stderr
    cuts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", r)]
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
    total = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3))
    return cuts, total


def audio_filter(plan, total):
    """Fade in/out nhac + tre nhac nhe (lech_nhac, giay) de cu cat roi dung/nhinh truoc beat - nghe 'chuan' hon."""
    fi, fo = plan.get("fade_nhac", [0.6, 1.2])
    lag = int(round(plan.get("lech_nhac", 0.03) * 1000))
    f = []
    if lag > 0:
        f.append(f"adelay={lag}|{lag}")
    f.append(f"afade=t=in:st=0:d={fi}")
    f.append(f"afade=t=out:st={max(total - fo, 0):.2f}:d={fo}")
    return ",".join(f)


def _do_manh_beat(bs):
    """Do manh tung beat (0..1, so voi beat manh nhat trong doan) cho dong thoi gian cua phan mem."""
    try:
        import clip_edit as CE
        f = CE.timeline.strength
        v = [float(f(b)) for b in bs]
        m = max(v) if v else 0
        return [round(x / m, 2) if m else 0 for x in v]
    except Exception:
        return [0.5] * len(bs)


def _luoi_xem_truoc(beats, total):
    """Beat cho dong thoi gian: uu tien luoi nhip deu (dung la cho bo dung cat), kem do manh + phach manh."""
    import clip_edit as CE
    lu = getattr(CE.timeline, "luoi", None)
    if lu:
        g, down, st = lu
        k = [i for i, b in enumerate(g) if 0 <= b <= total]
        m = max([st[i] for i in k] or [1]) or 1
        return {"beat": [round(g[i], 3) for i in k], "beat_manh": [round(st[i] / m, 2) for i in k],
                "phach_manh": [bool(down[i]) for i in k]}
    bs = [b for b in beats if 0 <= b <= total]
    return {"beat": [round(float(b), 3) for b in bs], "beat_manh": _do_manh_beat(bs), "phach_manh": []}


VID_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".3gp", ".webm")


def la_clip(fn):
    return str(fn).lower().endswith(VID_EXT)


CLIP_DAI = 12.0      # clip quay dai hon 14 giay: chi so che 12 giay dep nhat (net, it rung)


def cat_doan_dep(path, dst, dai=CLIP_DAI):
    """Clip dai -> cat (khong nen lai) doan `dai` giay co diem cao nhat ra dst. Tra ve giay bat dau."""
    import clip_fx as CF
    t, _s, _m, sc = CF.score(path, 0.5)
    n = int(dai / 0.5)
    a = 0.0
    if len(sc) > n:
        c = np.convolve(sc, np.ones(n) / n, "valid")
        if len(c) > 4:
            c[0] -= 0.05; c[-1] -= 0.05            # tranh dung luc bam nut quay
        a = float(t[int(np.argmax(c))])
    r = CF._run([CF.ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a:.2f}", "-i", path, "-t", f"{dai:.2f}",
                 "-map", "0:v:0", "-c", "copy", dst])
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])
    return a


def chuan_bi_clip(path, plan, log=print):
    """Tron clip voi anh (2026-12-21): so che 1 clip -> 1080x1920 (bo vien den, chong rung, bam mo hinh), KHONG lam net/khu nhieu
    (giu goc). Cache trong _work/clip_prep theo ten + gio sua + dung luong + tuy chon. Tra ve dict(path, dur, t, sc, used)."""
    import hashlib
    import clip_fx as CF
    o = {"chong_rung": plan.get("chong_rung", "vua"), "khung": plan.get("khung_clip", "tu_dong"),
         "lut": plan.get("lut"), "lut_do_manh": float(plan.get("lut_do_manh", 1.0) or 1.0)}
    st = os.stat(path)
    key = hashlib.md5(json.dumps(["b2", os.path.basename(path), int(st.st_mtime), st.st_size, o], sort_keys=True).encode("utf-8")).hexdigest()[:10]
    work = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_work", "clip_prep")
    os.makedirs(work, exist_ok=True)
    dst = os.path.join(work, os.path.splitext(os.path.basename(path))[0][:40] + "_" + key + ".mp4")
    if not os.path.exists(dst):
        log(f"So che clip {os.path.basename(path)} (lan dau hoi lau: chong rung + cat doc)...")
        tam = dst[:-4] + "_tam.mp4"                       # so che ra file tam roi moi doi ten: bam Dung giua chung khong de lai file hong
        goc = path
        dai = CF.probe(path)["dur"]
        if dai > CLIP_DAI + 2:
            goc = dst[:-4] + "_doan.mov"
            a = cat_doan_dep(path, goc)
            log(f"  clip dai {dai:.0f} giay -> lay {CLIP_DAI:.0f} giay dep nhat tu giay {a:.0f}")
        try:
            CF.prep(goc, tam, net=0, khu_nhieu=0, log=log, **o)
            os.replace(tam, dst)
        finally:
            for x in [tam] + ([goc] if goc != path else []) + [tam[:-4] + ".trf", tam[:-4] + ".cmd"]:
                if os.path.exists(x):
                    os.remove(x)
    t, _sh, _mo, sc = CF.score(dst)
    sc = sc.copy()
    if len(t):
        sc[t < 0.25] -= 5; sc[t > t[-1] - 0.2] -= 5        # tranh dau/cuoi clip (luc bam nut quay)
    return {"path": dst, "dur": CF.probe(dst)["dur"], "t": t, "sc": sc, "used": []}


def main(plan_path):
    global FPS, W, H, FPS_PHU
    plan = json.load(open(plan_path, encoding="utf-8-sig"))
    src = plan["thu_muc"]
    # 60 khung/giay cho hai thanh tren duoi va 6 kieu mv_* (nguoi dung 2026-12-22 che giat); plan "fps": 30 | 60 de chon tay
    FPS = int(plan.get("fps") or (60 if any(str((c or {}).get("chuyen", "")).startswith(("hai_thanh", "mv_")) for c in plan.get("canh") or []) else 30))
    if plan.get("nhap"):                      # ban nhap: 15 khung/giay, xuat 540x960 nen nhanh, bo kiem tra/bia/caption
        FPS = 30 if FPS > 30 else 15
        if not plan.get("mo_dau"):            # ghep thang o kho 540x960 (nhanh hon nhieu so voi ghep 1080 roi thu nho)
            W, H = 540, 960
        plan.update(kiem_tra=False, anh_bia=False, caption=False, lam_net=None)
    FPS_PHU = min(FPS, 30)                    # vet sang, clip, mo dau giu 30 trong bo nho (60 ton gap doi RAM)
    pics = plan["anh"]
    XK = plan.get("xem_khung")                # phan mem: chi ve 1 khung o giay XK["t"] -> anh XK["ra"] (xem nhanh, khong xuat video)
    if XK:
        plan.update(kiem_tra=False, anh_bia=False, caption=False)
    net = plan.get("lam_net")          # "that" | "anime" | "tron" | true | null
    if net is True:
        net = "that"

    def src_path(fn):
        p = os.path.join(src, fn)
        if net:
            import lam_net as LN
            p = LN.ensure(p, net, 2)
        nen = plan.get("doi_nen")      # studio | neon | khoi | mo | toi | mau:#xxxxxx | file trong thu muc "nen"
        if nen:
            import hashlib, doi_nen as DN
            mau_nen = plan.get("mau_nen", "tu_dong")
            key = hashlib.md5(f"{p}|{os.path.getmtime(p)}|{nen}|{mau_nen}".encode("utf-8")).hexdigest()[:12]
            cdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_work", "nen_cache")
            os.makedirs(cdir, exist_ok=True)
            q = os.path.join(cdir, os.path.splitext(os.path.basename(p))[0][:40] + f"_{key}.jpg")
            if not os.path.exists(q):
                DN.replace(ImageOps.exif_transpose(Image.open(p)).convert("RGB"), nen, mau_nen).save(q, quality=95)
            p = q
        return p
    if plan.get("doi_nen"):
        print(f"Doi nen: {plan['doi_nen']} (lan dau hoi lau)", flush=True)
    if net:
        print(f"Lam net AI ({net}) {len(pics)} anh (lan dau hoi lau, sau do dung lai)...", flush=True)
    _cl = [p["file"] for p in pics if la_clip(p["file"])]
    if len(set(_cl)) > 1 and not plan.get("xem_truoc") and not plan.get("lut"):    # so che 2 clip cung luc (LUT dung chung file tam nen lam lan luot)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as ex:
            _cb = dict(zip(dict.fromkeys(_cl), ex.map(lambda f: chuan_bi_clip(os.path.join(src, f), plan), dict.fromkeys(_cl))))
    else:
        _cb = {}
    clips = {}                                 # tron clip voi anh: file video trong plan["anh"] = 1 canh la clip
    for p in pics:
        if la_clip(p["file"]):
            p["khoa"] = True; p.setdefault("cx", 0.5); p.setdefault("cy", 0.35)
            if not plan.get("xem_truoc"):
                clips[p["file"]] = _cb.get(p["file"]) or chuan_bi_clip(os.path.join(src, p["file"]), plan)
    if any(la_clip(p["file"]) for p in pics):
        print(f"Tron clip: {sum(la_clip(p['file']) for p in pics)} clip + {sum(not la_clip(p['file']) for p in pics)} anh", flush=True)
    imgs = {p["file"]: ImageOps.exif_transpose(Image.open(src_path(p["file"]))).convert("RGB") for p in pics if not la_clip(p["file"])}
    # LUT mau (chi khi nguoi dung keu): "lut": "so 8" | "MOI 3" | "MAU 6" | "H" | "T06" | duong dan .cube; "lut_do_manh": 0..1
    lut_ma = plan.get("lut")
    lut_dm = float(plan.get("lut_do_manh", 1.0) or 1.0)

    def ap_lut(im):
        if not lut_ma:
            return im
        import lut as LUT
        return Image.fromarray(LUT.apply(np.asarray(im.convert("RGB")), lut_ma, lut_dm))
    if lut_ma:
        import lut as LUT
        print(f"Ap LUT {lut_ma} -> {os.path.basename(LUT.find(lut_ma))}, do manh {lut_dm:g}", flush=True)
        imgs = {k: ap_lut(v) for k, v in imgs.items()}      # clip: LUT da ap luc so che
    # nhip: tu bai nhac ("nhac", cat theo beat) hoac tu video mau; "do_dai" cat ngan lai
    import clip_edit as CE
    cuts, total, audio_src, a_start = CE.timeline(plan)
    cuts = list(cuts)
    # phong cach chuyen canh: quyet dinh som. CHILL = khong cat theo beat ma cat thua theo cau nhac (~2.4 giay/canh,
    # dau o nhip), chuyen canh cham hon (nguoi dung 2026-12-18: chill phai "feel" theo nhac cham, khong giat theo beat)
    import transitions as _TL
    plan["_pc"] = _TL.giai_phong_cach(plan, getattr(CE.timeline, "bpm", 120))
    if plan["_pc"] == "chill" and plan.get("nhac") and plan.get("chill_theo_cau", True):
        import beat as _BT
        _muc = float(plan.get("canh_chill", 1.3))
        _cau = _BT.make_cuts_cau(_BT.analyze(audio_src), a_start, total, _muc)
        # mo dau giu nhu cu (2 diem cat dau theo nhip goc, nguoi dung dan 2026-12-18), sau do moi cat theo cau
        _g1, _g2 = float(plan.get("giu_dau", 1.6)), float(plan.get("giu_canh_2", 1.0))
        _d1 = next((c for c in cuts if c >= _g1), None)
        _d2 = next((c for c in cuts if _d1 is not None and c >= _d1 + _g2), None)
        _dau = [c for c in (_d1, _d2) if c is not None]
        cuts = _dau + [c for c in _cau if not _dau or c >= _dau[-1] + 0.8 * _muc]
        plan.setdefault("toc_do_chuyen", 1.3)
        plan.setdefault("giu_cuoi", 2.4)           # ket chill: canh cuoi giu lau, toi dan cham, khong chen canh ngan truoc ket
        plan.setdefault("fade_ra", 1.4)
        print(f"Chill: cat theo cau nhac, {len(cuts) + 1} canh, chuyen canh cham x{plan['toc_do_chuyen']}")
    if plan["_pc"] == "dien_anh":                 # dien anh: van theo beat nhung thua hon, chuyen canh cham (nguoi dung 2026-12-18)
        plan.setdefault("canh_toi_thieu", 0.9)
        plan.setdefault("toc_do_chuyen", 1.4)
        plan.setdefault("giu_cuoi", 2.4)           # ket: canh cuoi giu lau, toi dan cham (nhu chill)
        plan.setdefault("fade_ra", 1.4)
        print(f"Dien anh: moi canh >= {plan['canh_toi_thieu']}s, chuyen canh cham x{plan['toc_do_chuyen']}")
    # bo bot beat (skip beat): giu diem cat sao cho moi canh dai it nhat 'canh_toi_thieu' giay (cac diem giu lai van dung beat)
    _mn = float(plan.get("canh_toi_thieu", 0) or 0)
    if _mn > 0 and cuts:
        _k, _last = [], 0.0
        for _c in cuts:
            if _c - _last >= _mn:
                _k.append(_c); _last = _c
        cuts = _k
    # mo dau: giu canh nhan vat dau lau hon (bo cac diem cat truoc giay 'giu_dau'; diem cat dau tien van dung beat)
    giu = float(plan.get("giu_dau", 1.6))
    if giu > 0 and cuts:
        cuts = [c for c in cuts if c >= giu] or cuts
    giu2 = float(plan.get("giu_canh_2", 1.0))   # canh thu 2 (sau mo dau) cung giu lau hon
    if giu2 > 0 and len(cuts) > 1:
        cuts = cuts[:1] + [c for c in cuts[1:] if c >= cuts[0] + giu2]
    giu_c = float(plan.get("giu_cuoi", 1.8))   # canh ket giu lau roi toi dan
    if giu_c > 0 and len(cuts) > 2:
        cuts = [c for c in cuts if c <= total - giu_c] or cuts
        if cuts and total - cuts[-1] > giu_c + 0.6 and plan.get("_pc") not in ("chill", "dien_anh"):   # canh ket qua dai (nhac co khoang trong) -> them 1 diem cat dung beat
            bb = [b for b in getattr(CE.timeline, 'beats', []) if cuts[-1] + 0.4 < b <= total - giu_c + 0.15]
            if bb:
                cuts.append(float(min(bb, key=lambda b: abs(b - (total - giu_c)))))
    # giam trung anh (2026-12-18): moi anh dung toi da 'lap_toi_da' lan (anh dau: mo dau + ket).
    # Neu so canh nhieu hon -> bo bot diem cat o giua (gop 2 canh ngan nhat lien nhau, diem con lai van dung beat).
    lap = int(plan.get("lap_toi_da", 2) or 0)
    if lap > 0 and len(pics) > 1:
        toi_da = 2 + (len(pics) - 1) * lap
        while len(cuts) + 1 > toi_da and len(cuts) > 3:
            b = [0.0] + cuts + [total]
            j = min(range(2, len(cuts) - 1), key=lambda k: (b[k + 2] - b[k], k % 2 == 0))
            del cuts[j]
    if plan.get("diem_cat"):                      # diem cat chinh tay (phan mem: dong thoi gian) -> thay toan bo diem cat tu dong
        cuts = sorted(float(c) for c in plan["diem_cat"] if 0.2 < float(c) < total - 0.2)
    bounds = [0.0] + cuts + [total]
    n_shots = len(bounds) - 1
    canh_tc = list(plan.get("canh") or [])        # tuy chinh tung canh: {anh, kieu, chuyen, toc_do, chuyen_dong, lop_phu}
    canh_tc += [{}] * max(0, n_shots - len(canh_tc))
    lens = [bounds[i + 1] - bounds[i] for i in range(n_shots)]

    # --- gan anh + khung cat cho tung canh ---
    zc = plan.get("zoom_can", 1.7)
    long_idx = [i for i, L in enumerate(lens) if L > 1.2 and i > 1]
    if len(long_idx) > max(1, n_shots // 4):            # canh nao cung dai (bo bot beat): khong dung luat canh dai, chi ket la anh dau
        long_idx = []
    # xep anh (2026-12-18): xoay vong theo thu tu so, moi anh toi da 'lap_toi_da' lan, lan gap lai cach lan truoc
    # it nhat 'cach_lap' giay (vd hien o giay 2 thi 3-8 khong gap lai). Lan 1 xen ke toan/can, lan 2 doi kieu con lai.
    cach = float(plan.get("cach_lap", 6.0) or 0)
    fk = lambda q: q["file"]
    idx = {fk(q): j for j, q in enumerate(pics)}
    dung, cuoi, kieu1 = {}, {}, {}                     # so lan dung, giay bat dau lan dung gan nhat, kieu lan dau
    if lap > 0:
        dung[fk(pics[0])] = 1                          # anh dau de danh cho canh ket
    def _ghi(q, kd, t):
        dung[fk(q)] = dung.get(fk(q), 0) + 1; cuoi[fk(q)] = t; kieu1.setdefault(fk(q), kd)
    shots, vi_pham = [], 0
    for i in range(n_shots):
        t = bounds[i]
        if i < 2:
            sh = (pics[i], "rong")
        elif i == n_shots - 1:
            shots.append((pics[0], "rong"))            # ket: canh rong (chi canh cuoi, tranh anh ket lap ngay truoc do)
            continue
        else:
            truoc = fk(shots[-1][0])
            t_ket = bounds[n_shots - 1]                # anh dau se quay lai o canh ket: khong dung no trong 'cach' giay truoc ket
            ung = [q for q in pics if fk(q) != truoc and (lap <= 0 or dung.get(fk(q), 0) < lap)
                   and not (fk(q) == fk(pics[0]) and t_ket - t < cach)]
            if not ung:                                # het anh trong gioi han: lay anh dung it nhat
                ung = [q for q in pics[1:] if fk(q) != truoc] or pics
            xa = [q for q in ung if t - cuoi.get(fk(q), -1e9) >= cach]
            if not xa:
                vi_pham += 1
            q = min(xa or ung, key=lambda x: (dung.get(fk(x), 0), cuoi.get(fk(x), -1e9), idx[fk(x)]))
            if i in long_idx:
                kd = "vua"                             # canh giu lau giua video
            elif fk(q) not in kieu1:
                kd = ("rong", "can")[idx[fk(q)] % 2]
            else:
                kd = "can" if kieu1[fk(q)] != "can" else "rong"
            sh = (q, kd)
        _ghi(sh[0], sh[1], t)
        shots.append(sh)
    if vi_pham:
        print(f"(Canh bao: {vi_pham} canh phai gap lai anh som hon {cach:g} giay vi it anh - nen them anh)")
    # khong de cung 1 anh nam lien nhau (nhin nhu dung hinh, kho hieu): doi cho voi canh xa hon
    fn = lambda s: s[0]["file"]
    for i in range(1, n_shots - 1):
        if fn(shots[i]) != fn(shots[i - 1]):
            continue
        for j in list(range(i + 1, n_shots - 1)) + list(range(2, i)):
            ok_i = fn(shots[j]) not in (fn(shots[i - 1]), fn(shots[i + 1]))
            ok_j = fn(shots[i]) not in (fn(shots[j - 1]), fn(shots[j + 1]) if j + 1 < n_shots else None)
            if ok_i and ok_j:
                shots[i], shots[j] = shots[j], shots[i]
                break
    _pm = {q["file"]: q for q in pics}
    for i in range(n_shots):
        o = canh_tc[i] or {}
        if o.get("anh") in _pm or o.get("kieu") in ("rong", "can", "vua"):
            shots[i] = (_pm.get(o.get("anh"), shots[i][0]), o.get("kieu") if o.get("kieu") in ("rong", "can", "vua") else shots[i][1])
    # tam mat: tu do (face.py) tru khi anh co "khoa": true (toa do chinh tay)
    if plan.get("tu_do_mat", True):           # mat (face.py) doi chieu khung mo hinh (chu_the.py): robot -> zoom vao dau mo hinh
        import chu_the as CT
        for p in pics:
            if p.get("khoa"):
                continue
            r = CT.diem_zoom(os.path.join(src, p["file"]))
            if r:
                p["cx"], p["cy"] = r[0], r[1]
                p["_do_duoc" if r[2] == "mat" else "_chu_the"] = True
    for p in pics:                            # van khong co -> lay giua ngang, 1/3 tren
        p.setdefault("cx", 0.5)
        p.setdefault("cy", 0.3)
    # mac dinh (2026-12-20, nguoi dung): KHONG lia ngang o moi phong cach; chill + dien anh chi zoom vao/ra.
    # Lia ngang chi khi plan ghi "chuyen_dong": "tat_ca" (hoac danh sach co "lia_ngang"); false = tat
    cd = plan.get("chuyen_dong", ["zoom_vao", "zoom_ra"] if plan.get("_pc") in ("chill", "dien_anh") else None)
    cd = (CHUYEN_DONG if cd in (True, "tat_ca") else ([cd] if isinstance(cd, str) else list(cd))) if cd else None
    _cd_tc = any((o or {}).get("chuyen_dong") for o in canh_tc)
    mg = 1.22 if (cd or _cd_tc) else 1.08
    cd_canh = []
    if cd:                                   # "biet dung": lia ngang chi cho canh dai (>= 1.2 s) va khong phai canh can;
        dem = 0                              # con lai zoom vao/ra xen ke; khong de 2 canh lia lien nhau
        for j in range(n_shots):
            lia_ok = ("lia_ngang" in cd and j >= 2 and lens[j] >= 0.9 and shots[j][1] != "can"
                      and "lia_ngang" not in cd_canh[-2:])      # cach it nhat 2 canh giua 2 lan lia
            zz = [k for k in cd if k != "lia_ngang"] or ["zoom_vao"]
            if lia_ok:
                cd_canh.append("lia_ngang")
            else:
                cd_canh.append(zz[dem % len(zz)]); dem += 1
    if _cd_tc:                               # chuyen dong chon tay cho tung canh ("kb" = zoom vao/ra cu, "dung_yen")
        if not cd:
            cd, cd_canh = ["kb"], ["kb"] * n_shots
        for i in range(n_shots):
            if (canh_tc[i] or {}).get("chuyen_dong"):
                cd_canh[i] = canh_tc[i]["chuyen_dong"]
    bigs, anchors = [], []
    for i, (p, kind) in enumerate(shots):
        if la_clip(p["file"]):
            bigs.append(None); anchors.append((0.5, 0.5))
            continue
        im = imgs[p["file"]]
        if kind == "rong":
            big, u, v = crop_face(im, p["cx"], 0.5, 1.0, pos=0.5, margin=mg)
            v = (p["cy"] * im.size[1] - (0.5 * im.size[1] - 0.5 * min(im.size[1], im.size[0] * 16 / 9))) /                 min(im.size[1], im.size[0] * 16 / 9)
        elif kind == "can":
            big, u, v = crop_face(im, p["cx"], p["cy"], zc, pos=0.42, margin=mg)
        else:
            big, u, v = crop_face(im, p["cx"], p["cy"], 1.35, pos=0.33, margin=mg)
        bigs.append(big)
        anchors.append((min(max(u, 0), 1), min(max(v, 0), 1)))

    if cd:
        print("Chuyen dong trong canh:", ", ".join("%.1fs %s %s" % (bounds[j], SO_CHUYEN_DONG.get(cd_canh[j], ""), cd_canh[j]) for j in range(2, n_shots)))
    show_title = bool(plan.get("tieu_de"))
    if show_title:
        # kieu title card: nhat_anh (mac dinh) | anh_nhat | nhat_gothic | nhat_doc | nhat_khung | anh
        import title_card as TC
        t_rgb, t_a = TC.render(plan.get("kieu_tieu_de", "nhat_anh"), plan["tieu_de"], plan.get("tieu_de_nhat", ""),
                               plan.get("phu_de", ""))
        co_td = min(max(float(plan.get("co_tieu_de") or 1), 0.4), 1.3)       # co chu tieu de (khong doi dong @)
        if abs(co_td - 1) > 0.01:
            M_ = np.float32([[co_td, 0, TC.W / 2 * (1 - co_td)], [0, co_td, TC.H / 2 * (1 - co_td)]])
            pm = cv2.warpAffine(np.ascontiguousarray(t_rgb * t_a, dtype=np.float32), M_, (TC.W, TC.H), flags=cv2.INTER_AREA if co_td < 1 else cv2.INTER_LINEAR)
            t_a = cv2.warpAffine(np.ascontiguousarray(t_a[..., 0], dtype=np.float32), M_, (TC.W, TC.H), flags=cv2.INTER_AREA if co_td < 1 else cv2.INTER_LINEAR)[..., None]
            t_rgb = pm / np.maximum(t_a, 1e-6)
        ch = TC.chan(plan.get("tai_khoan", ""), plan.get("goc", ""))     # @tai khoan + goc o mep duoi, di cung tieu de
        if ch is not None:
            c_rgb, c_a = ch
            t_rgb = t_rgb * t_a + c_rgb * c_a * (1 - t_a)
            t_a = t_a + c_a * (1 - t_a)
            t_rgb = t_rgb / np.maximum(t_a, 1e-6)
        if (W, H) != (TC.W, TC.H):                # ban nhap kho nho: thu lop chu cho vua khung
            t_rgb = cv2.resize(np.ascontiguousarray(t_rgb, dtype=np.float32), (W, H), interpolation=cv2.INTER_AREA)
            t_a = cv2.resize(np.ascontiguousarray(t_a, dtype=np.float32), (W, H), interpolation=cv2.INTER_AREA)
            if t_a.ndim == 2:
                t_a = t_a[..., None]
    out = plan["ra"]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    import clip_fx as _CFM
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-ss", f"{a_start:.3f}", "-i", audio_src, "-map", "0:v", "-map", "1:a",
           *(((_CFM.XUAT709 if W == 540 else _CFM.XUAT709_NHO) + ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "26"]) if plan.get("nhap")
             else _CFM.XUAT709 + ["-c:v", "libx264", "-preset", "slow", "-crf", "18"]), "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-af", audio_filter(plan, total),
           "-t", f"{total:.3f}", "-movflags", "+faststart", out]
    proc = None if (plan.get("xem_truoc") or XK) else subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nframes = int(round(total * FPS))
    f_xk = min(nframes - 1, max(0, int(round(float(XK["t"]) * FPS)))) if XK else None
    # --- chuyen canh tu thu vien: ten + do dai cho tung diem cat (diem cat c = bounds[c], c=1..n-1) ---
    import transitions as TL
    import clip_fx as CF
    fx = plan.get("hieu_ung", [])          # mac dinh: khong troi, khong nghieng (cong thuc v7)
    import beat as BT
    beats = CE.timeline.beats
    strength = CE.timeline.strength
    # chi dat hieu ung o beat manh (ti_le_chuyen), con lai cat thang; gioi han so kieu (so_kieu)
    picked = TL.chon_theo_plan(plan, bounds[1:-1], strength, getattr(CE.timeline, "bpm", 120))
    if picked is None:
        picked = TL.plan_cuts(bounds[1:-1], strength, plan.get("chuyen_canh", "manh"),
                              plan.get("ti_le_chuyen"), plan.get("so_kieu", 5), plan.get("seed", 1))
    for c in range(1, n_shots):
        _o = canh_tc[c] or {}
        if _o.get("chuyen") in TL.LIB or _o.get("chuyen") == "cat_thang":
            picked[c] = _o["chuyen"]
    cut_name, cut_half = {}, {}
    for c in range(1, n_shots):
        nm = picked.get(c, "cat_thang")
        _td = 1.0 if (plan.get("_pc") in ("chill", "dien_anh") and c <= 2) else plan.get("toc_do_chuyen", 1.0)   # intro chill giu toc do cu
        if (canh_tc[c] or {}).get("toc_do"):
            _td = float(canh_tc[c]["toc_do"])
        d = 0.0 if nm == "cat_thang" else TL.LIB[nm][1] * _td
        d = min(d, 0.8 * min(lens[c - 1], lens[c]))   # khong dai hon canh
        cut_name[c], cut_half[c] = nm, d / 2
    mau_nho = {}                               # mau tam tu dong cua tung diem cat (kieu mv_*)
    ht_ve = {}                                 # hai thanh tren duoi: mau + chu rieng tung diem cat
    if not plan.get("xem_truoc") and any(v.startswith("hai_thanh") for v in cut_name.values()):
        import hai_thanh as HT
        for c, nm in cut_name.items():
            if nm.startswith("hai_thanh"):
                h_ = (canh_tc[c] or {}).get("hai_thanh") or {}
                ht_ve[c] = HT.HaiThanh(W, H, h_.get("mau") or "#000000", h_.get("tren", ""), h_.get("duoi", ""))
                ht_ve[c].muc = min(max(float(h_.get("zoom") or 1.7), 1.0), 2.5)
    tr_windows = [(bounds[c] - cut_half[c], bounds[c] + cut_half[c]) for c in range(1, n_shots) if cut_half[c] > 0]
    # --- canh mo dau motion graphic (chu sau mo hinh + mat sang), thay cho cac canh dau ---
    intro, K = None, 0
    md = plan.get("mo_dau")
    if md:
        import mograph as MG
        K = next((k for k in range(1, n_shots) if bounds[k] >= md.get("dai_toi_thieu", 2.8)), 1)
        D = bounds[K] + cut_half[K] + 0.05
        im0 = ap_lut(ImageOps.exif_transpose(Image.open(src_path(md["anh"]))).convert("RGB"))
        w_goc = ImageOps.exif_transpose(Image.open(os.path.join(src, md["anh"]))).width
        k_mat = im0.width / w_goc                      # toa do mat ghi theo anh goc
        intro = list(MG.intro_frames(im0, md["chu"].split("|"), md.get("phu", ""), D, md.get("mau", "tu_dong"),
                                     md.get("font", "bodoni"), md.get("bo_cuc", "tu_dong"),
                                     [(x * k_mat, y * k_mat, r * k_mat) for x, y, r in md.get("mat") or []],
                                     md.get("mau_mat", "#7dff5a"), md.get("toi_nen", 0.0), md.get("cx", 0.5),
                                     md.get("cy", 0.5)))
        print(f"Mo dau motion graphic: {bounds[K]:.2f}s (thay {K} canh dau)")
    t_tieu_de, mo_tieu_de = bounds[min(2, len(bounds) - 1)] - cut_half.get(2, 0), 0.0       # giay tat tieu de + vien; mo_tieu_de = tat dan (khi tat giua canh)
    lyric, t_lyric = None, 0.0      # loi bai hat chay chu: plan "lyric": {"kieu": bung|doc|dai, "cau": [{chu, t0, het, gio?, kieu?}]}, gio tinh theo BAI NHAC
    if (plan.get("lyric") or {}).get("cau") and not plan.get("xem_truoc"):
        import lyric as LYR
        cs = [c for c in LYR.mo(plan["lyric"]["cau"], a_start) if c["tu"][0]["t0"] < total - 0.5]
        if show_title and not md:
            # tieu de nhuong cho cau hat dau tien: tat dung luc cau do bat dau (tieu de hien it nhat 1.2 giay), de chu chay noi tiep ngay
            dau = [c["tu"][0]["t0"] for c in cs if 1.2 <= c["tu"][0]["t0"] < t_tieu_de]
            if dau:
                t_tieu_de, mo_tieu_de = dau[0], 0.18
            t_lyric = t_tieu_de
        # bo cau bat dau khi tieu de con hien (khong de chu nhay ra giua cau) va cau qua ngan
        cs = [c for c in cs if c["tu"][0]["t0"] >= t_lyric - 0.15 and c["het"] - c["tu"][0]["t0"] >= 0.5]
        if cs:
            lyric = LYR.Lyric(cs, plan["lyric"].get("kieu") or "bung", W, H, co=plan["lyric"].get("co", 1.0), canh=plan["lyric"].get("canh") or "")
        print("Lyric: %d cau (bo %d cau nam duoi tieu de / ngoai video)" % (len(cs), len(plan["lyric"]["cau"]) - len(cs)))
    leaks = []      # (t0, t1, frames)
    lp = plan.get("lop_phu", True)   # mac dinh: bat vet sang (nguoi dung chon 2026-12-10)
    if lp:
        names = LOP_PHU if lp is True or lp == "tat_ca" else ([lp] if isinstance(lp, str) else list(lp))
        names = [n for n in names if os.path.isfile(os.path.join(LOP_PHU_DIR, n + ".mp4"))]      # may khac khong co file vet sang thi bo qua
        n_lp = int(plan.get("so_lop_phu", 4)) if names else 0
        dur = float(plan.get("lop_phu_giay", 1.4))
        t_lo = (bounds[2] if show_title else 0.0) + 0.5
        t_hi = total - dur - 1.0
        rng = np.random.default_rng(plan.get("seed", 1) + 77)
        cuts = [b for b in bounds[1:-1] if t_lo <= b - 0.35 <= t_hi]
        for k in range(n_lp):
            if not cuts:
                break
            target = t_lo + (t_hi - t_lo) * (k + 0.5) / n_lp
            c = min(cuts, key=lambda b: abs(b - target))
            cuts.remove(c)
            t0 = c - 0.35                      # vet sang quet qua diem cat
            nm = names[k % len(names)]
            leaks.append((t0, t0 + dur, [] if (plan.get("xem_truoc") or (XK and not t0 <= XK["t"] < t0 + dur)) else load_leak(nm, float(rng.uniform(0.5, 6.0)), dur, FPS_PHU,
                                                   (1 if k % 2 == 0 else -1) if plan.get("lop_phu_kieu") == "dai_quet" else 0,
                                                   float(plan.get("lop_phu_muot", 0.0))), nm))
        print("Lop phu:", ", ".join("%s @%.1fs" % (x[3], x[0]) for x in leaks))
    if plan.get("lop_phu_canh"):                 # lop phu chon tay tung canh (phan mem): thay lop phu tu dong
        dur = float(plan.get("lop_phu_giay", 1.4))
        rng = np.random.default_rng(plan.get("seed", 1) + 77)
        leaks = []
        for i in range(1, n_shots):
            nm = (canh_tc[i] or {}).get("lop_phu")
            if nm and nm in LOP_PHU_TAT_CA:
                t0 = max(0.0, bounds[i] - 0.35)
                leaks.append((t0, min(total, t0 + dur), [] if (plan.get("xem_truoc") or (XK and not t0 <= XK["t"] < t0 + dur)) else load_leak(nm, float(rng.uniform(0.5, 6.0)), dur, FPS_PHU, 0,
                              float(plan.get("lop_phu_muot", 0.0))), nm))
        print("Lop phu (chon tay):", ", ".join("%s @%.1fs" % (x[3], x[0]) for x in leaks) or "khong")
    if plan.get("xem_truoc"):                    # phan mem: chi tinh dong thoi gian, khong xuat video
        lp_o = {}
        for (l0, l1, _f, nm) in leaks:
            j = min(range(1, n_shots), key=lambda c: abs(bounds[c] - 0.35 - l0)) if n_shots > 1 else 0
            lp_o[j] = nm
        bpm_ = float(getattr(CE.timeline, "bpm", 120) or 120)
        tl = {"tong": total, "bpm": bpm_, "phong_cach": plan.get("_pc"), "nhac": audio_src, "nhac_tu": a_start,
              "diem_cat": cuts, **_luoi_xem_truoc(beats, total),
              "canh": [{"t0": round(bounds[i], 3), "t1": round(bounds[i + 1], 3), "anh": shots[i][0]["file"], "kieu": shots[i][1],
                        "chuyen": cut_name.get(i, "") if i else "", "toc_do": round(2 * cut_half.get(i, 0) / TL.LIB[cut_name[i]][1], 2)
                        if i and cut_name.get(i, "cat_thang") != "cat_thang" else 1.0,
                        "chuyen_dong": cd_canh[i] if cd else "kb", "lop_phu": lp_o.get(i, ""), "hai_thanh": (canh_tc[i] or {}).get("hai_thanh"), "mau_tam": (canh_tc[i] or {}).get("mau_tam") or ""} for i in range(n_shots)],
              "mat": {q["file"]: {"cx": q["cx"], "cy": q["cy"], "do_duoc": bool(q.get("_do_duoc")), "chu_the": bool(q.get("_chu_the")), "khoa": bool(q.get("khoa"))} for q in pics},
              "ds_chuyen": [{"ten": k, "dai": v[1], "nhom": v[2], "mo_ta": v[3] if len(v) > 3 else ""} for k, v in TL.LIB.items()],
              "ds_chuyen_dong": ["kb", "dung_yen"] + list(SO_CHUYEN_DONG), "so_chuyen_dong": SO_CHUYEN_DONG,
              "ds_lop_phu": LOP_PHU_TAT_CA, "tieu_de_den": round(bounds[2], 3) if n_shots > 2 else 0}
        json.dump(tl, open(plan["xem_truoc"], "w", encoding="utf-8"), ensure_ascii=False)
        print("Xem truoc dong thoi gian:", plan["xem_truoc"], f"{n_shots} canh")
        return
    used = []
    # anh bia: lay khung (chua co chu) vua het fade in, truoc diem cat dau -> bia_caption ve chu + dai toi duoi chu
    import bia_caption as BC
    t_bia = BC.thoi_diem(plan, bounds, cut_half, float(plan.get("fade_vao", 0.8)) + 0.1)
    f_bia = int(round(t_bia * FPS)) if (plan.get("anh_bia", True) and not md) else -1
    bia_base = None
    clip_fr = {}                               # canh j la clip -> (giay bat dau, he so toc do, list khung)
    rng_clip = np.random.default_rng(plan.get("seed", 1) + 5)

    def clip_frames(j):
        if j not in clip_fr:
            c = clips[shots[j][0]["file"]]
            a0 = bounds[j] - (cut_half.get(j, 0) if j > 0 else 0)
            a1 = bounds[j + 1] + (cut_half.get(j + 1, 0) if j + 1 < n_shots else 0)
            need = a1 - a0 + 0.1
            s0 = CE.pick_window(c, need, rng_clip)
            c["used"].append((s0, s0 + need))
            fr = CF.read_frames(c["path"], s0, need, w=W, h=H, fps=FPS_PHU)
            if not fr:
                fr = CF.read_frames(c["path"], 0, need, w=W, h=H, fps=FPS_PHU)
            k = min(1.0, (len(fr) / FPS_PHU) / need) if fr else 1.0   # clip ngan hon canh -> chay cham lai cho du
            clip_fr[j] = (a0, k, fr)
        return clip_fr[j]

    for f in range(nframes):
        if f_xk is not None and f != f_xk:
            continue
        t = f / FPS
        i = max(j for j in range(n_shots) if bounds[j] <= t + 1e-9)
        i = min(i, n_shots - 1)
        for _j in [k for k in clip_fr if k < i - 1]:
            del clip_fr[_j]                    # giai phong bo nho canh clip da qua

        def shot_frame(j, tt):
            if intro is not None and j < K:
                return intro[min(int(round(tt * FPS_PHU)), len(intro) - 1)]
            if bigs[j] is None:                # canh clip: chay dung khung clip (da chong rung, cat doc)
                a0, k, fr = clip_frames(j)
                if not fr:
                    return np.zeros((H, W, 3), np.uint8)
                return fr[min(max(int((tt - a0) * FPS_PHU * k), 0), len(fr) - 1)]
            q = np.clip((tt - bounds[j]) / lens[j], 0, 1)
            # zoom quanh mat. Chill/dien anh (2026-12-19): moi canh deu zoom vao cham, khong dao chieu vao/ra giua 2 canh
            # (dao chieu lam hinh 'troi' nguoc lai ngay sau chuyen canh, nhin nguong). "zoom_dao_chieu": true de bat lai.
            if cd and cd_canh[j] == "dung_yen":
                return kenburns_at(bigs[j], 0.0, *anchors[j], 1)
            if cd and cd_canh[j] != "kb":
                bpm_ = float(getattr(CE.timeline, "bpm", 120) or 120)
                return chuyen_dong_at(bigs[j], q, *anchors[j], cd_canh[j], ((tt - bounds[1]) * bpm_ / 60) % 1,
                                      lens[j], 1 if j % 2 == 0 else -1)
            dao = plan.get("zoom_dao_chieu", True)   # 2026-12-19: nguoi dung thay zoom 1 chieu chan -> giu xen ke vao/ra
            return kenburns_at(bigs[j], q, *anchors[j], (1 if j % 2 == 0 else -1) if dao else 1)

        def mau_tam(j):                  # "#rrggbb" | "mo_hinh" | "tuong_phan" (lay tu anh cua canh moi) | trong = mau goc
            m_ = (canh_tc[j] or {}).get("mau_tam") or ""
            if m_ in ("mo_hinh", "tuong_phan"):
                if (j, m_) not in mau_nho:
                    f_ = shots[j][0]["file"]
                    if la_clip(f_):              # clip: khong tach mo hinh, lay phan giua khung hinh
                        A_ = shot_frame(j, (bounds[j] + bounds[j + 1]) / 2); M_ = np.zeros(A_.shape[:2], np.uint8); M_[H // 5:H * 4 // 5, W // 4:W * 3 // 4] = 255
                        c_ = TL._MV.mau_tu_anh(A_, M_)
                    else:
                        c_ = TL._MV.mau_file(os.path.join(src, f_))
                    mau_nho[(j, m_)] = "#%02x%02x%02x" % tuple(c_[m_ == "tuong_phan"])
                m_ = mau_nho[(j, m_)]
            return m_

        frame = None
        # gan diem cat phia sau (dau canh i) hoac phia truoc (cuoi canh i)?
        if i > 0 and t - bounds[i] < cut_half[i]:
            ci = i
        elif i < n_shots - 1 and bounds[i + 1] - t < cut_half[i + 1]:
            ci = i + 1
        else:
            ci = None
        if ci is not None and ci < K:
            ci = None                       # khong chuyen canh ben trong canh mo dau
        if ci is not None:
            c, hh = bounds[ci], cut_half[ci]
            p = (t - (c - hh)) / (2 * hh)
            if ci in ht_ve:
                ht_ve[ci].buoc = 1 / (2 * hh * FPS)      # 1 khung = bao nhieu p, de tinh nhoe chuyen dong
            fn = TL.LIB[cut_name[ci]][0] if cut_name[ci] != "cat_thang" else (lambda A, B, p: B)
            if cut_name[ci].startswith("mv_"):
                fn = TL._MV.to_mau(cut_name[ci], mau_tam(ci))
            if ci in ht_ve:
                fn = lambda A, B, p, ci=ci: ht_ve[ci].chuyen_canh(cut_name[ci], A, B, p, anchors[ci - 1], anchors[ci])
            # dung khung DANG CHAY cua 2 canh (khong dong bang tai diem cat) -> dau/cuoi chuyen canh khong bi nhay
            frame = fn(shot_frame(ci - 1, min(t, c - 1e-3)), shot_frame(ci, max(t, c)), p)
            used.append(cut_name[ci])
        else:
            frame = shot_frame(i, t)
        in_intro = intro is not None and t < bounds[K] - cut_half[K]
        if fx and not in_intro:
            base = {"can": 0.25, "vua": 0.6}.get(shots[i][1], 1.0)     # canh can (zoom) gan nhu khong lac
            muc = CF.sway_level(t, tr_windows, base)
            frame = CF.apply_fx(frame, fx, {"t": t, "since_cut": t - bounds[i] if i > 0 else 9, "shot": i,
                                            "seed": plan.get("seed", 1), "beats": beats, "muc": muc,
                                            "len": lens[i], "muc_canh": {"can": 0.6, "vua": 0.8}.get(shots[i][1], 1.0)})
        for (l0, l1, lfr, lnm) in leaks:
            if l0 <= t < l1 and lfr:
                u = (t - l0) / (l1 - l0)
                env = min(1.0, u / 0.25, (1 - u) / 0.3)
                if ci in ht_ve:                # vet sang khong nhuom len hai thanh
                    env *= min(1.0, max(0.0, (abs(2 * p - 1) - 0.7) / 0.3))
                frame = screen(frame, lfr[min(int((t - l0) * FPS_PHU), len(lfr) - 1)],
                               float(plan.get("lop_phu_do", LOP_PHU_DO.get(lnm, 0.25))) * env, float(plan.get("lop_phu_gamma", 1.0)))
        fv = float(plan.get("fade_vao", 0.8))   # mo dau: anh hien dan (tu do sang 'fade_tu'), chu tieu de hien du tu khung dau
        if not md and fv > 0 and t < fv:
            lo = float(plan.get("fade_tu", 0.2))
            u = t / fv
            k = lo + (1 - lo) * (u * u * (3 - 2 * u))
            frame = (frame.astype(np.float32) * k).astype(np.uint8)
        if f == f_bia:
            bia_base = np.array(frame, dtype=np.uint8, copy=True)
        if show_title and not md and t < t_tieu_de:  # tieu de tren 2 canh dau
            fr = frame.astype(np.float32)
            fade = min(1.0, (t_tieu_de - t) / mo_tieu_de) if mo_tieu_de else 1.0      # title card hien du ngay khung dau (anh bia TikTok)
            frame = (fr * (1 - t_a * fade) + t_rgb * t_a * fade).astype(np.uint8)
        if plan.get("vien"):                       # vien khung: mong | kep | goc | day | bo_goc
            if plan.get("vien_ca_clip"):
                frame = CF.border(frame, plan["vien"])
            elif show_title and not md:
                # mac dinh: vien chi di cung title card o dau, tat dan cung luc voi chu
                t_end = t_tieu_de
                if t < t_end:
                    k = min(1.0, (t_end - t) / 0.15)
                    bf = CF.border(frame, plan["vien"])
                    frame = bf if k >= 1 else cv2.addWeighted(bf, k, frame, 1 - k, 0)
        if lyric is not None and t >= t_lyric:
            frame = lyric.ve(np.ascontiguousarray(frame), t, None, anchors[i][1])
        fra = float(plan.get("fade_ra", 1.0))
        if t > total - fra:
            u = max(0.0, (total - t) / fra)
            frame = (frame.astype(np.float32) * (u * u * (3 - 2 * u))).astype(np.uint8)
        if cd and plan.get("danh_so_chuyen_dong") and i >= 2:      # in so hieu ung len hinh (de nguoi dung chon)
            frame = np.ascontiguousarray(frame).copy()
            ten = cd_canh[i]
            cv2.rectangle(frame, (30, 1700), (700, 1800), (0, 0, 0), -1)
            cv2.putText(frame, "%s %s" % (SO_CHUYEN_DONG.get(ten, "?"), ten), (50, 1770), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 220, 255), 4, cv2.LINE_AA)
        if XK:
            Image.fromarray(np.ascontiguousarray(frame)).save(XK["ra"], quality=90)
            print("Xem khung: %.2fs -> %s" % (t, XK["ra"]))
            return
        proc.stdin.write(np.ascontiguousarray(frame).tobytes())
        if f % max(1, nframes // 40) == 0 or f == nframes - 1:      # tien do cho phan mem (thanh % + thoi gian con lai)
            print("TIEN_DO %d/%d" % (f + 1, nframes), flush=True)
    proc.stdin.close()
    proc.wait()
    nfx = sum(1 for c in range(1, n_shots) if cut_name[c] != "cat_thang")
    print(f"Xong: {out}  {n_shots} canh, {total:.1f}s, {nfx} chuyen canh co hieu ung / {n_shots - 1} diem cat, "
          f"{len(set(used))} kieu")
    print("Thu tu chuyen canh:", ", ".join(cut_name[c] for c in range(1, n_shots)))
    # buoc cuoi: kiem tra chuan TikTok + chuan hoa do to (-14 LUFS) + ban khong nhac/ban nhe (ffmpeg-skill)
    if plan.get("kiem_tra", True):
        import kiem_tra
        kiem_tra.main(out)
    # anh bia (kieu 2) + caption/hashtag
    ve_chu = None
    if show_title and not md:
        ve_chu = lambda im: (im.astype(np.float32) * (1 - t_a) + t_rgb * t_a).astype(np.uint8)
    BC.sau_dung(plan, out, bia_base, ve_chu, t_bia, audio_src)


if __name__ == "__main__":
    main(sys.argv[1])
