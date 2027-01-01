# -*- coding: utf-8 -*-
"""Demo LUT: to so sanh + video quet goc -> co LUT, ten lay tu TEN_LUT trong phan_mem.html, xep theo 3 bo (cu, MOI, MAU).
python demo_lut.py <anh1> <anh2> [anh3..] [--nhac ten] [--chi U,V,W,X] [--to to.jpg] [--ra ten]      (video dung 2 anh dau, to dung het)
python demo_lut.py <clip.mp4> --clip [--nhac ten] [--ra ten]      clip quay that: trai = goc, phai = co LUT, doi LUT theo nhip"""
import sys, os, re, json, argparse, subprocess, shutil, tempfile, numpy as np
from PIL import Image, ImageDraw, ImageFont
import lut as LUT, video_nho as VN
D = os.path.dirname(os.path.abspath(__file__)); W, H = VN.W, VN.H; F = lambda f, c: ImageFont.truetype("C:/Windows/Fonts/" + f, c)

def ds(chi=""):
    ten = json.loads(re.search(r"TEN_LUT *= *(\{.*?\})", open(os.path.join(D, "phan_mem.html"), encoding="utf-8").read()).group(1)); L = []
    for bo, ma, so in (("Bộ cũ", list(LUT.CU), "Số %d"), ("Bộ MỚI", list(LUT.MOI), "MỚI %d"), ("Bộ MẪU", sorted(k for k in ten if re.fullmatch(r"T\d+", k)), "MẪU %d")):
        L += [(bo, m, so % (i + 1), ten.get(m, m)) for i, m in enumerate(ma)]
    c = [x.strip().upper() for x in chi.split(",") if x.strip()]; return [x for x in L if not c or x[1] in c]

