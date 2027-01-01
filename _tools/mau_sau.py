# -*- coding: utf-8 -*-
"""Cong thuc mau sau, dung chung cho anh (quy_trinh.py) va video (mau_video.py): diem trang / den, duong cong, tron tung mau, phan mau.
Giao dien ve cung cong thuc o mau_chung.js (congT, M8) va mau_video.html (bangJS): doi o day thi doi ca hai."""
import numpy as np
MAU8 = {"do": 0, "cam": 30, "vang": 58, "luc": 120, "ngoc": 180, "lam": 222, "tim": 268, "hong": 320}; _L = np.float32([.2126, .7152, .0722]); mem = lambda q: q * q * (3 - 2 * q)
def _so(d, k):
    try: v = float((d or {}).get(k) or 0)
    except (TypeError, ValueError): v = 0.
    return float(np.clip(v if v == v else 0, -1, 1))

def cong(P):
    """duong cong muot, khong vot, qua cac diem [[x, y]..] 0..1 -> bang 256 muc"""
    P = sorted({round(float(np.clip(x, 0, 1)), 3): float(np.clip(y, 0, 1)) for x, y in P[:16]}.items()); t = np.arange(256) / 255
    if len(P) < 2: return t.astype(np.float32)
    x, y = np.array(P).T; h = np.diff(x); d = np.diff(y) / h; m = np.r_[d[0], [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d[:-1], d[1:])], d[-1]]
    i = np.clip(np.searchsorted(x, t, "right") - 1, 0, len(h) - 1); s = np.clip((t - x[i]) / h[i], 0, 1)
    return np.clip((2 * s**3 - 3 * s**2 + 1) * y[i] + (s**3 - 2 * s**2 + s) * h[i] * m[i] + (3 * s**2 - 2 * s**3) * y[i + 1] + (s**3 - s**2) * h[i] * m[i + 1], 0, 1).astype(np.float32)

def _sac(h):
    """sac 0..360 -> rgb dam nhat"""
    h = np.asarray(h, np.float32)[..., None] / 60; return np.clip(np.abs((h + np.float32([0, 4, 2])) % 6 - 3) - 1, 0, 1)

def chuan(a, tron, phan):
    """a: {trang, den -1..1, cong {"s|r|g|b": [[x,y]..]}}, tron {"do": [sac, dam, sang] -1..1}, phan {"toi|sang": [sac 0..360, luc 0..1]} -> bang tinh san, None = khong doi gi"""
    a = a or {}; C = a.get("cong") or {}; tr, de = _so(a, "trang"), _so(a, "den"); tron = {k: [float(np.clip(float(q), -1, 1)) for q in v] for k, v in (tron or {}).items() if k in MAU8 and len(v) == 3 and any(v)}; P = {k: [float(v[0]) % 360, min(float(v[1]), 1)] for k, v in (phan or {}).items() if k in ("toi", "sang") and float(v[1]) > 0}
    if not (C or tr or de or tron or P): return None
    g = np.arange(256) / 255; t = np.clip(g + .22 * tr * g ** 2.5, 0, 1); t = np.clip(t + .16 * de * (1 - t) ** 4, 0, 1); cs = cong(C["s"]) if C.get("s") else None; B = []; T = None
    for k in "rgb": b = np.interp(t, g, cs) if cs is not None else t; B.append((np.interp(b, g, cong(C[k])) if C.get(k) else b).astype(np.float32))
    if tron:
        ks = list(MAU8); x = [MAU8[k] for k in ks]; x = [x[-1] - 360] + x + [360]; v = np.array([tron.get(k, [0, 0, 0]) for k in ks]); v = np.vstack([v[-1:], v, v[:1]]); hh = np.arange(721) / 2; i = np.clip(np.searchsorted(x, hh, "right") - 1, 0, len(x) - 2); q = mem((hh - np.array(x)[i]) / np.diff(x)[i])[:, None]; T = (v[i] * (1 - q) + v[i + 1] * q).astype(np.float32)
    return {"B": B, "T": T, "P": P}

def mau(X, K):
    """X rgb 0..1 da qua bang B"""
    T, P = K["T"], K["P"]
    if T is not None:
        mx, mn = X.max(-1), X.min(-1); c = mx - mn; d = np.maximum(c, 1e-5); r, g, b = X[..., 0], X[..., 1], X[..., 2]; h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
        w = (mem(np.clip((c / np.maximum(mx, 1e-3) - .04) / .2, 0, 1)) * np.clip(mx / .1, 0, 1))[..., None]; D = T[np.clip(np.round(h * 2), 0, 720).astype(np.int32)] * w; L = (X @ _L)[..., None]      # xam, den thi khong dung toi
        if T[:, 0].any(): X2 = mn[..., None] + c[..., None] * _sac((h + D[..., 0] * 32) % 360); X = np.clip(X2 + L - (X2 @ _L)[..., None], 0, 1)
        X = L + (X - L) * (1 + D[..., 1:2] * np.where(D[..., 1:2] > 0, .9, 1)); X = X * 2 ** (D[..., 2:3] * .9)
    if P:
        L = np.clip(X @ _L, 0, 1)[..., None]; e = np.clip(L / .05, 0, 1) * np.clip((1 - L) / .05, 0, 1)
        for k, W in (("toi", (1 - L) ** 2), ("sang", L ** 2)):
            if k in P: m = _sac(P[k][0]); X = X + W * e * (m - m @ _L) * P[k][1] * .3
    return X
