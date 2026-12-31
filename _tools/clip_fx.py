"""Thu vien xu ly clip goc (clip_fx).

PHAN A - SO CHE clip (chay bang FFmpeg, ghi ra file):
    probe(path)                      -> thong tin clip (kich thuoc, fps, do dai, HDR, am thanh)
    detect_bars(path)                -> tim vien den (letterbox/pillarbox), tra ve crop hoac None
    prep(src, dst, **opt)            -> bo vien den -> chong rung -> khu nhieu -> lam net -> 9:16 -> LUT
       chong_rung: "tat" | "nhe" | "vua" | "manh" | "khoa" (gia lap chan may, dung yen)
       khung:      "tu_dong" (mac dinh: bam theo mo hinh neu vua khung, khong thi nen_mo)
                   "bam"  (cat 9:16 va tu lia theo mo hinh)
                   "cat"  (cat lap day 9:16, khong vien)
                   "nen_mo" (giu nguyen khung hinh, nen phia sau la chinh clip lam mo - khong vien den)
       cx:         vi tri giu khi cat (0 = trai, 0.5 = giua, 1 = phai)
       lut:        "so 8" | "MOI 3" | "MAU 6" | chu/ma (A..S, T01..) | duong dan .cube, None = giu mau goc
       lut_do_manh: 0..1 (tron voi mau goc)
    score(path)                      -> diem net / on dinh theo tung 0.1s (de chon doan dep)

    color_stats / color_ref / color_match -> dong bo mau giua cac clip

PHAN B - TOC DO (anh xa thoi gian trong 1 canh):
    SPEEDS[ten] = (ham q->giay nguon / do dai canh, mo ta)
       thuong, nhanh, cham, sieu_cham, ramp (nhanh->cham), ramp_nguoc (cham->nhanh),
       dao (tua nguoc), dung_hinh (chay roi dung hinh)
    interp(A, B, a)                  -> noi suy khung bang optical flow (cho slow-mo muot)

PHAN C - HIEU UNG KHUNG HINH (ap tung khung):
    FX[ten] = (ham(img, ctx) -> img, mo ta)
       ctx: t (giay), since_cut (giay tu diem cat gan nhat), shot (so canh), seed, beats (giay cac beat)
"""
import os, re, json, math, shutil, subprocess
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
import cv2
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1080, 1920, 30
PRESET_DIR = os.path.join(_GOC, r"preset")


# =====================================================================
# PHAN A - SO CHE
# =====================================================================
def _run(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, errors="ignore", cwd=cwd)
    return r


