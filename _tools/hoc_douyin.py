# -*- coding: utf-8 -*-
"""3 kieu edit hoc tu clip Douyin (2026-12-31), DEMO DANH SO cho nguoi dung chon, chua gan vao bo dung:
  01 ten + thong so in len tuong sau lung mo hinh (Zucker 7629159407661665587)
  02 mo hinh nhoe luot ngang truoc ong kinh, luot qua thi sang canh moi (Zucker 7635965158728289562)
  03 bong vien sang xep lop tren nen toi, tach ra theo beat roi chum lai sang canh moi (Caoyangz 7624474016929626570)
  python hoc_douyin.py <anh..> [--nhac ..] [--tieu_de ..] [--nhat ..] [--khung to.jpg]   (>= 6 anh doc)"""
import argparse, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import video_nho as VN
from mat_na_chu import chung
W, H = VN.W, VN.H
em = lambda u: (lambda v: v * v * v * (v * (6 * v - 15) + 10))(min(1., max(0., u))); ra_ = lambda u: 1 - (1 - min(1., max(0., u))) ** 3
F = lambda n, c: ImageFont.truetype("C:/Windows/Fonts/" + n, c)

class Anh:
    def __init__(s, p):
        im = VN.doc(p); m = np.asarray(chung(p)); c = np.where((m > 128).sum(0) > m.shape[0] * .03)[0]; r = np.where((m > 128).any(1))[0]
        cx = (c[0] + c[-1]) / 2 / m.shape[1]; cy = (r[0] + r[-1]) / 2 / m.shape[0]; s.im = VN.cat_doc(im, cx, cy); s.m = VN.cat_doc(np.repeat(m[..., None], 3, 2), cx, cy)[..., 0]
        s.a = (s.m.astype(np.float32) / 255)[..., None]; r = np.where((s.m > 128).any(1))[0]; s.dau = r[0]; s.day = r[-1]; x = np.where((s.m[r[0]:r[0] + 260] > 128).any(0))[0]; s.cx = (x[0] + x[-1]) / 2

def phoi(nen, rgb, a): return (nen * (1 - a) + rgb * a)

def lop_chu(A, ten, dong):
    """RGB, alpha cua ten to + thong so + bong do. Dong 1 ngang dau, dong 2 va thong so tu tim cho it bi mo hinh che"""
    L = Image.new("L", (W, H)); d = ImageDraw.Draw(L); P = Image.new("L", (W, H)); q = ImageDraw.Draw(P); y = max(170, int(A.dau) - 230); che = (A.m > 128).astype(np.float32).copy()
    def trong(w, h, y0, y1):
        ds = [(che[b:b + h, x:x + w].mean() + (b - y0) / 40000., x, b) for x in (50, W - 50 - w) for b in range(int(y0), int(y1), 40) if b + h < H - 250]; return min(ds)[1:]
    for k, t in enumerate(ten.split(None, 1)):
        c = 250 if k == 0 else 170; rong = W - 110 if k == 0 else 440
        while d.textbbox((0, 0), t, font=F("impact.ttf", c))[2] > rong: c -= 4
        b = d.textbbox((0, 0), t, font=F("impact.ttf", c)); w, h = b[2] - b[0], b[3] - b[1]
        if k == 0: x, y2 = 55, y; y = y + h + 36
        else: x, y2 = trong(w, h, y, y + 260)
        d.text((x - b[0], y2 - b[1]), t, font=F("impact.ttf", c), fill=255); che[max(0, y2 - 20):y2 + h + 30, max(0, x - 20):x + w + 20] = 1
    x, b = trong(270, 250, y, H - 620)
    for i, t in enumerate(dong): q.text((x, b + i * 58), t, font=F("bahnschrift.ttf", 40 if i else 46), fill=255)
    a1, a2 = np.asarray(L, np.float32) / 255, np.asarray(P, np.float32) / 255; a = np.maximum(a1, a2)
    bong = cv2.GaussianBlur(np.roll(np.roll(a, 26, 0), 16, 1), (0, 0), 11) * .42; rgb = np.zeros((H, W, 3), np.float32) + 40; rgb[a1 > 0] = (196, 34, 30); return rgb, a[..., None], bong[..., None]

