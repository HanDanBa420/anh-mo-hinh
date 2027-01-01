# -*- coding: utf-8 -*-
"""Demo chuyen canh theo PHONG CACH (doc nhom NHOM_CHUYEN + ten TEN_CC ngay trong phan_mem.html, bo kieu da tat). Moi phong cach 1 clip (nhac + toc do cat rieng) + 1 clip ghep het, danh so 01.. xuyen suot.
python demo_nhom_chuyen.py <anh..> [--giong 1] [--ra thu_muc] [--to to.jpg = chi ve to kiem tra] [--luong 4]"""
import sys, os, re, json, math, subprocess, argparse
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from concurrent.futures import ThreadPoolExecutor
import video_nho as VN, transitions as TL, beat as BT, clip_edit as CE, clip_fx as CF
from hoc_mat import can
# ten nhom bat dau bang -> (BPM thap, cao, giay nghi giua 2 chuyen canh, do manh: 1 = bai to, don; -1 = bai em; 0 = vua)
KIEU_NHAC = {"Phonk": (138, 165, .35, 1), "Hành động": (124, 136, .55, 1), "Công nghệ": (126, 145, .6, 0), "MV": (118, 130, .6, 1), "Điện ảnh": (90, 114, 1.2, -1), "Chill": (80, 102, 1.7, -1), "Hai thanh": (112, 126, .8, 0), "": (105, 122, 1.0, 0)}
D = os.path.dirname(os.path.abspath(__file__)); FPS = 60; W, H = VN.W, VN.H
F = lambda f, c: ImageFont.truetype("C:/Windows/Fonts/" + f, c)

def nhom():
    s = open(os.path.join(D, "phan_mem.html"), encoding="utf-8").read(); ten = json.loads(re.search(r"const TEN_CC=(\{.*?\})", s).group(1))
    khoi = re.search(r"const NHOM_CHUYEN=\[(.*?)\]\.map", s, re.S).group(1); so = 0; ra = []
    for t, k in re.findall(r"\['([^']+)','([^']+)'\]", khoi):
        L = []
        for x in k.split():
            so += 1                              # kieu da tat van giu so, de so khong lech giua 2 lan dung
            if x in TL.LIB and TL.LIB[x][2] != "an": L.append((so, x, ten.get(x, x)))
        if L: ra.append((re.sub(r"\s*\(.*", "", t), L))
    return ra

def do_to(f, ss=0, dai=60):
    """(LUFS, dinh dBFS) cua 1 doan"""
    r = subprocess.run([CF.ff, "-hide_banner", "-ss", str(ss), "-t", str(dai), "-i", f, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True).stderr.decode("utf-8", "ignore")
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)[-1])