def probe(path):
    r = _run([ff, "-hide_banner", "-i", path]).stderr
    info = {"path": path}
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
    info["dur"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0
    v = re.search(r"Stream #\S+.*Video: (.*)", r)
    vl = v.group(1) if v else ""
    m = re.search(r", (\d{2,5})x(\d{2,5})", vl)
    w, h = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    rot = re.search(r"rotation of (-?[\d.]+)", r) or re.search(r"rotate\s*:\s*(-?\d+)", r)
    if rot and abs(round(float(rot.group(1)))) % 180 == 90:
        w, h = h, w
    info["w"], info["h"] = w, h
    m = re.search(r"([\d.]+) fps", vl)
    info["fps"] = float(m.group(1)) if m else 30.0
    info["hdr"] = bool(re.search(r"arib-std-b67|smpte2084|bt2020", vl))
    info["audio"] = "Audio:" in r
    return info


# ---- mau: moi video xuat ra theo bt709 va co ghi nhan (2026-12-28) ----
# ffmpeg de mac dinh thi doi RGB <-> YUV theo bt601, con trinh duyet, dien thoai doc HD theo bt709 -> do nga cam, xanh la dam len.
VF709 = ("scale=out_color_matrix=bt709:out_range=tv:flags=bicubic+accurate_rnd+full_chroma_int,format=yuv420p,"
         "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv")
XUAT709 = ["-vf", VF709, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
XUAT709_NHO = ["-vf", VF709.replace("scale=", "scale=540:960:", 1)] + XUAT709[2:]      # ban nhap 540x960
_MT = {}


def ma_tran(path):
    """Ma tran mau cua 1 video: bt601 hay bt709 (video khong ghi nhan: HD = bt709, nho = bt601 - giong trinh duyet)."""
    if path not in _MT:
        v = (re.search(r"Stream #\S+.*Video: (.*)", _run([ff, "-hide_banner", "-i", path]).stderr) or [0, ""])[1]
        i = probe(path)
        _MT[path] = "bt601" if re.search(r"smpte170m|bt470bg", v) or ("bt709" not in v and min(i["w"], i["h"]) < 576) else "bt709"
    return _MT[path]


# cv2.VideoCapture luon doc theo bt601: nhan ma tran nay (RGB) de ra dung mau bt709
def _yuv(kr, kb):
    kg = 1 - kr - kb
    return np.array([[kr, kg, kb], [-kr / (2 - 2 * kb), -kg / (2 - 2 * kb), .5], [.5, -kg / (2 - 2 * kr), -kb / (2 - 2 * kr)]])


_M709 = np.linalg.inv(_yuv(.2126, .0722)) @ _yuv(.299, .114)


def cv2_709(rgb):
    return cv2.transform(rgb, _M709)


def detect_bars(path, dur=None):
    """Tim vien den bang cropdetect tren nhieu doan clip. Chi tra ve crop khi vien > 2%."""
    info = probe(path)
    dur = dur or info["dur"]
    found = []
    for s in np.linspace(0, max(dur - 1.0, 0), 4):
        r = _run([ff, "-hide_banner", "-ss", f"{s:.2f}", "-i", path, "-t", "1", "-vf",
                  "cropdetect=limit=24:round=2:reset=0", "-an", "-f", "null", "-"]).stderr
        c = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r)
        if c:
            found.append(tuple(map(int, c[-1])))
    if not found:
        return None
    # lay khung lon nhat (an toan, khong cat vao hinh)
    cw = max(c[0] for c in found); ch = max(c[1] for c in found)
    cx = min(c[2] for c in found); cy = min(c[3] for c in found)
    if cw >= info["w"] * 0.96 and ch >= info["h"] * 0.96:
        return None
    return (cw, ch, cx, cy)


STAB = {  # (shakiness, smoothing, tripod)
    "nhe": (4, 8, 0),
    "vua": (6, 18, 0),
    "manh": (8, 35, 0),
    "khoa": (8, 0, 1),
}


def _lut_path(lut):
    if not lut:
        return None
    import lut as LUT          # hieu ca cach goi "so 8", "MOI 3", "MAU 6"
    return LUT.find(lut)


def prep(src, dst, chong_rung="vua", khung="tu_dong", cx=0.5, lut=None, lut_do_manh=1.0, net=0.6, khu_nhieu=1.5,
         sang=0.0, tuong_phan=1.0, bao_hoa=1.0, bo_vien=True, log=print):
    """So che 1 clip -> 1080x1920 30fps, khong vien den. Tra ve dict thong tin."""
    info = probe(src)
    work = os.path.dirname(os.path.abspath(dst))
    os.makedirs(work, exist_ok=True)
    base = os.path.splitext(os.path.basename(dst))[0]
    pre = [f"fps={FPS}"] + ([] if info["hdr"] else [f"scale=in_color_matrix={ma_tran(src)}:out_color_matrix=bt709:out_range=tv", VF709.split(",")[-1]])   # ha ve 30 truoc khi chong rung: clip 60 khung/giay nhanh gap doi
    bars = detect_bars(src) if bo_vien else None
    if bars:
        pre.append("crop=%d:%d:%d:%d" % bars)
        iw, ih = bars[0], bars[1]
    else:
        iw, ih = info["w"], info["h"]
    k = max(W / iw, H / ih) * 1.12  # clip 4K: thu nho truoc (chua du 12% cho chong rung), nhanh hon nhieu, khong mat net
    if k < 0.9:
        iw, ih = int(round(iw * k / 2)) * 2, int(round(ih * k / 2)) * 2
        pre.append(f"scale={iw}:{ih}:flags=lanczos")
    if info["hdr"]:  # HDR (HLG/PQ) cua dien thoai -> SDR. Trang thuong = 203 nit; mobius giu nguyen vung toi-vua, chi nen vung choi
        pre.append("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.7:desat=0:peak=4.9,"
                   "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
    # --- chong rung 2 buoc (vid.stab). File .trf de cung thu muc, goi bang ten tuong doi (tranh dau ':' cua o G:)
    stab = []
    if chong_rung and chong_rung != "tat":
        sh, sm, tri = STAB[chong_rung]
        trf = base + ".trf"
        det = ",".join(pre + [f"vidstabdetect=shakiness={sh}:accuracy=15:stepsize=6:tripod={tri}:result={trf}"])
        r = _run([ff, "-hide_banner", "-y", "-i", os.path.abspath(src), "-vf", det, "-an", "-f", "null", "-"], cwd=work)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-800:])
        # optzoom=1: phong to vua du de khong bao gio lo vien den
        stab.append(f"vidstabtransform=input={trf}:smoothing={sm}:tripod={tri}:optzoom=1:zoomspeed=0.25:"
                    f"interpol=bicubic:crop=black")
    clean = []
    if khu_nhieu:
        clean.append(f"hqdn3d={khu_nhieu}:{khu_nhieu}:{khu_nhieu * 4}:{khu_nhieu * 4}")
    if net:
        clean.append(f"unsharp=5:5:{net}:3:3:0")
    if sang or tuong_phan != 1.0 or bao_hoa != 1.0:
        clean.append(f"eq=brightness={sang}:contrast={tuong_phan}:saturation={bao_hoa}")
    lp = _lut_path(lut)
    lut_f = []
    if lp:
        if float(lut_do_manh) < 1:
            import lut as LUT
            LUT.ghi_pha(lp, float(lut_do_manh), os.path.join(work, "_lut.cube"))
        else:
            shutil.copy(lp, os.path.join(work, "_lut.cube"))
        lut_f = ["lut3d=_lut.cube"]
    head = ",".join(pre + stab + clean)
    sc = max(W / iw, H / ih)
    sw, sh = int(round(iw * sc / 2)) * 2, int(round(ih * sc / 2)) * 2
    room = sw - W > 8 or sh - H > 8
    trk = None
    if khung in ("tu_dong", "bam") and room:
        trk = track_subject(src, head, sw, sh, work)
    if khung == "tu_dong":
        # mo hinh vua khung 9:16 -> cat + bam theo; mo hinh qua rong (clip ngang chup toan canh) -> nen mo
        if not room:
            khung = "cat"
        elif trk is not None and trk["spread"] <= W / sw * 1.05:
            khung = "bam"
        else:
            khung = "nen_mo"
    tail = ("," + lut_f[0] if lut_f else "") + ","+ VF709 + "[v]"
    if khung == "nen_mo":
        graph = (f"[0:v]{head},split[a][b];"
                 f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                 f"gblur=sigma=40,eq=brightness=-0.10:saturation=0.8[bg];"
                 f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
                 f"[bg][fg]overlay=(W-w)/2:(H-h)/2" + tail)
    elif khung == "bam" and trk is not None:
        cmdf = base + ".cmd"
        with open(os.path.join(work, cmdf), "w") as f:
            for t, x, y in zip(trk["t"], trk["x"], trk["y"]):
                f.write(f"{t:.3f} crop@trk x {x:d}, crop@trk y {y:d};\n")
        graph = (f"[0:v]{head},scale={sw}:{sh},sendcmd=f={cmdf},"
                 f"crop@trk={W}:{H}:{trk['x'][0]}:{trk['y'][0]}" + tail)
    else:
        # cat 9:16 co dinh theo cx (0..1)
        khung = "cat"
        graph = (f"[0:v]{head},scale={sw}:{sh},"
                 f"crop={W}:{H}:{int((sw - W) * cx)}:{(sh - H) // 2}" + tail)
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-i", os.path.abspath(src),
           "-filter_complex", graph, "-map", "[v]"]
    if info["audio"]:
        cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "192k"]
    cmd += XUAT709[2:] + ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-movflags", "+faststart",
            os.path.basename(dst)]
    r = _run(cmd, cwd=work)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-1500:])
    log(f"  so che xong {os.path.basename(src)}: {info['w']}x{info['h']} {info['dur']:.1f}s"
        f"{' HDR->SDR' if info['hdr'] else ''}{' bo vien %dx%d' % bars[:2] if bars else ''}"
        f" chong rung={chong_rung} khung={khung}{' LUT ' + str(lut) if lut else ''}")
    return {"src": src, "dst": dst, "bars": bars, **{k: info[k] for k in ("dur", "w", "h", "hdr", "audio")}}


