# -*- coding: utf-8 -*-
"""Video lat the bai: python the_dong.py <the.png ...> [--nhac ..] [--tieu_de ..] [--nhat ..]. Moi the truot vao dang up, lat dung nhip, vet sang quet 1 lan, giu lai cho xem; cuoi xep ca bo. The PNG do sang_tao.py lam."""
import argparse, math, numpy as np, cv2
from PIL import Image
import sang_tao as ST, video_nho as VN
W, H = VN.W, VN.H; CW, CH = 900, 1260
em = lambda u: (lambda v: v * v * v * (v * (6 * v - 15) + 10))(min(1., max(0., u))); ra_ = lambda u: 1 - (1 - min(1., max(0., u))) ** 3
def nap(T, w=CW): a = np.asarray(T.convert("RGBA").resize((w, int(w * 1.4)), Image.LANCZOS)); a = cv2.copyMakeBorder(a, 3, 3, 3, 3, cv2.BORDER_CONSTANT); return a[..., :3].copy(), a[..., 3].copy()
def dan(fr, the, cx, cy, s, goc=0., bong=1.):
    """dan the xoay quanh truc doc goc (rad), co phoi canh va bong do"""
    I, A = the; h, w = A.shape; c, z = math.cos(goc), math.sin(goc); P = []
    for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)): X, Y = u * w / 2 * c, v * h / 2; k = 1 / (1 + u * z * w / 2 / 2600); P.append((cx + X * s * k, cy + Y * s * k))
    if abs(c) < .02: return
    q = np.float32(P); 
    if c < 0: q = q[[1, 0, 3, 2]]
    M = cv2.getPerspectiveTransform(np.float32([(0, 0), (w, 0), (w, h), (0, h)]), q); a = cv2.warpPerspective(A, M, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32) / 255
    if bong > 0: b = cv2.resize(a, (W // 8, H // 8), interpolation=cv2.INTER_AREA); b = cv2.GaussianBlur(cv2.warpAffine(b, np.float32([[1, 0, 2], [0, 1, 5]]), (W // 8, H // 8)), (0, 0), 5); b = cv2.resize(b, (W, H)) * .62 * bong; fr[:] = cv2.blendLinear(np.zeros_like(fr), fr, b, 1 - b)
    x = cv2.warpPerspective(I, M, (W, H), flags=cv2.INTER_LINEAR); x = cv2.convertScaleAbs(x, alpha=.62 + .38 * abs(c)); fr[:] = cv2.blendLinear(x, fr, a, 1 - a)
def main():
    p = argparse.ArgumentParser(); p.add_argument("the", nargs="+"); VN.tham_so(p); a = p.parse_args(); G = [Image.open(f) for f in a.the[:9]]; n = len(G); L = [nap(g) for g in G]; sau = nap(ST.mat_sau()); sau0 = nap(ST.mat_sau(chu=False)); mau = [np.asarray(g.convert("RGB").resize((60, 84)).crop((8, 12, 52, 50)), np.float32).reshape(-1, 3) for g in G]; mau = [m[np.argsort(m.max(1) - m.min(1))[-300:]].mean(0) for m in mau]; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); r = np.clip(1 - np.hypot((xx - W / 2) / W, (yy - H * .47) / H) * 1.25, 0, 1) ** 1.6
    NE = [np.clip((np.array((13, 13, 18)) + m * .50 * r[..., None]) + np.random.default_rng(1).uniform(-1, 1, (H, W, 1)), 0, 255).astype(np.uint8) for m in mau]; GI = min(2.7, max(2.0, 24 / max(n, 1))); a.dai = min(36, 1.9 + n * GI + (3.4 if n > 1 else 1.6)); m, st, total, beats, down, T = VN.nhac(a); lat = []
    for i in range(n): x = 2.25 + i * (total - 1.9 - (3.4 if n > 1 else 1.6)) / n; ds = [b for b in beats if not lat or b > lat[-1] + 1.2]; lat.append(float(min(ds, key=lambda b: abs(b - x) - (.2 if any(abs(b - q) < .01 for q in beats[down]) else 0))) if ds else x)
    nua = .26; het = total - 3.0 if n > 1 else total + 9; cot = 1 if n == 1 else 2 if n <= 4 else 3; hang = math.ceil(n / cot); s1 = min((W - 70) / cot / (CW + 36), (H - 420) / hang / (CH + 40)); cho = lambda i: ((W / 2 + ((i % cot) - ((n - (i // cot) * cot if i // cot == hang - 1 and n % cot else cot) - 1) / 2) * (CW + 36) * s1), H / 2 + (i // cot - (hang - 1) / 2) * (CH + 40) * s1)
    def khung(t):
        k = max(0, sum(t >= x - .62 for x in lat) - 1) if t >= lat[0] - .62 else 0; u = em((t - (lat[k] - .62)) / .5) if k else 1.; w = em((t - het) / .7) if n > 1 else 0; fr = NE[k].copy() if u >= 1 or not k else cv2.addWeighted(NE[k], u, NE[k - 1], 1 - u, 0)
        def ve(i, dx=0.):
            d = t - lat[i]; g = math.pi * (1 - em((d + nua) / (2 * nua))); up = g > math.pi / 2; s = 1 + .035 * math.sin(math.pi * min(1, max(0, (d + nua) / (2 * nua)))) + .012 * min(2.5, max(0, d)); the = sau if up else L[i]; q0 = min(1, max(0, (t - (lat[0] - nua - .33)) / .2)); the = (cv2.addWeighted(sau[0], q0, sau0[0], 1 - q0, 0), sau[1]) if up and i == 0 and q0 < 1 else the        # luc con tieu de thi lung the khong co chu
            if not up and .12 < d < .95:                              # vet sang quet cheo qua the 1 lan
                q = (d - .12) / .83; h_, w_ = the[1].shape; X = np.arange(w_, dtype=np.float32)[None] + np.arange(h_, dtype=np.float32)[:, None] * .45; c = -200 + (w_ + h_ * .45 + 400) * em(q); v = np.exp(-((X - c) / 85) ** 2) * .55 * math.sin(math.pi * q); the = (cv2.blendLinear(np.full_like(the[0], 255), the[0], v, 1 - v), the[1])
            x, y = cho(i); dan(fr, the, (W / 2 + dx) * (1 - w) + x * w, H * .48 * (1 - w) + y * w, s * (1 - w) + s1 * w, g)
        if t < lat[0] - .62 or k == 0 and u >= 1 and w == 0: ve(0)
        elif w == 0:
            if u < 1: ve(k - 1, -(W * 1.15) * u)
            ve(k, W * 1.15 * (1 - u))
        else:
            for i in range(n):
                if i != k: x, y = cho(i); e = ra_((t - het - .10 - .05 * i) / .6); dan(fr, L[i], x + (W * .9) * (1 if i % 2 else -1) * (1 - e), y, s1, 0) if e > 0 else None
            ve(k)
        return fr
    VN.xuat(a, "lat_the", khung, total, m, st, lat[0] - nua - .05)
if __name__ == "__main__": main()