def nhac_nhom(G, giong):
    """moi nhom 1 bai khac nhau, dung nhip cua phong cach, khong loi noi"""
    import csv, do_nhip; NH = do_nhip.doc()
    R = [r for r in csv.DictReader(open(os.path.join(D, "..", "nhac", "_danh_sach_nhac.csv"), encoding="utf-8-sig")) if r["loai"] == "nhac" and float(r["diem_loi_noi"] or 0) == 0 and 40 < float(r["dai_giay"] or 0) < 240]
    rng = np.random.default_rng(giong); da = set(); ra = []
    for t, _ in G:
        a, b, nghi, manh = next(v for k, v in KIEU_NHAC.items() if t.startswith(k)); L = [r["file"] for r in R if a <= float(r["bpm"]) <= b and r["file"] not in da and os.path.isfile(os.path.join(D, "..", "nhac", r["file"]))]
        L = [x for x in L if (NH.get(x) or {}).get("muc") == "chac"] or L
        with ThreadPoolExecutor(8) as ex: to = dict(zip(L, ex.map(lambda x: do_to(os.path.join(D, "..", "nhac", x))[0], L)))
        L.sort(key=to.get); n = len(L); L = L[n * 2 // 3:] if manh > 0 else L[:max(1, n // 3)] if manh < 0 else L[n // 4:n * 3 // 4] or L
        L = list(rng.permutation(L))
        for f in L:                              # chi lay bai do lai van ra dung nhip ghi trong danh sach (tranh nham nhip gap ruoi, gap doi)
            f = str(f); m = os.path.abspath(os.path.join(D, "..", "nhac", f)); q = BT.analyze(m)
            if a * .97 <= q["bpm"] <= b * 1.03: break
        da.add(f); dai = min(35, q["dur"] - .5); st = BT.best_window(q, dai); st = float(st[0] if isinstance(st, (tuple, list)) else st); g = BT.grid(q, st, dai); ra.append((m, st, [float(x) for x in g[0]] if g else [i * .5 for i in range(int(dai * 2))], nghi))
        print("%-22s %3.0f BPM  %s" % (t, q["bpm"], f[:60]), flush=True)
    return ra

def lich(G, N):
    """moi nhom: (0, cuoi, [giua tung chuyen canh]) deu roi vao beat cua bai rieng"""
    ra = []
    for (_, L), (_, _, B, nghi) in zip(G, N):
        def toi(t):
            k = next((b for b in B if b >= t - 1e-3), None)
            if k is None: raise SystemExit("LOI: nhac ngan qua")
            return k
        t, c, truoc = 0., [], 0
        for n, (_, x, _) in enumerate(L):
            d = TL.LIB[x][1]; t = toi(t + (1.5 if n == 0 else truoc / 2 + nghi) + d / 2); c.append(t); truoc = d
        ra.append((0., toi(t + truoc / 2 + max(.8, nghi)), c))
    return ra

def nhan(fr, so, ten, nh):
    im = Image.fromarray(fr); d = ImageDraw.Draw(im); f1, f2, f3 = F("arialbd.ttf", 60), F("segoeuib.ttf", 40), F("segoeui.ttf", 28)
    w = max(d.textlength(ten, font=f2), d.textlength(nh, font=f3)); d.rounded_rectangle((44, 60, 170 + w + 30, 172), 18, fill=(0, 0, 0))
    d.text((64, 116), "%02d" % so, font=f1, fill=(255, 205, 60), anchor="lm"); d.text((158, 98), ten, font=f2, fill=(255, 255, 255), anchor="lm"); d.text((158, 144), nh, font=f3, fill=(170, 170, 176), anchor="lm"); return np.asarray(im)
def bia(fr, i, nh, L):
    im = Image.fromarray(cv2.convertScaleAbs(fr, alpha=.42)); d = ImageDraw.Draw(im); c = 104
    while d.textlength(nh, font=F("segoeuib.ttf", c)) > W - 140: c -= 4
    d.text((W / 2, H * .40), "Phong cách %d" % (i + 1), font=F("segoeui.ttf", 48), fill=(255, 205, 60), anchor="mm"); d.text((W / 2, H * .46), nh, font=F("segoeuib.ttf", c), fill=(255, 255, 255), anchor="mm")
    d.text((W / 2, H * .52), "%d kiểu  ·  số %02d đến %02d" % (len(L), L[0][0], L[-1][0]), font=F("segoeui.ttf", 40), fill=(215, 215, 220), anchor="mm"); return np.asarray(im)

def khung_nhom(i, G, LI, A):
    nh, L = G[i]; d0, d1, C = LI[i]; goc = L[0][0] - 1 + i           # moi nhom bat dau o anh khac
    def canh(k, t):
        a = C[k - 1] if k else d0; b = C[k] if k < len(C) else d1; u = min(1, max(0, (t - a + .6) / (b - a + 1.2))); return VN.zoom(A[(goc + k) % len(A)], 1 + .045 * (u if k % 2 == 0 else 1 - u))
    def f(t):
        for k, c in enumerate(C):
            d = TL.LIB[L[k][1]][1]
            if abs(t - c) < d / 2: fr = TL.LIB[L[k][1]][0](canh(k, t), canh(k + 1, t), (t - c + d / 2) / d); break
        else: fr = canh(sum(t >= c for c in C), t)
        fr = np.ascontiguousarray(fr, np.uint8)
        if t < d0 + 1.15: return bia(fr, i, nh, L)
        k = sum(t >= c + TL.LIB[L[j][1]][1] / 2 + .4 for j, c in enumerate(C)); k = min(k, len(C) - 1); return nhan(fr, L[k][0], L[k][2], nh)
    return f

def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); p.add_argument("--giong", type=int, default=1); p.add_argument("--ra", default=os.path.join(VN.RA, "demo", "phong cach chuyen canh"))
    p.add_argument("--to", default=""); p.add_argument("--luong", type=int, default=4); p.add_argument("--nhom", type=int, default=-1); p.add_argument("--lich", default=""); a = p.parse_args()
    G = nhom()
    if a.nhom >= 0:                              # tien trinh con: ve hinh 1 nhom, khong tieng
        q = json.load(open(a.lich, encoding="utf-8")); LI = q["lich"]; A = [can(f) for f in a.anh]; i = a.nhom; f = khung_nhom(i, G, LI, A); n0, n1 = round(LI[i][0] * FPS), round(LI[i][1] * FPS)
        o = subprocess.Popen([CF.ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-"] + CF.XUAT709 + ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-threads", "4", "-pix_fmt", "yuv420p", a.ra], stdin=subprocess.PIPE)
        for n in range(n0, n1): o.stdin.write(f(n / FPS).tobytes())
        o.stdin.close(); o.wait(); sys.exit(o.returncode)
    N = nhac_nhom(G, a.giong); LI = lich(G, N); print("Dai %.1f giay, %d kieu" % (sum(x[1] for x in LI), sum(len(L) for _, L in G)), flush=True)
    if a.to:
        A = [can(f) for f in a.anh]; P = (.2, .4, .5, .6, .8); w, h = 66, 117; n = sum(len(L) for _, L in G); hang = math.ceil(n / 4); S = Image.new("RGB", (4 * (5 * w + 8), hang * (h + 14)), (30, 30, 30)); dr = ImageDraw.Draw(S)
        for i, (_, L) in enumerate(G):
            f = khung_nhom(i, G, LI, A)
            for (so, x, ten), c in zip(L, LI[i][2]):
                X, Y = (so - 1) // hang * (5 * w + 8), (so - 1) % hang * (h + 14); dr.text((X + 2, Y), "%02d %s" % (so, ten), font=F("segoeui.ttf", 10), fill=(255, 220, 90))
                for j, q in enumerate(P): S.paste(Image.fromarray(f(c + (q - .5) * TL.LIB[x][1])).resize((w - 1, h), Image.BILINEAR), (X + j * w, Y + 14))
        S.save(a.to, quality=88); return
    os.makedirs(a.ra, exist_ok=True); tam = os.path.join(a.ra, "_tam"); os.makedirs(tam, exist_ok=True); fl = os.path.join(tam, "lich.json"); json.dump({"lich": LI}, open(fl, "w", encoding="utf-8"))
    hinh = [os.path.join(tam, "%d.mp4" % (i + 1)) for i in range(len(G))]
    def con(i): r = subprocess.call([sys.executable, "-X", "utf8", __file__, *a.anh, "--nhom", str(i), "--lich", fl, "--ra", hinh[i]]); print("nhom", i + 1, "xong" if r == 0 else "LOI", flush=True); return r
    with ThreadPoolExecutor(a.luong) as ex:
        if any(ex.map(con, sorted(range(len(G)), key=lambda i: LI[i][0] - LI[i][1]))): sys.exit("LOI dung hinh")
    ra = [os.path.join(a.ra, "%d - %s.mp4" % (i + 1, t)) for i, (t, _) in enumerate(G)]
    for i in range(len(G)):
        wav = hinh[i][:-4] + ".wav"; CE.build_audio({"fade_nhac": [.3, .8]}, N[i][0], N[i][1], LI[i][1], [], wav)
        q, dinh = do_to(wav); k = min(-14 - q, -1.5 - dinh); w2 = wav[:-4] + "_2.wav"; subprocess.check_call([CF.ff, "-y", "-loglevel", "error", "-i", wav, "-af", "volume=%.2fdB" % k, w2]); os.replace(w2, wav)      # cac clip to bang nhau (-14 LUFS), khong vo tieng
        subprocess.check_call([CF.ff, "-y", "-loglevel", "error", "-i", hinh[i], "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", "-movflags", "+faststart", ra[i]])
    ds = os.path.join(tam, "ds.txt"); open(ds, "w", encoding="utf-8").write("".join("file '%d.mp4'\n" % (i + 1) for i in range(len(G)))); W_ = [h[:-4] + ".wav" for h in hinh]; n = len(G)
    vao = [y for w in W_ for y in ("-i", w)]; loc = "".join("[%d:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:%.4f[a%d];" % (i + 1, round(LI[i][1] * FPS) / FPS, i) for i in range(n)) + "".join("[a%d]" % i for i in range(n)) + "concat=n=%d:v=0:a=1[a]" % n
    subprocess.check_call([CF.ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", ds, *vao, "-filter_complex", loc, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", os.path.join(a.ra, "TAT CA phong cach.mp4")])
    for w in W_: os.remove(w)
    for x in hinh + [ds, fl]: os.remove(x)
    os.rmdir(tam); print("Xong:", a.ra)
if __name__ == "__main__": main()