def subject_box(fr):
    """Tim mo hinh trong khung (anh nho RGB): khac mau nen (lay tu mep anh) + nhieu chi tiet.
    Tra ve (tam x, tam y, do rong) theo ti le 0..1."""
    h, w = fr.shape[:2]
    lab = cv2.cvtColor(fr, cv2.COLOR_RGB2LAB).astype(np.float32)
    b = max(2, int(min(h, w) * 0.06))
    border = np.concatenate([lab[:b].reshape(-1, 3), lab[-b:].reshape(-1, 3),
                             lab[:, :b].reshape(-1, 3), lab[:, -b:].reshape(-1, 3)])
    bg = np.median(border, 0)
    dist = np.linalg.norm(lab - bg, axis=2)
    g = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY).astype(np.float32)
    grad = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F)), (0, 0), 2)
    wgt = np.clip(dist / (np.percentile(dist, 95) + 1e-6), 0, 1) ** 1.5 * (0.5 + grad / (grad.max() + 1e-6))
    wgt[wgt < 0.15 * wgt.max()] = 0
    tot = wgt.sum() + 1e-6
    xs = wgt.sum(0) / tot
    ys = wgt.sum(1) / tot
    cxr = float((xs * np.arange(w)).sum() / w)
    cyr = float((ys * np.arange(h)).sum() / h)
    cdf = np.cumsum(xs)
    spread = float((np.searchsorted(cdf, 0.9) - np.searchsorted(cdf, 0.1)) / w)
    return cxr, cyr, spread