def to(L, A, fp):
    w, h, cot = 168, 299, 5; n = len(A); O = [np.asarray(Image.fromarray(a).resize((w, h), Image.LANCZOS)) for a in A]; cw, ch = n * w + 16, h + 50; o = [("", "", "GỐC", "chưa chỉnh")] + L; hang = -(-len(o) // cot)
    T = Image.new("RGB", (cot * cw + 16, hang * ch + 16), (24, 24, 27)); d = ImageDraw.Draw(T); fd, ft = F("segoeuib.ttf", 24), F("segoeui.ttf", 24)
    for i, (_, m, so, t) in enumerate(o):
        x, y = 16 + i % cot * cw, 16 + i // cot * ch; s = so + (" · " + m if m else ""); d.text((x, y), s, font=fd, fill=(255, 205, 60)); d.text((x + d.textlength(s, font=fd) + 10, y), t, font=ft, fill=(235, 235, 235))
        for j, a in enumerate(O): T.paste(Image.fromarray(LUT.apply(a, m) if m else a), (x + j * w, y + 36))
    T.save(fp, quality=90); print("To:", fp, T.size)

def nhan(ma, ten, bo, so):
    """lop chu + vach giua, nen trong suot"""
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im); f1, f2, f3, f4 = F("arialbd.ttf", 58), F("segoeuib.ttf", 42), F("segoeui.ttf", 30), F("segoeuib.ttf", 34); s2 = bo + "  ·  " + so; w1 = d.textlength(ma, font=f1); w = max(d.textlength(ten, font=f2), d.textlength(s2, font=f3))
    d.rectangle((W // 2 - 2, 0, W // 2 + 1, H), fill=(255, 255, 255, 255)); d.rounded_rectangle((44, 60, 88 + w1 + w + 26, 176), 18, fill=(0, 0, 0, 255)); d.text((64, 118), ma, font=f1, fill=(255, 205, 60), anchor="lm"); d.text((88 + w1, 99), ten, font=f2, fill=(255, 255, 255), anchor="lm"); d.text((88 + w1, 147), s2, font=f3, fill=(175, 175, 180), anchor="lm")
    for x, c in ((W // 2 - 90, "GỐC"), (W // 2 + 90, "SAU")): d.rounded_rectangle((x - 53, H - 250, x + 53, H - 194), 14, fill=(0, 0, 0, 255)); d.text((x, H - 223), c, font=f4, fill=(255, 255, 255), anchor="mm")
    return im

def clip(a, L):
    import clip_fx as CF, clip_edit as CE, mau_video as MV
    from concurrent.futures import ThreadPoolExecutor
    FPS = 30; a.dai = len(L) * 1.5 + 2; m, st, total, beats, _, T = VN.nhac(a); k = max(1, round(1.4 / T)); B = [float(b) for b in beats][::k]; B[0] = 0.; B = B[:len(L) + 1]
    if len(B) < len(L) + 1: raise SystemExit("LOI: nhac ngan qua, chon bai dai hon")
    K = [round(b * FPS) for b in B]; tam = tempfile.mkdtemp(prefix="demo_lut_"); nen = os.path.join(tam, "nen.mp4"); q = subprocess.run([CF.ff, "-hide_banner", "-i", a.anh[0]], capture_output=True).stderr.decode("utf-8", "ignore"); hdr = MV.HDR + "," if re.search("arib-std-b67|smpte2084", q) else ""
    chay = lambda c: subprocess.check_call([CF.ff, "-y", "-loglevel", "error"] + c, cwd=LUT.PRESET)
    chay(["-stream_loop", "-1", "-i", os.path.abspath(a.anh[0]), "-an", "-vf", hdr + "fps=%d,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1" % (FPS, W, H, W, H), "-frames:v", str(K[-1]), "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-g", "15", "-pix_fmt", "yuv420p", nen])
    def mot(i):
        bo, ma, so, ten = L[i]; p = os.path.join(tam, "%02d.png" % i); nhan(ma, ten, bo, so).save(p); n = K[i + 1] - K[i]; lu = os.path.basename(LUT.find(ma))
        chay(["-ss", "%.4f" % (K[i] / FPS), "-i", nen, "-i", p, "-filter_complex", "[0:v]scale=in_color_matrix=bt709:in_range=tv,format=gbrp,split[a][b];[b]crop=%d:%d:%d:0,lut3d=file=%s:interp=trilinear[c];[a][c]overlay=%d:0:format=gbrp[d];[d][1:v]overlay=format=gbrp,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]" % (W // 2, H, W // 2, lu, W // 2), "-map", "[v]", "-frames:v", str(n), "-r", str(FPS),
              "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-threads", "4", os.path.join(tam, "%02d.mp4" % i)])
    with ThreadPoolExecutor(4) as ex: list(ex.map(mot, range(len(L))))
    ds_ = os.path.join(tam, "ds.txt"); open(ds_, "w").write("".join("file '%02d.mp4'\n" % i for i in range(len(L)))); wav = os.path.join(tam, "n.wav"); CE.build_audio({"fade_nhac": [.3, 1.2]}, m, st, K[-1] / FPS, [], wav)
    r = subprocess.run([CF.ff, "-hide_banner", "-i", wav, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True).stderr.decode("utf-8", "ignore"); g = min(-14 - float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]), -1.5 - float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)[-1]))
    ra = os.path.join(VN.RA, "demo", (a.ra or "DEMO_LUT_clip") + ".mp4"); chay(["-f", "concat", "-safe", "0", "-i", ds_, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "volume=%.2fdB" % g, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", ra]); shutil.rmtree(tam); print("Xong:", ra, "%.1f giay" % (K[-1] / FPS))

def main():
    from hoc_mat import can
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); VN.tham_so(p); p.add_argument("--chi", default=""); p.add_argument("--to", default=""); p.add_argument("--clip", action="store_true"); a = p.parse_args(); L = ds(a.chi)
    if a.clip: clip(a, L); return
    A = [can(f) for f in a.anh]; print(len(L), "LUT", flush=True)
    if a.to: to(L, A, a.to); return
    a.dai = 2.4 + len(L) * 2.15 + 3; m, st, total, beats, _, T = VN.nhac(a); B = [float(b) for b in beats]; k = max(1, round(.95 / T)); i0 = next(i for i, b in enumerate(B) if b >= 1.9)
    moc = [B[i0 + j * k] for j in range(len(L) * 2 + 1) if i0 + j * k < len(B)]                # moi LUT 2 nhip: anh 1 roi anh 2
    if len(moc) < len(L) * 2 + 1: raise SystemExit("LOI: nhac ngan qua, chon bai dai hon")
    nho = {}
    def anh(i, j):
        if (i, j) not in nho: nho.clear(); nho[(i, j)] = LUT.apply(A[j], L[i][1])
        return nho[(i, j)]
    f1, f2, f3, f4 = F("arialbd.ttf", 58), F("segoeuib.ttf", 42), F("segoeui.ttf", 30), F("segoeuib.ttf", 34)
    def khung(t):
        if t < moc[0]: return A[0]
        q = min(len(L) * 2 - 1, sum(t >= x for x in moc) - 1); i, j = q // 2, q % 2; u = (t - moc[q]) / (moc[q + 1] - moc[q]); v = min(1, max(0, (u - .28) / .30)); v = v * v * (3 - 2 * v); x = int(W * v); fr = A[j].copy(); fr[:, :x] = anh(i, j)[:, :x]
        if 0 < x < W: fr[:, max(0, x - 3):x + 3] = 255
        im = Image.fromarray(fr); d = ImageDraw.Draw(im); bo, ma, so, ten = L[i]; s2 = bo + "  ·  " + so; w1 = d.textlength(ma, font=f1); w = max(d.textlength(ten, font=f2), d.textlength(s2, font=f3)); d.rounded_rectangle((44, 60, 88 + w1 + w + 26, 176), 18, fill=(0, 0, 0))
        d.text((64, 118), ma, font=f1, fill=(255, 205, 60), anchor="lm"); d.text((88 + w1, 99), ten, font=f2, fill=(255, 255, 255), anchor="lm"); d.text((88 + w1, 147), s2, font=f3, fill=(175, 175, 180), anchor="lm")
        d.rounded_rectangle((W - 150, 60, W - 44, 116), 14, fill=(0, 0, 0)); d.text((W - 97, 87), "GỐC" if v < .5 else "SAU", font=f4, fill=(255, 255, 255), anchor="mm"); return np.asarray(im)
    VN.xuat(a, "demo_lut", khung, min(total, moc[len(L) * 2] + 1.3), m, st, min(1.7, moc[0] - .05))
if __name__ == "__main__": main()
