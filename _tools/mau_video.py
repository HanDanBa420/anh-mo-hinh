# -*- coding: utf-8 -*-
"""Doi mau CA VIDEO bang LUT (.cube) + chinh sang, tuong phan, dam mau, am lanh, duong cong, tron mau, phan mau. Ban goc giu nguyen.
  python mau_video.py <viec.json>    {"ds": [duong dan...], "C": {"lut": "G" | "", "manh": 0..1, "sang","tp","dam","am": -1..1}, "kem": true}
  python mau_video.py <video..> --lut G [--manh 0.8] [--sang 0] [--tp 0] [--dam 0] [--am 0]
Ket qua: ket qua/video/<ten>_mau_<LUT>.mp4: giu do phan giai, so khung/giay, tieng. Moi chinh sua gop thanh 1 bang mau 33^3 (bang()),
trang mau_video.html dung DUNG cong thuc nay (bangJS) nen xem truoc = video xuat ra: doi cong thuc thi doi ca hai."""
import os, sys, re, json, time, hashlib, shutil, argparse, subprocess
import numpy as np
import clip_fx as CF, lut as LUT, mau_sau as MS
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); RA = os.path.join(ROOT, "ket qua", "video"); TAM = os.path.join(ROOT, "_work", "mau_video")
KHONG_CS = getattr(subprocess, "CREATE_NO_WINDOW", 0); N = 33
HDR = "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.7:desat=0:peak=4.9,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"

def so(C, k, md=0.0, a=-1.0, b=1.0):
    try: v = float(C.get(k, md))
    except (TypeError, ValueError): v = md
    return min(max(v if v == v else md, a), b)

def sach(C):
    """chi giu thu dung dang tu trang web gui len"""
    C = C if isinstance(C, dict) else {}; o = {k: so(C, k) for k in ("sang", "tp", "dam", "am", "vt", "vs", "trang", "den")}; o["manh"] = so(C, "manh", 1.0, 0.0)
    try: o["cong"] = {k: [[float(x), float(y)] for x, y in C["cong"][k][:12]] for k in "srgb" if k in (C.get("cong") or {})} or None; o["tron"] = {k: [float(x) for x in v][:3] for k, v in (C.get("tron") or {}).items() if k in MS.MAU8} or None; o["phan"] = {k: [float(x) for x in v][:2] for k, v in (C.get("phan") or {}).items() if k in ("toi", "sang")} or None; MS.chuan(o, o["tron"], o["phan"])
    except (TypeError, ValueError, KeyError, IndexError, AttributeError): o.update(cong=None, tron=None, phan=None)
    return o

def bang(C):
    """bang mau [r][g][b] -> rgb, 0..1"""
    g = np.stack(np.meshgrid(*[np.linspace(0, 1, N)] * 3, indexing="ij"), -1); s, tp, dam, am = so(C, "sang"), so(C, "tp"), so(C, "dam"), so(C, "am")
    x = np.clip(g * np.array([1 + .14 * am, 1.0, 1 - .14 * am]), 0, 1); x = x ** (2 ** (-.9 * s)); x = x + tp * 1.6 * (x - .5) * 2 * x * (1 - x)
    y = x[..., :1] * .2126 + x[..., 1:2] * .7152 + x[..., 2:3] * .0722; x = np.clip(y + (x - y) * (1 + dam), 0, 1); m = so(C, "manh", 1.0, 0.0); vt, vs = so(C, "vt"), so(C, "vs")
    if vt or vs: L = x @ np.array([.2126, .7152, .0722]); x = np.clip(x * (2 ** (vt * 1.5 * np.clip(1 - L / .55, 0, 1) ** 1.2 * np.clip(L / .04, .25, 1) + vs * .9 * np.clip((L - .45) / .5, 0, 1)))[..., None], 0, 1)
    K = MS.chuan(C, C.get("tron"), C.get("phan"))
    if K: x = np.clip(MS.mau(np.stack([np.interp(x[..., i], np.arange(256) / 255, K["B"][i]) for i in range(3)], -1), K), 0, 1)
    if C.get("lut") and m > 0:
        t = LUT.load(C["lut"]); n = t.shape[0]; q = x * (n - 1); i = np.clip(np.floor(q).astype(int), 0, n - 2); f = q - i; o = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1): o = o + t[i[..., 0] + a, i[..., 1] + b, i[..., 2] + c] * (np.where(a, f[..., :1], 1 - f[..., :1]) * np.where(b, f[..., 1:2], 1 - f[..., 1:2]) * np.where(c, f[..., 2:3], 1 - f[..., 2:3]))
        x = x * (1 - m) + o * m
    return np.clip(x, 0, 1)