def nhoe(A):
    """mo hinh phong to, nhoe ngang: thu luot qua ong kinh"""
    y0, y1 = max(0, A.dau), A.day; c = np.where((A.m > 128).any(0))[0]; x0, x1 = c[0], c[-1]; k = H * 1.55 / (y1 - y0); rg = np.dstack([A.im, A.m])[y0:y1, x0:x1].astype(np.float32); rg[..., :3] *= rg[..., 3:] / 255
    rg = cv2.resize(rg, None, fx=k, fy=k); t = (rg.shape[0] - H) // 3; rg = rg[t:t + H]; rg = cv2.copyMakeBorder(rg, 0, max(0, H - rg.shape[0]), 260, 260, cv2.BORDER_CONSTANT); rg = cv2.blur(cv2.GaussianBlur(rg, (0, 0), 13), (151, 1)); return cv2.blur(rg, (91, 1))

def luot(A, B, N, u):
    """A -> B, N luot tu phai sang trai"""
    w = N.shape[1]; x = W + w * .55 - (W + w * 1.1) * u; t = np.clip((np.arange(W, dtype=np.float32) - x) / 150 + .5, 0, 1)[None, :, None]; fr = A * (1 - t) + B * t
    a, b = int(max(0, x - w / 2)), int(min(W, x + w / 2))
    if b > a: n = N[:, int(a - (x - w / 2)):][:, :b - a]; fr[:, a:a + n.shape[1]] = fr[:, a:a + n.shape[1]] * (1 - n[..., 3:] / 255) + n[..., :3] * .92
    return fr

class Bong:
    """bong vien sang cua 1 anh"""
    def __init__(s, A, mau=(79, 214, 255)):
        m = A.m; r = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))); vien = np.clip(r.astype(np.float32) - m, 0, 255) / 255; q = cv2.GaussianBlur(r.astype(np.float32) / 255, (0, 0), 20) * .55
        s.mau = np.array(mau, np.float32); s.vien = vien[..., None]; s.q = (q * (1 - r / 255.))[..., None]; s.than = (m / 255.).astype(np.float32)[..., None]
    def dan(s, fr, dx, o):
        if o <= 0: return fr
        dx = int(dx); a, b = max(0, dx), min(W, W + dx)
        if b <= a: return fr
        S = slice(a - dx, b - dx); z = fr[:, a:b]; z = z * (1 - s.than[:, S] * .88 * o) + np.array((16, 9, 30), np.float32) * s.than[:, S] * .88 * o; z = z + s.mau * (s.q[:, S] * o); z = z * (1 - s.vien[:, S] * o) + s.mau * s.vien[:, S] * o; fr[:, a:b] = np.minimum(z, 255); return fr

