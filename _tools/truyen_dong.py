# -*- coding: utf-8 -*-
"""Truyen tranh chuyen dong: trang manga (truyen_tranh.py) -> video doc, may quay di tung khung theo nhip nhac, loi thoai hien sau khi toi khung, cuoi lui ra ca trang.
python truyen_dong.py <anh..> --loi loi.txt [--kieu] [--khung 5] [--ten_truyen ..] [--nhac ..] [--tieu_de ..] [--nhat ..] [--nhap]. Khong rung, khong lac: chi truot em va zoom cham."""
import argparse, re, unicodedata, numpy as np, cv2
import truyen_tranh as TT, video_nho as VN
W, H = VN.W, VN.H
def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); p.add_argument("--loi", default=""); p.add_argument("--kieu", default="mot_mau"); p.add_argument("--khung", type=int, default=0); p.add_argument("--ten_truyen", default=""); p.add_argument("--hat", type=int, default=1); p.add_argument("--chinh", default=""); VN.tham_so(p); a = p.parse_args()
    loi = [unicodedata.normalize("NFC", x.strip()) for x in open(a.loi, encoding="utf-8-sig").read().split("\n")] if a.loi else []; ten = unicodedata.normalize("NFC", a.ten_truyen.strip())
    g = [np.asarray(TT.trang(a.anh[:6], l, a.kieu, a.khung, ten, a.hat, chinh=a.chinh)) for l in ([], loi)]; P = TT.trang.khung; n = len(P); ph, pw = g[0].shape[:2]; print("Trang: %d khung" % n, flush=True); vien = np.full((ph + 1600, pw + 1600, 3), 24, np.uint8); L = []
    for x in g: v = vien.copy(); v[800:800 + ph, 800:800 + pw] = x; L.append((v, cv2.resize(v, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)))
    M = []                                                            # mat na sang tung khung (phan con lai toi di)
    for i, q in enumerate(P):
        m = np.zeros((ph + 1600, pw + 1600), np.uint8); cv2.fillPoly(m, [np.round(q + 800).astype(np.int32)], 255); m = cv2.dilate(m, np.ones((17, 17), np.uint8))
        if i == TT.trang.lon: m[800:800 + ph, 800:800 + pw] = np.maximum(m[800:800 + ph, 800:800 + pw], TT.trang.tran)
        M.append(cv2.resize(cv2.GaussianBlur(m, (0, 0), 5), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
    DA = [None] * (n + 2); c_ = np.zeros_like(M[0])                    # khung da doc (gop san cho nhanh)
    for i in range(n): DA[i + 1] = c_.copy(); c_ = np.maximum(c_, M[i])
    a.dai = min(34, 1.9 + 2.15 * n + 2.9); m, st, total, beats, down, T = VN.nhac(a); ly = [1.9 + 2.15 * i for i in range(n)] + [total - 2.7]; moc = []
    for x in ly: ds = [b for b in beats if not moc or b > moc[-1] + 1.0]; moc.append(float(min(ds, key=lambda b: abs(b - x) - (.18 if any(abs(b - d) < .01 for d in beats[down]) else 0))) if ds else x)
    ca = lambda k: (800 + pw / 2, 800 + ph / 2, k * min(W / pw, H / ph)); V = [ca(.97)]
    for i, q in enumerate(P):
        x0, y0 = q.min(0); x1, y1 = q.max(0); y0 = y0 - (150 if i == TT.trang.lon else 0); s = min(W * .955 / (x1 - x0), H * .82 / (y1 - y0), 1.55); V.append(((x0 + x1) / 2 + 800, (y0 + y1) / 2 + 800, s))
    V.append(ca(.97)); em = lambda u: u * u * u * (u * (6 * u - 15) + 10); D = .46; sfx = [bool(re.search(r"\[", l)) for l in (loi + [""] * n)[:n]]
    DEN = np.zeros((H, W, 3), np.uint8)
    def khung(t):
        k = sum(t >= x - D * .55 for x in moc); u = em(np.clip((t - (moc[k - 1] - D * .55)) / D, 0, 1)) if k else 1.; A, B = V[max(0, k - 1)], V[k]; cx, cy = A[0] + (B[0] - A[0]) * u, A[1] + (B[1] - A[1]) * u; s = A[2] * (B[2] / A[2]) ** u; z = 1.
        if k: d = max(0, t - moc[k - 1]); z = 1 + .022 * min(d, 3) * (1 if k <= n else -.35)       # zoom cham trong khung
        if 0 < k <= n and sfx[k - 1]: d = t - moc[k - 1] - .30; z *= 1 + (.055 * em(min(1, d / .10)) * np.exp(-max(0, d - .10) * 5.5) if d > 0 else 0)      # khung co tieng dong: nay 1 cai
        if 1 < k <= n + 1 and u < 1: z = 1 + (z - 1) * u + (.022 * 2) * (1 - u) * (1 - u)
        s *= z; b = 1 if s < .78 else 0; f = .5 if b else 1; Q = np.float32([[s / f, 0, W / 2 - cx * s], [0, s / f, H / 2 - cy * s]]); c = lambda im, q=Q: cv2.warpAffine(im, q, (W, H), flags=cv2.INTER_LINEAR, borderValue=(24, 24, 24)); qq = np.float32([[s / .5, 0, W / 2 - cx * s], [0, s / .5, H / 2 - cy * s]]); co = 1. if k > n else np.clip((t - moc[k - 1] - .24) / .14, 0, 1) if k else 0.
        hd = lambda m: cv2.warpAffine(m, qq, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32) / 255; tr = lambda x, y, w: cv2.blendLinear(x, y, w, 1 - w)      # tron 2 khung uint8 theo mat na (nhanh hon numpy ~5 lan)
        if k == 0: return cv2.convertScaleAbs(c(L[0][b]), alpha=.42)  # mo dau: ca trang lam nen toi cho tieu de
        if k > n: fr = c(L[1][b])
        else:                                                         # chu: khung da doc thi co chu, khung hien tai hien dan, khung sau chua co
            w = hd(DA[k]); w = np.maximum(w, hd(M[k - 1]) * float(co)) if co > 0 else w; fr = tr(c(L[1][b]), c(L[0][b]), w) if w.max() > 0 else c(L[0][b])
        toi = .20; a0 = np.full((H, W), .42, np.float32) if k == 1 else toi + (1 - toi) * hd(M[k - 2]) if u < 1 else 0; a1 = toi + (1 - toi) * hd(M[k - 1]) if k <= n else np.ones((H, W), np.float32); a_ = a1 if u >= 1 else a0 + (a1 - a0) * float(u); return tr(fr, DEN, np.asarray(a_, np.float32)) if k <= n or u < 1 else fr
    VN.xuat(a, "truyen_tranh", khung, total, m, st, moc[0] - .16)
if __name__ == "__main__": main()