def track_subject(src, head, sw, sh, work, step=0.1):
    """Theo doi mo hinh suot clip -> duong cat muot (x, y tung khung 30fps) cho khung 9:16."""
    dw, dh = max(sw // 6 // 2 * 2, 16), max(sh // 6 // 2 * 2, 16)
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-i", os.path.abspath(src), "-vf",
           f"{head},scale={dw}:{dh},fps={int(1 / step)}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, cwd=work).stdout
    n = len(raw) // (dw * dh * 3)
    if n < 2:
        return None
    fr = np.frombuffer(raw[:n * dw * dh * 3], np.uint8).reshape(n, dh, dw, 3)
    box = np.array([subject_box(f) for f in fr])
    # loc: trung vi chong nhay + lam muot ~1s, gioi han toc do lia
    def smooth(v, sig):
        v = np.array([np.median(v[max(0, i - 3):i + 4]) for i in range(len(v))])
        k = np.exp(-0.5 * (np.arange(-3 * sig, 3 * sig + 1) / sig) ** 2); k /= k.sum()
        return np.convolve(np.pad(v, 3 * sig, mode="edge"), k, "valid")
    cx = smooth(box[:, 0], 6)
    cy = smooth(box[:, 1], 6)
    t30 = np.arange(int(n * step * FPS)) / FPS
    tt = np.arange(n) * step
    x = np.clip(np.interp(t30, tt, cx) * sw - W / 2, 0, sw - W).astype(int)
    y = np.clip(np.interp(t30, tt, cy) * sh - H / 2, 0, sh - H).astype(int)
    return {"t": t30, "x": x, "y": y, "spread": float(np.percentile(box[:, 2], 80))}


def read_frames(path, start, dur, w=W, h=H, fps=FPS):
    """Doc khung hinh [start, start+dur] -> list numpy RGB."""
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-ss", f"{max(start, 0):.3f}", "-i", path,
           "-t", f"{dur:.3f}", "-vf", f"fps={fps},scale={w}:{h}:in_color_matrix={ma_tran(path)}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (w * h * 3)
    a = np.frombuffer(raw[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)
    return [a[i] for i in range(n)]


def score(path, step=0.1):
    """Diem tung 0.1s: do net (Laplacian) va do on dinh (it rung giat). Tra ve (times, net, dong, diem)."""
    fr = read_frames(path, 0, 1e5, 270, 480, int(round(1 / step)))
    sharp, motion = [], []
    prev = None
    for f in fr:
        g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
        sharp.append(cv2.Laplacian(g, cv2.CV_64F).var())
        motion.append(0.0 if prev is None else float(np.mean(cv2.absdiff(g, prev))))
        prev = g
    sharp, motion = np.array(sharp), np.array(motion)
    if len(sharp) == 0:
        return np.array([]), sharp, motion, sharp
    if len(motion) > 1:
        motion[0] = motion[1]
    s_n = sharp / (np.percentile(sharp, 90) + 1e-6)
    m_n = motion / (np.percentile(motion, 90) + 1e-6)
    # net cao, chuyen dong vua phai (khong dung chet, khong giat)
    sc = np.clip(s_n, 0, 1.2) - 0.35 * np.clip(m_n - 1.0, 0, 3)
    t = np.arange(len(sharp)) * step
    return t, sharp, motion, sc


def color_stats(path, n=12):
    """Trung binh + do lech mau (Lab) cua clip, lay mau n khung."""
    fr = read_frames(path, 0, 1e5, 180, 320, 3)
    if not fr:
        return None
    idx = np.linspace(0, len(fr) - 1, min(n, len(fr))).astype(int)
    lab = np.concatenate([cv2.cvtColor(fr[i].astype(np.float32) / 255, cv2.COLOR_RGB2LAB).reshape(-1, 3) for i in idx])
    return lab.mean(0), lab.std(0) + 1e-3


def color_ref(stats):
    st = [s for s in stats if s is not None]
    return np.median([s[0] for s in st], 0), np.median([s[1] for s in st], 0)


def color_match(img, src, ref, strength=0.7):
    """Dua mau clip ve tong chung (chuyen thong ke Lab), giu mot phan mau goc theo strength."""
    if src is None or strength <= 0:
        return img
    (m1, s1), (m2, s2) = src, ref
    scale = 1 + (np.clip(s2 / s1, 0.6, 1.6) - 1) * strength
    shift = (m2 - m1) * strength
    lab = cv2.cvtColor(img.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    lab = (lab - m1) * scale + m1 + shift
    out = cv2.cvtColor(lab.astype(np.float32), cv2.COLOR_LAB2RGB)
    return np.clip(out * 255, 0, 255).astype(np.uint8)


# =====================================================================
# PHAN B - TOC DO
# =====================================================================
def _integrate(v, n=200):
    """Tu ham toc do v(q) -> ham q -> vi tri (don vi = do dai canh)."""
    qs = np.linspace(0, 1, n + 1)
    vs = np.array([v(q) for q in qs])
    pos = np.concatenate([[0], np.cumsum((vs[1:] + vs[:-1]) / 2 / n)])
    return lambda q: float(np.interp(q, qs, pos))


def _smooth(p):
    return p * p * (3 - 2 * p)


SPEEDS = {
    "thuong": (lambda q: q, "Toc do goc 1x"),
    "nhanh": (lambda q: 2.0 * q, "Nhanh 2x"),
    "cham": (lambda q: 0.5 * q, "Cham 0.5x (noi suy muot)"),
    "sieu_cham": (lambda q: 0.3 * q, "Sieu cham 0.3x"),
    "ramp": (_integrate(lambda q: 2.4 - 2.05 * _smooth(min(q / 0.6, 1))), "Nhanh 2.4x roi ham lai 0.35x"),
    "ramp_nguoc": (_integrate(lambda q: 0.35 + 2.05 * _smooth(max((q - 0.4) / 0.6, 0))), "Cham 0.35x roi tang toc 2.4x"),
    "ramp_giua": (_integrate(lambda q: 0.3 + 2.0 * (1 - math.sin(math.pi * q))), "Nhanh - cham o giua - nhanh"),
    "dao": (lambda q: 1.0 - q, "Tua nguoc 1x"),
    "dung_hinh": (lambda q: min(q, 0.55), "Chay roi dung hinh"),
}


def speed_span(name, L):
    """So giay nguon can dung cho canh dai L giay."""
    f = SPEEDS[name][0]
    vals = [f(q) for q in np.linspace(0, 1, 50)]
    return (max(vals) - min(vals)) * L, min(vals) * L


_flow_cache = {}


def interp(A, B, a):
    """Noi suy khung giua A va B (a 0..1) bang optical flow, nhe va nhanh."""
    if a < 0.02:
        return A
    if a > 0.98:
        return B
    key = (id(A), id(B))
    if key not in _flow_cache:
        _flow_cache.clear()
        s = 4
        ga = cv2.cvtColor(cv2.resize(A, (A.shape[1] // s, A.shape[0] // s)), cv2.COLOR_RGB2GRAY)
        gb = cv2.cvtColor(cv2.resize(B, (B.shape[1] // s, B.shape[0] // s)), cv2.COLOR_RGB2GRAY)
        fab = cv2.calcOpticalFlowFarneback(ga, gb, None, 0.5, 3, 21, 3, 5, 1.1, 0)
        fba = cv2.calcOpticalFlowFarneback(gb, ga, None, 0.5, 3, 21, 3, 5, 1.1, 0)
        up = lambda f: cv2.resize(f, (A.shape[1], A.shape[0])) * s
        _flow_cache[key] = (up(fab), up(fba))
    fab, fba = _flow_cache[key]
    h, w = A.shape[:2]
    a = float(a)
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    f32 = np.float32
    wa = cv2.remap(A, (gx - fba[..., 0] * a).astype(f32), (gy - fba[..., 1] * a).astype(f32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    wb = cv2.remap(B, (gx - fab[..., 0] * (1 - a)).astype(f32), (gy - fab[..., 1] * (1 - a)).astype(f32), cv2.INTER_LINEAR,
                   borderMode=cv2.BORDER_REFLECT)
    return cv2.addWeighted(wa, 1 - a, wb, a, 0)


def frame_at(frames, pos_s, fps=FPS, smooth=True):
    """Lay khung tai vi tri pos_s (giay, tinh tu dau list); noi suy neu nam giua 2 khung."""
    x = min(max(pos_s * fps, 0), len(frames) - 1)
    i = int(x)
    a = x - i
    if not smooth or i + 1 >= len(frames) or a < 0.08:
        return frames[i]
    if a > 0.92:
        return frames[i + 1]
    return interp(frames[i], frames[i + 1], a)


# =====================================================================
# PHAN C - HIEU UNG KHUNG HINH
# =====================================================================
def _aff(img, ang, sc, dx=0, dy=0):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, sc)
    M[0, 2] += dx; M[1, 2] += dy
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


_cache = {}


def _vig(h, w, k):
    key = ("v", h, w, k)
    if key not in _cache:
        y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
        r = np.sqrt(x * x * 0.8 + y * y)
        _cache[key] = (1 - k * np.clip(r - 0.45, 0, None) ** 1.6)[..., None].astype(np.float32)
    return _cache[key]


def fx_zoom_dap(img, c):
    """Zoom nay theo nhip: moi diem cat phong 9% roi thu ve."""
    s = c["since_cut"]
    if s > 0.25:
        return img
    k = 1 + 0.09 * (1 - s / 0.25) ** 2
    return _aff(img, 0, k)


def fx_rung_nhip(img, c):
    s = c["since_cut"]
    if s > 0.2:
        return img
    a = (1 - s / 0.2) * 22
    rng = np.random.default_rng(int(c["t"] * 1000))
    return _aff(img, rng.uniform(-1, 1) * a * 0.06, 1.03, rng.uniform(-1, 1) * a, rng.uniform(-1, 1) * a)


def fx_tach_rgb_nhip(img, c):
    s = c["since_cut"]
    if s > 0.18:
        return img
    d = int(18 * (1 - s / 0.18)) + 1
    out = img.copy()
    out[..., 0] = np.roll(img[..., 0], d, axis=1)
    out[..., 2] = np.roll(img[..., 2], -d, axis=1)
    return out


def fx_sang_nhip(img, c):
    """Loe sang nhe moi nhip (khong trang xoa nhu chop)."""
    s = c["since_cut"]
    if s > 0.15:
        return img
    k = 0.35 * (1 - s / 0.15)
    return cv2.addWeighted(img, 1, np.full_like(img, 255), k, 0)


def fx_vignette(img, c):
    return (img.astype(np.float32) * _vig(img.shape[0], img.shape[1], 0.55)).astype(np.uint8)


def fx_hat_phim(img, c):
    # hat to vua (tao o nua do phan giai) - nhin nhu film ma khong lam file qua nang
    h, w = img.shape[:2]
    rng = np.random.default_rng(int(c["t"] * FPS))
    n = rng.normal(0, 4.5, (h // 2, w // 2)).astype(np.float32)
    n = cv2.resize(n, (w, h), interpolation=cv2.INTER_LINEAR)[..., None]
    return np.clip(img.astype(np.float32) + n, 0, 255).astype(np.uint8)


def fx_glow(img, c):
    """Phat sang vung sang (bloom) - hop mo hinh co LED/den."""
    small = cv2.resize(img, (img.shape[1] // 4, img.shape[0] // 4))
    lum = small.max(axis=2).astype(np.float32)
    # chi lay diem sang nhat (LED, den, kim loai). Nen trang sang deu se khong bi loe mo
    thr = max(215.0, float(np.percentile(lum, 97)))
    br = np.clip(small.astype(np.float32) - thr, 0, None) * (255 / max(255 - thr, 1)) * 0.8
    br = cv2.GaussianBlur(br, (0, 0), 12)
    br = cv2.resize(br, (img.shape[1], img.shape[0]))
    return np.clip(img.astype(np.float32) + br * 0.45, 0, 255).astype(np.uint8)


def fx_ro_sang(img, c):
    """Vet sang am (light leak) troi cham qua khung."""
    h, w = img.shape[:2]
    key = ("leak", h, w)
    if key not in _cache:
        y, x = np.ogrid[0:h, 0:w]
        _cache[key] = (x.astype(np.float32) / w, y.astype(np.float32) / h)
    X, Y = _cache[key]
    ph = c["t"] * 0.35 + c.get("seed", 0)
    cx, cy = 0.5 + 0.6 * math.sin(ph), 0.3 + 0.4 * math.cos(ph * 0.7)
    m = np.exp(-(((X - cx) / 0.45) ** 2 + ((Y - cy) / 0.35) ** 2))[..., None] * 0.55
    col = np.array([255, 140, 60], np.float32)
    f = img.astype(np.float32)
    return np.clip(f + (255 - f) * m * col / 255, 0, 255).astype(np.uint8)


def fx_vien_dien_anh(img, c):
    """2 thanh den tren/duoi kieu dien anh (co chu y, khong phai loi vien)."""
    h = img.shape[0]
    b = int(h * 0.09)
    out = img.copy()
    out[:b] = 0; out[-b:] = 0
    return out


def fx_den_trang(img, c):
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    g = cv2.convertScaleAbs(g, alpha=1.15, beta=-12)
    return cv2.cvtColor(g, cv2.COLOR_GRAY2RGB)


def fx_net(img, c):
    bl = cv2.GaussianBlur(img, (0, 0), 1.6)
    return cv2.addWeighted(img, 1.5, bl, -0.5, 0)


def fx_mo_toc_do(img, c):
    """Mo chuyen dong hong tam ngay sau diem cat (cam giac lao toi)."""
    s = c["since_cut"]
    if s > 0.2:
        return img
    k = 1 - s / 0.2
    acc = img.astype(np.float32)
    for i in range(1, 6):
        acc += _aff(img, 0, 1 + 0.012 * i * k).astype(np.float32)
    return (acc / 6).astype(np.uint8)


# ---------- lac lu (can ctx["beats"]: danh sach giay cac beat) ----------
def _beat_pos(c):
    """Tra ve (k, q, chu ky): beat thu k dang dien ra, q 0..1 trong beat."""
    b = c.get("beats")
    t = c["t"]
    if b is None or len(b) < 2:
        per = 0.6
        return int(t / per), (t / per) % 1, per
    b = np.asarray(b)
    k = int(np.searchsorted(b, t, side="right")) - 1
    if k < 0:
        per = b[1] - b[0]
        return -1, 1 + (t - b[0]) / per, per
    if k >= len(b) - 1:
        per = b[-1] - b[-2]
        x = (t - b[-1]) / per
        return k + int(x), x % 1, per
    per = b[k + 1] - b[k]
    return k, (t - b[k]) / per, per


def fx_lac_lu(img, c):
    """Lac lu theo nhip: nghieng trai/phai dung beat, nhu dau nhun theo nhac."""
    k, q, _ = _beat_pos(c)
    ph = math.pi * (k + q)
    a = 3.2 * math.cos(ph) * c.get("muc", 1.0)   # dinh nghieng ngay tren beat, doi ben moi beat
    lift = abs(math.sin(ph))                     # nhun nhe giua 2 beat
    return _aff(img, a, 1.075 + 0.01 * lift, -a * 7, -lift * 10)


def fx_dung_dua(img, c):
    """Dung dua nhe lien tuc nhu may cam tay dang tho - hop canh cham."""
    k = c.get("muc", 1.0) * 0.45                # 0.45: lac nhe hon (theo y nguoi dung); muc 0 = dung yen
    t = c["t"] + c.get("seed", 0) * 3.7
    a = (1.1 * math.sin(t * 0.9) + 0.45 * math.sin(t * 2.3 + 1.0)) * k
    dx = (14 * math.sin(t * 0.7 + 2.0) + 5 * math.sin(t * 1.9)) * k
    dy = 10 * math.sin(t * 0.8 + 0.5) * k
    return _aff(img, a, 1.035, dx, dy)


def fx_troi_cham(img, c):
    """Troi cham 1 chieu trong moi canh (nhu may lia rat cham): phan lon sang trai, thinh thoang sang phai.
    Khong lac qua lai -> khong chong mat. ctx can: shot, since_cut, len (do dai canh), muc_canh (toc do canh)."""
    shot = c.get("shot", 0)
    # rai deu: cu khoang 4 canh thi 1 canh troi sang phai (vi tri lech nhe theo seed), con lai sang trai
    d = 1 if (shot + c.get("seed", 0)) % 4 == 3 else -1
    L = max(c.get("len", 1.0), 0.1)
    v = 26.0 * c.get("muc_canh", 1.0)             # px/giay - rat cham
    off = d * v * (min(c.get("since_cut", 0.0), L) - L / 2)
    off = max(-28.0, min(28.0, off))
    return _aff(img, 0, 1.055, off, 0)


def fx_troi_lac(img, c):
    """Troi cham 1 chieu + nghieng that cham DUNG 1 CHIEU trong moi canh (khong lac qua lai trong 1 canh).
    Canh sau nghieng nguoc lai canh truoc -> nhin chung van co cam giac lac lu nhung rat em."""
    shot = c.get("shot", 0)
    d = 1 if (shot + c.get("seed", 0)) % 4 == 3 else -1      # huong troi (da so sang trai)
    L = max(c.get("len", 1.0), 0.1)
    s = min(max(c.get("since_cut", 0.0), 0.0), L)
    q = s / L
    k = c.get("muc_canh", 1.0)
    off = max(-26.0, min(26.0, d * 24.0 * k * (s - L / 2)))
    e = q * q * (3 - 2 * q)                                     # em dau em cuoi
    rot_dir = 1 if shot % 2 == 0 else -1                        # doi chieu nghieng moi canh
    ang = rot_dir * 0.7 * k * (2 * e - 1)                       # tu -0.7 do -> +0.7 do, chi 1 lan
    return _aff(img, ang, 1.075, off, 0)


def fx_troi_nhe(img, c):
    """Nhu dung_dua cua ban v7 (nguoi dung thich nhat) nhung KHONG nghieng: chi troi ngang/doc that cham."""
    k = c.get("muc", 1.0)
    t = c["t"] + c.get("seed", 0) * 3.7
    dx = (14 * math.sin(t * 0.7 + 2.0) + 5 * math.sin(t * 1.9)) * k
    dy = 10 * math.sin(t * 0.8 + 0.5) * k
    return _aff(img, 0, 1.06, dx, dy)


def sway_level(t, windows, base=1.0, ramp=0.2):
    """Muc lac/dung dua tai giay t: tat han trong cua so chuyen canh (zoom, xoay...), tang/giam mem ramp giay."""
    k = 1.0
    for a, b in windows:
        if a - ramp < t < b + ramp:
            d = max(a - t, t - b, 0.0)
            k = min(k, d / ramp)
    return base * k


def fx_lac_manh(img, c):
    """Lac manh co nhun: moi beat giat nghieng 5 do roi nay ve nhu lo xo, kem zoom."""
    k, q, per = _beat_pos(c)
    s = q * per                                  # giay tu beat gan nhat
    side = 1 if k % 2 == 0 else -1
    spring = math.exp(-7.5 * s) * math.cos(17 * s)
    a = side * 5.0 * spring * c.get("muc", 1.0)
    z = 1.08 + 0.05 * math.exp(-10 * s)
    return _aff(img, a, z, -a * 9, 0)


FX = {
    "lac_lu": (fx_lac_lu, "Lac lu trai/phai theo nhip"),
    "troi_nhe": (fx_troi_nhe, "Troi nhe nhu ban v7, khong nghieng - cong thuc nguoi dung thich"),
    "troi_lac": (fx_troi_lac, "Troi cham + nghieng cham 1 chieu moi canh (nguoi dung thay chong mat - khong dung)"),
    "troi_cham": (fx_troi_cham, "Troi cham 1 chieu moi canh (trai, thinh thoang phai) - mac dinh"),
    "dung_dua": (fx_dung_dua, "Dung dua nhe lien tuc (cinematic)"),
    "lac_manh": (fx_lac_manh, "Lac manh co nhun moi beat"),
    "zoom_dap": (fx_zoom_dap, "Zoom nay 9% moi nhip"),
    "rung_nhip": (fx_rung_nhip, "Rung giat ngan moi nhip"),
    "tach_rgb_nhip": (fx_tach_rgb_nhip, "Tach mau RGB moi nhip"),
    "sang_nhip": (fx_sang_nhip, "Loe sang nhe moi nhip"),
    "mo_toc_do": (fx_mo_toc_do, "Mo toc do hong tam moi nhip"),
    "vignette": (fx_vignette, "Toi 4 goc"),
    "hat_phim": (fx_hat_phim, "Hat film"),
    "glow": (fx_glow, "Phat sang diem sang nhat (LED, den) - hop canh toi"),
    "ro_sang": (fx_ro_sang, "Vet sang am troi qua (light leak)"),
    "vien_dien_anh": (fx_vien_dien_anh, "Thanh den dien anh tren/duoi"),
    "den_trang": (fx_den_trang, "Den trang tuong phan"),
    "net": (fx_net, "Lam net them"),
}


def apply_fx(img, names, ctx):
    for n in names:
        img = FX[n][0](img, ctx)
    return img


if __name__ == "__main__":
    print("PHAN A - so che: chong_rung", list(STAB), "| khung: cat, nen_mo | lut A..F")
    print("PHAN B - toc do:")
    for k, v in SPEEDS.items():
        print(f"  {k:12s} {v[1]}")
    print("PHAN C - hieu ung:")
    for k, v in FX.items():
        print(f"  {k:15s} {v[1]}")


# =====================================================================
# VIEN KHUNG (ap len khung hinh cuoi cung)
# =====================================================================
_border_cache = {}


def border(img, kieu="mong", mau=(255, 255, 255)):
    """Vien quanh video. kieu: mong | kep | goc | day | bo_goc | None."""
    if not kieu:
        return img
    h, w = img.shape[:2]
    col = tuple(int(c) for c in mau)
    if kieu == "bo_goc":
        # video thu nho 92%, bo goc tron, nen la chinh khung do lam mo + toi
        k = ("bo_goc", w, h)
        if k not in _border_cache:
            iw, ih = int(w * 0.92), int(h * 0.92)
            m = np.zeros((ih, iw), np.uint8)
            r = 42
            cv2.rectangle(m, (r, 0), (iw - r, ih), 255, -1)
            cv2.rectangle(m, (0, r), (iw, ih - r), 255, -1)
            for cx, cy in ((r, r), (iw - r, r), (r, ih - r), (iw - r, ih - r)):
                cv2.circle(m, (cx, cy), r, 255, -1, lineType=cv2.LINE_AA)
            _border_cache[k] = (iw, ih, cv2.GaussianBlur(m, (3, 3), 0).astype(np.float32)[..., None] / 255)
        iw, ih, m = _border_cache[k]
        small = cv2.resize(img, (w // 8, h // 8))
        bg = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (w, h)).astype(np.float32) * 0.45
        fg = cv2.resize(img, (iw, ih), interpolation=cv2.INTER_AREA).astype(np.float32)
        x0, y0 = (w - iw) // 2, (h - ih) // 2
        roi = bg[y0:y0 + ih, x0:x0 + iw]
        bg[y0:y0 + ih, x0:x0 + iw] = roi * (1 - m) + fg * m
        return bg.astype(np.uint8)
    out = img.copy()
    if kieu == "day":
        t = 34
        out[:t] = col; out[-t:] = col; out[:, :t] = col; out[:, -t:] = col
        return out
    if kieu in ("mong", "kep"):
        g = 40
        cv2.rectangle(out, (g, g), (w - g, h - g), col, 3, lineType=cv2.LINE_AA)
        if kieu == "kep":
            g2 = 54
            cv2.rectangle(out, (g2, g2), (w - g2, h - g2), col, 1, lineType=cv2.LINE_AA)
        return out
    if kieu == "goc":
        g, L = 44, 90                      # 4 goc vuong nhu khung ngam may anh
        for (x, y, sx, sy) in ((g, g, 1, 1), (w - g, g, -1, 1), (g, h - g, 1, -1), (w - g, h - g, -1, -1)):
            cv2.line(out, (x, y), (x + sx * L, y), col, 4, lineType=cv2.LINE_AA)
            cv2.line(out, (x, y), (x, y + sy * L), col, 4, lineType=cv2.LINE_AA)
        return out
    return img
