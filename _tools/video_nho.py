# -*- coding: utf-8 -*-
"""Phan dung chung cho xoay_360.py va den_nhip.py: chon nhac + luoi nhip, tieu de + vien o dau, tat dan o cuoi, ghep nhac, kiem tra TikTok, bia + caption."""
import os, sys, time, subprocess, unicodedata
import numpy as np, cv2
from PIL import Image, ImageOps
import beat as BT, clip_edit as CE, clip_fx as CF, title_card as TC, kiem_tra as KT, bia_caption as BC
W, H, FPS = 1080, 1920, 30
RA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ket qua", "video")

def doc(f, canh=None):
    im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
    if canh: im.thumbnail((canh, canh), Image.LANCZOS)
    return np.asarray(im)

def tham_so(p):
    p.add_argument("--tieu_de", default=""); p.add_argument("--nhat", default=""); p.add_argument("--tk", default=""); p.add_argument("--nhac", default="ngau_nhien")
    p.add_argument("--dai", type=float, default=15); p.add_argument("--ra", default=""); p.add_argument("--nhap", action="store_true")

def nhac(a):
    m = CE.tim_nhac(a.nhac or "ngau_nhien", int(time.time()) % 99991, a.dai); i = BT.analyze(m)
    dai = min(a.dai, i["dur"] - 0.3); st = BT.best_window(i, dai); st = float(st[0] if isinstance(st, (tuple, list)) else st); st = max(0.0, min(st, i["dur"] - dai - 0.1)); g = BT.grid(i, st, dai)
    if g is None: beats, down, T = np.arange(0, dai, 0.5), np.arange(int(dai / 0.5) + 1) % 4 == 0, 0.5
    else: beats, down, T = np.asarray(g[0], float), np.asarray(g[1], bool), float(g[2])
    k = (beats >= 0) & (beats < dai); print("Nhac: %s | %.0f BPM | lay tu %.1fs" % (os.path.basename(m), 60 / T, st), flush=True)
    return m, st, dai, beats[k], down[:len(k)][k], T

def cat_doc(im, cx=0.5, cy=0.5, du=1.0):
    """cat 9:16 quanh (cx, cy), tra ve khung (W*du, H*du)"""
    h, w = im.shape[:2]; cw = min(w, h * W / H); ch = cw * H / W
    x, y = min(max(cx * w - cw / 2, 0), w - cw), min(max(cy * h - ch / 2, 0), h - ch); o = (int(W * du), int(H * du))
    c = im[int(y):int(round(y + ch)), int(x):int(round(x + cw))]
    return cv2.resize(c, o, interpolation=cv2.INTER_AREA if c.shape[1] > o[0] else cv2.INTER_CUBIC)

def zoom(im, k):
    if k <= 1.0005: return im
    M = np.float32([[k, 0, W / 2 * (1 - k)], [0, k, H / 2 * (1 - k)]]); return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

def xuat(a, ten, khung, total, m, st, t_td):
    en = unicodedata.normalize("NFC", a.tieu_de).strip().upper() or "SHOWCASE"; plan = {"tieu_de": en, "tieu_de_nhat": a.nhat.strip() or TC.DICH.get(en, "模型撮影" if en != "SHOWCASE" else "模型"), "tai_khoan": a.tk, "vien": "mong"}
    rgb, al = TC.render("nhat_anh", en, plan["tieu_de_nhat"]); c = TC.chan(a.tk)
    if c is not None: r2, a2 = c; rgb = rgb * al + r2 * a2 * (1 - al); al = al + a2 * (1 - al); rgb = rgb / np.maximum(al, 1e-6)
    os.makedirs(RA, exist_ok=True); goc = a.ra or "".join(x if x.isalnum() and ord(x) < 128 else "_" for x in en) + "_" + ten; v = os.path.join(RA, goc + ("_NHAP" if a.nhap else "") + ".mp4"); n = 2
    while os.path.exists(v) and not a.ra: v = os.path.join(RA, "%s_%d%s.mp4" % (goc, n, "_NHAP" if a.nhap else "")); n += 1
    wav = v[:-4] + "_tam.wav"; CE.build_audio({"fade_nhac": [0.6, 1.2]}, m, st, total, [], wav); fps = 15 if a.nhap else FPS
    p = subprocess.Popen([CF.ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(fps), "-i", "-", "-i", wav] + (CF.XUAT709_NHO + ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "26"] if a.nhap else CF.XUAT709 + ["-c:v", "libx264", "-preset", "medium", "-crf", "18"]) + ["-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", v], stdin=subprocess.PIPE)
    N = int(total * fps); base = None
    for f in range(N):
        t = f / fps; fr = khung(t)
        if t >= 0.9 and base is None: base = fr.copy()
        k = 1.0
        if t < 0.8: u = t / 0.8; k = 0.2 + 0.8 * u * u * (3 - 2 * u)
        if t > total - 1.2: u = max(0, (total - t) / 1.2); k *= u * u * (3 - 2 * u)
        if k < 1: fr = cv2.convertScaleAbs(fr, alpha=k)
        if t < t_td:
            q = min(1, (t_td - t) / 0.18); x = fr.astype(np.float32); fr = CF.border((x * (1 - al * q) + rgb * al * q).astype(np.uint8), "mong") if q >= 1 else cv2.addWeighted(CF.border((x * (1 - al * q) + rgb * al * q).astype(np.uint8), "mong"), q, fr, 1 - q, 0)
        p.stdin.write(np.ascontiguousarray(fr, np.uint8).tobytes())
        if f % 15 == 0: print("TIEN_DO %d/%d" % (f, N), flush=True)
    p.stdin.close(); p.wait(); os.remove(wav)
    if p.returncode: sys.exit("LOI ffmpeg")
    if not a.nhap: KT.main(v); BC.sau_dung(plan, v, base, lambda x: np.clip(x * (1 - al) + rgb * al, 0, 255).astype(np.uint8), 0.9, m)
    print("Xong:", v, flush=True); return v
