# -*- coding: utf-8 -*-
"""HOC LUT TU APP KHAC: dua 1 bang mau qua bo loc cua app, so truoc / sau ra dung bo loc do.
  python bang_mau_lut.py bang                  -> ket qua/bang mau/BANG_MAU.png (33^3 o mau, moi o 16 px)
  python bang_mau_lut.py doc [anh.. | thu muc] -> moi anh app xuat ra thanh _work/bang_mau_lut/<ten file>.cube + to so sanh (mac dinh doc ca ket qua/bang mau)
Chi chep duoc mau: hat film, lam net, khu nhieu, toi goc thi khong; co toi goc hoac khong khop thi bao."""
import os, sys, io, glob
import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps
import lut as LUT
GOC = LUT.ROOT; O = os.path.join(GOC, "ket qua", "bang mau"); RA = os.path.join(GOC, "_work", "bang_mau_lut"); N, K, P = 33, 6, 16; S = N * K
TRONG = [0, 21, 35]; TAM = [i for i in range(K * K) if i not in TRONG]      # 3 mang xam: goc tren trai, giua, goc duoi phai (do toi goc)

def bang():
    v = np.round(np.arange(N) * 255 / (N - 1)).astype(np.uint8); A = np.full((S, S, 3), 128, np.uint8)
    for b, i in enumerate(TAM): y, x = i // K * N, i % K * N; A[y:y + N, x:x + N] = np.stack([np.tile(v, (N, 1)), np.tile(v[:, None], (1, N)), np.full((N, N), v[b], np.uint8)], -1)
    return A

def doc(f):
    I = ImageOps.exif_transpose(Image.open(f)); icc = I.info.get("icc_profile"); I = I.convert("RGB")
    if icc: I = ImageCms.profileToProfile(I, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"), outputMode="RGB")
    W, H = I.size
    if abs(W / H - 1) > .01: raise ValueError("ảnh không còn vuông, chắc app đã cắt hoặc thêm khung")
    if W < S * 4: raise ValueError("ảnh bị thu nhỏ còn %d px, xuất lại cỡ gốc" % W)
    a = np.asarray(I, np.float32); c = np.cumsum(np.cumsum(np.pad(a, ((1, 0), (1, 0), (0, 0))).astype(np.float64), 0), 1); m = lambda n: (np.round((np.arange(S) + .28) * n / S).astype(int), np.round((np.arange(S) + .72) * n / S).astype(int)); (y0, y1), (x0, x1) = m(H), m(W)
    A = (c[y1][:, x1] - c[y0][:, x1] - c[y1][:, x0] + c[y0][:, x0]) / ((y1 - y0)[:, None, None] * (x1 - x0)[None, :, None]) / 255; lay = lambda i: A[i // K * N:i // K * N + N, i % K * N:i % K * N + N]
    T = np.stack([lay(i) for i in TAM]).transpose(2, 1, 0, 3); x = [lay(i) for i in TRONG]; goc = float(max(abs(x[0][:8, :8].mean() - x[1].mean()), abs(x[2][-8:, -8:].mean() - x[1].mean()))); gon = float(np.abs(np.diff(T, 2, axis=0)).mean() + np.abs(np.diff(T, 2, axis=1)).mean()) / 2
    return T, goc, gon

def ghi(T, f, ten):
    with open(f, "w") as o: o.write('TITLE "%s"\nLUT_3D_SIZE %d\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n' % (ten.encode("ascii", "ignore").decode(), N)); o.writelines("%.6f %.6f %.6f\n" % tuple(v) for v in np.clip(T, 0, 1).transpose(2, 1, 0, 3).reshape(-1, 3))

def main():
    if sys.argv[1:2] == ["bang"]:
        os.makedirs(O, exist_ok=True); f = os.path.join(O, "BANG_MAU.png"); Image.fromarray(bang().repeat(P, 0).repeat(P, 1)).save(f, optimize=True); print("Xong:", f); return
    L = [g for a in (sys.argv[2:] or [O]) for g in (sorted(glob.glob(os.path.join(glob.escape(a), "*.*"))) if os.path.isdir(a) else [a])]; os.makedirs(RA, exist_ok=True); ok = []
    for f in L:
        ten = os.path.splitext(os.path.basename(f))[0]
        if ten == "BANG_MAU" or not f.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff")): continue
        try: T, goc, gon = doc(f)
        except Exception as e: print("BO", ten, ":", e); continue
        g = np.stack(np.meshgrid(*[np.linspace(0, 1, N)] * 3, indexing="ij"), -1); lech = float(np.abs(T - g).mean() * 255); c = os.path.join(RA, ten + ".cube"); ghi(T, c, ten); ok.append((ten, c)); print("%-26s doi mau trung binh %4.1f/255%s%s" % (ten, lech, " | CO TOI GOC, tat di roi xuat lai" if goc > .012 else "", " | GON HAT, tat hat film / khu nhieu / lam net" if gon > .02 else ""))
    if not ok: print("Chưa có ảnh nào app xuất ra trong", O); return
    A = [np.asarray(ImageOps.fit(ImageOps.exif_transpose(Image.open(a)).convert("RGB"), (200, 267))) for a in sorted(glob.glob(os.path.join(GOC, "anh lam edit", "*.jpg")))[:2]]
    if A:
        cot = 4; o = [("GỐC", None)] + ok; w = len(A) * 200 + 16; B = Image.new("RGB", (cot * w + 16, -(-len(o) // cot) * 318 + 16), (24, 24, 27)); d = ImageDraw.Draw(B); ft = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 22)
        for i, (t, c) in enumerate(o):
            x, y = 16 + i % cot * w, 12 + i // cot * 318; d.text((x, y), ("%02d  " % i if i else "") + t, font=ft, fill=(255, 205, 60))
            for j, a in enumerate(A): B.paste(Image.fromarray(LUT.apply(a, c) if c else a), (x + j * 200, y + 32))
        r = os.path.join(RA, "SO_SANH.jpg"); B.save(r, quality=90); print("To:", r)
if __name__ == "__main__": main()