def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); VN.tham_so(p); p.add_argument("--khung", default=""); a = p.parse_args(); a.dai = 21.5; L = [Anh(f) for f in a.anh]; n = len(L); lay = lambda i: L[i % n]
    m, st, total, beats, down, T = VN.nhac(a); B = [float(b) for b in beats]; gan = lambda t: min(B, key=lambda b: abs(b - t)); buoc = max(1, round(.5 / T)) * T
    f32 = lambda A: A.im.astype(np.float32); ten = (a.tieu_de or "TACTICAL MAID").upper()
    m1 = [gan(1.9), gan(4.1), gan(6.1), gan(8.1)]; m2 = [m1[3]] + [gan(8.1 + 1.6 * i) for i in (1, 2, 3)] + [gan(14.4)]; s3 = m2[-1]; d3 = gan(s3 + 1.0); e3 = gan(s3 + 3.6); 
    C = [lop_chu(lay(i), ten, ["THÔNG SỐ", "Tỉ lệ 1/12", "Cao 15 cm", d]) for i, d in ((1, "Tính: lì"), (2, "Nghề: hầu gái"), (3, "Vũ khí: đủ"))]; N = [nhoe(lay(i)) for i in (5, 6, 7)]; G = Bong(lay(8)); nut = F("arialbd.ttf", 60)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); r = np.clip(1 - np.hypot((xx - W / 2) / 900, (yy - H * .45) / 1200), 0, 1)[..., None]; TOI = np.array((19, 11, 32), np.float32) + np.array((88, 26, 128), np.float32) * r
    def anh(i, t, t0, dai): return VN.zoom(lay(i).im, 1 + .035 * em((t - t0) / dai * .5 + .25)).astype(np.float32)
    def so(fr, s):
        i = Image.fromarray(fr); d = ImageDraw.Draw(i); d.rounded_rectangle((W - 150, 70, W - 50, 150), 14, fill=(0, 0, 0)); d.text((W - 100, 110), s, font=nut, fill=(255, 214, 60), anchor="mm"); return np.asarray(i)
    def khung(t):
        if t < m1[0]: return VN.zoom(lay(0).im, 1 + .02 * t)
        if t < m1[3]:
            k = sum(t >= x for x in m1) - 1; d = t - m1[k]; A = lay(k + 1); rgb, al, bo = C[k]; u = ra_(d / .32); z = f32(A); hien = (1 - A.a) * u; dy = int(26 * (1 - u)); R = lambda q: np.roll(q, dy, 0) if dy else q
            fr = z * (1 - R(bo) * hien); fr = phoi(fr, rgb, R(al) * hien); return so(VN.zoom(np.clip(fr, 0, 255).astype(np.uint8), 1 + .03 * d / 2), "01")
        if t < s3 - .02:
            k = max(0, sum(t >= x - .3 for x in m2[1:4])); z = anh(4 + k, t, m2[k], 2.)
            if k and t < m2[k] + .3: u = (t - (m2[k] - .3)) / .6; z = luot(anh(3 + k, t, m2[k - 1], 2.), z, N[k - 1], u * u * (3 - 2 * u))
            return so(np.clip(z, 0, 255).astype(np.uint8), "02")
        A = lay(8)
        if t < e3:
            z = f32(A); u = em((t - d3 + .1) / .35)
            if u > 0:
                fr = z * (1 - u) + TOI * u; chum = em((t - (e3 - .32)) / .32)
                for j in (3, 2, 1):
                    v = ra_((t - (d3 + (j - 1) * buoc)) / .3)
                    if v > 0:
                        for g in (-1, 1): fr = G.dan(fr, g * 205 * j * v * (1 - chum), (1 - .2 * (j - 1)) * min(1, v * 1.6))
                fr = G.dan(fr, 0, u); z = phoi(fr, z, A.a)
            return so(np.clip(z, 0, 255).astype(np.uint8), "03")
        d = t - e3; z = anh(9, t, e3, 3.); w = 1 - em(d / .3); z = z * (1 - w) + TOI * w if w > 0 else z; return so(np.clip(z, 0, 255).astype(np.uint8), "03")
    if a.khung:
        ts = [m1[0] + .1, m1[0] + 1, m1[1] + 1, m1[2] + 1, m2[1] - .15, m2[1], m2[1] + .12, m2[2], d3 + .15, d3 + buoc + .3, d3 + 2 * buoc + .3, e3 - .12, e3 + .1, e3 + 1]; T_ = Image.new("RGB", (7 * 272, 2 * 484))
        for i, t in enumerate(ts): T_.paste(Image.fromarray(khung(t)).resize((270, 480)), ((i % 7) * 272, (i // 7) * 484))
        T_.save(a.khung, quality=88); print([round(x, 2) for x in ts], "beat", round(T, 3)); return
    VN.xuat(a, "hoc_douyin", khung, min(total, e3 + 2.8), m, st, m1[0] - .1)
if __name__ == "__main__": main()