def ghi_cube(t, p):
    with open(p, "w") as f:
        f.write("LUT_3D_SIZE %d\n" % N); f.writelines("%.6f %.6f %.6f\n" % tuple(v) for v in t.transpose(2, 1, 0, 3).reshape(-1, 3))

def xem(p):
    r = subprocess.run([CF.ff, "-hide_banner", "-i", p], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=KHONG_CS, stdin=subprocess.DEVNULL).stderr
    i = CF.probe(p); v = (re.search(r"Stream #\S+.*Video: (.*)", r) or [0, ""])[1]
    if not i["w"]: raise ValueError("Không đọc được video này: " + os.path.basename(p))
    i["bt601"] = CF.ma_tran(p) == "bt601"; i["web"] = bool(re.match(r"(h264|vp9|vp8|av1)\b", v)) and "10le" not in v and not i["hdr"] and p.lower().endswith((".mp4", ".mov", ".m4v", ".webm")); return i

def loc(i, cube=None, cao=0):
    """chuoi loc ffmpeg: ve SDR bt709, ap bang mau"""
    L = [HDR] if i["hdr"] else []; m = "bt601" if i["bt601"] and not i["hdr"] else "bt709"
    if cao: L.append("scale=-2:%d:in_color_matrix=%s:out_color_matrix=bt709:out_range=tv" % (cao, m)); m = "bt709"
    if cube: L += ["scale=in_color_matrix=%s:flags=accurate_rnd+full_chroma_int+bicubic" % m, "format=gbrp10le", "lut3d=file=%s:interp=tetrahedral" % cube]
    if cube or not cao: L.append("scale=trunc(iw/2)*2:trunc(ih/2)*2:%sout_color_matrix=bt709:out_range=tv:flags=accurate_rnd+bicubic" % ("" if cube else "in_color_matrix=%s:" % m))
    return ",".join(L + ["format=yuv420p", "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"])

def mo(p):
    """trang xem truoc: video ma trinh duyet khong phat duoc (HEVC, HDR, mkv...) thi lam ban xem nho"""
    i = xem(p); o = {"w": i["w"], "h": i["h"], "dai": i["dur"], "hdr": i["hdr"], "p": p, "nho": False}
    if i["web"]: return o
    os.makedirs(TAM, exist_ok=True); s = os.stat(p); q = os.path.join(TAM, hashlib.md5(("%s|%d|%d" % (p, s.st_mtime, s.st_size)).encode()).hexdigest()[:16] + ".mp4")
    if not os.path.isfile(q):
        c = sorted((x for x in os.listdir(TAM) if x.endswith(".mp4")), key=lambda x: os.path.getmtime(os.path.join(TAM, x)))
        for x in c[:-11]: os.remove(os.path.join(TAM, x))
        t = q[:-4] + "_%s.tam.mp4" % os.urandom(3).hex()
        r = subprocess.run([CF.ff, "-y", "-loglevel", "error", "-i", p, "-t", "30", "-vf", "fps=30," + loc(i, None, min(i["h"], 960 if i["h"] > i["w"] else 540) // 2 * 2), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-c:a", "aac", "-ac", "2", "-movflags", "+faststart", t], capture_output=True, creationflags=KHONG_CS, stdin=subprocess.DEVNULL)
        if r.returncode or not os.path.isfile(t):
            if os.path.isfile(t): os.remove(t)
            raise ValueError("Không đọc được video này: " + os.path.basename(p))
        os.replace(t, q)
    o.update(p=q, nho=True); return o

def bang_lut(ds):
    """moi LUT thanh bang uint16 noi tiep [r][g][b][3], trang web tai 1 lan"""
    os.makedirs(TAM, exist_ok=True); k = hashlib.md5(repr([(x["ma"], os.path.getmtime(os.path.join(ROOT, "preset", x["file"]))) for x in ds]).encode()).hexdigest()[:12]; q = os.path.join(TAM, "lut_%s.bin" % k)
    if not os.path.isfile(q):
        b = b"".join((bang({"lut": x["ma"]}) * 65535 + .5).astype("<u2").tobytes() for x in ds); t = q + os.urandom(3).hex()
        with open(t, "wb") as f: f.write(b)
        os.replace(t, q)
        for x in os.listdir(TAM):
            if x.startswith("lut_") and x != os.path.basename(q): os.remove(os.path.join(TAM, x))
    return q

def ten_ra(p, C):
    st = os.path.splitext(os.path.basename(p))[0]; k = re.sub(r"[^A-Za-z0-9]+", "", LUT.giai_ma(C["lut"])) if C.get("lut") else "chinh"; g = os.path.join(RA, st + "_mau_" + k); q, n = g, 2
    while os.path.exists(q + ".mp4"): q = "%s_%d" % (g, n); n += 1
    return q + ".mp4"

def xuat(p, C, ra, dau=0.0, phan=1.0):
    i = xem(p); os.makedirs(TAM, exist_ok=True); cube = "b_%s.cube" % os.urandom(4).hex(); ghi_cube(bang(C), os.path.join(TAM, cube)); tam = os.path.join(TAM, cube[:-5] + ".xuat")      # dang xuat thi nam trong _work: bam Dung giua chung khong de lai video hong o Ket qua
    for x in os.listdir(TAM):
        if x.endswith((".xuat", ".cube", ".tam.mp4")) and time.time() - os.path.getmtime(os.path.join(TAM, x)) > 86400: os.remove(os.path.join(TAM, x))
    try:
        for am in (["-c:a", "copy"], ["-c:a", "aac", "-b:a", "256k"]):              # tieng khong chep thang vao mp4 duoc thi ma hoa lai
            h = subprocess.Popen([CF.ff, "-y", "-loglevel", "error", "-progress", "pipe:1", "-nostats", "-i", os.path.abspath(p), "-map", "0:v:0", "-map", "0:a:0?", "-vf", loc(i, cube), "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"] + am + ["-movflags", "+faststart", "-f", "mp4", tam], cwd=TAM, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, creationflags=KHONG_CS); loi = []
            for d in h.stdout:
                m = re.match(r"out_time_us=(\d+)", d)
                if m: print("TIEN_DO %d/1000" % int(1000 * (dau + phan * min(1, int(m[1]) / 1e6 / max(i["dur"], .1)))), flush=True)
                elif "=" not in d or " " in d.strip(): loi.append(d.strip())
            if h.wait() == 0: os.replace(tam, ra); return ra
            if not i["audio"]: break
        raise RuntimeError("Không xuất được %s: %s" % (os.path.basename(p), " ".join(loi[-3:])[-400:]))
    finally:
        for x in (os.path.join(TAM, cube), tam):
            if os.path.exists(x): os.remove(x)

def kem_theo(p, C, ra, i=0, n=1):
    """ban khong nhac + anh bia + caption di cung video goc"""
    s, d = os.path.splitext(p)[0], ra[:-4]
    if os.path.isfile(s + "_khong_nhac.mp4"): xuat(s + "_khong_nhac.mp4", C, d + "_khong_nhac.mp4", (i + .5) / n, .5 / n)
    if os.path.isfile(s + "_caption.txt"): shutil.copy(s + "_caption.txt", d + "_caption.txt")
    if os.path.isfile(s + "_bia.jpg"):
        from PIL import Image
        c = os.path.join(TAM, "b_%s.cube" % os.urandom(4).hex()); ghi_cube(bang(C), c)
        try: Image.fromarray(LUT.apply(np.asarray(Image.open(s + "_bia.jpg").convert("RGB")), c)).save(d + "_bia.jpg", quality=93)
        finally: os.remove(c)

if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1].endswith(".json"): V = json.load(open(sys.argv[1], encoding="utf-8")); ds, C, kem = V["ds"], V["C"], V.get("kem")
    else:
        a = argparse.ArgumentParser(); a.add_argument("video", nargs="+"); a.add_argument("--lut", default=""); a.add_argument("--manh", default=1); [a.add_argument("--" + k, default=0) for k in ("sang", "tp", "dam", "am")]; a = a.parse_args(); ds, C, kem = a.video, vars(a), False
    os.makedirs(RA, exist_ok=True); hong = 0
    for j, p in enumerate(ds):
        ra = ten_ra(p, C); co = kem and os.path.isfile(os.path.splitext(p)[0] + "_khong_nhac.mp4"); t = time.time()
        try:
            xuat(p, C, ra, j / len(ds), (.5 if co else 1) / len(ds))
            if kem: kem_theo(p, C, ra, j, len(ds))
            print("Xong: %s (%.0f giay)" % (ra, time.time() - t), flush=True)
        except Exception as e: hong += 1; print("LOI: %s" % e, flush=True)
    sys.exit(1 if hong == len(ds) else 0)
