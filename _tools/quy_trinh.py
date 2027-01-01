# -*- coding: utf-8 -*-
"""CHINH ANH THEO QUY TRINH: gop moi buoc (lam sach > nen > cat, xoay > anh sang > mau > toi vien) thanh 1 cong thuc Q, luon tinh lai tu anh goc
nen quay lai sua buoc nao cung khong mat buoc khac, khong nen JPG nhieu lan.
  python quy_trinh.py <viec.json>       {"Q": {...}, "anh": [duong dan...]}  -> ket qua/chinh anh/<ten>_xong.jpg
Q: {"goc","nguon" (ban da xoa vat, trong = goc), "cat":{"tl":"goc|9:16|3:4|4:5|1:1|16:9","cx","cy","z","xoay"}, "as":{sang,tp,vs,vt,am,dam,net,trang,den} -1..1 + "cong": {"s|r|g|b": [[x,y]..]}, "tron": {"do|cam|..": [sac,dam,sang]}, "phan": {"toi|sang": [sac 0..360, luc 0..1]}, "can":{"g":[r,g,b],"m","k":"tay|tu"} (can mau), "mau":{"k": "phim_trailer|lut_A|mau (giong anh "p")","m"}, "co": [net co sang toi], "nen":{"mo","toi" 0..1,"am" -1..1}, "mm": mong muon da go (quy_trinh.html), "vien": 0..1}"""
import os, sys, json, math, threading
import numpy as np, cv2
from PIL import Image
import video_nho as V, lut as LUT, mau_phim as MP, rua_raw as RR
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RA = os.path.join(GOC, "ket qua", "chinh anh"); TL = {"9:16": 9 / 16, "3:4": 3 / 4, "4:5": 4 / 5, "1:1": 1., "16:9": 16 / 9, "4:3": 4 / 3}
_NHO, _TAM = {}, {}; KHOA_TAM = threading.Lock()
class ThieuMatNa(Exception): pass
so = lambda d, k, m=0.: float((d or {}).get(k) if (d or {}).get(k) is not None else m)
dd = lambda p: p if os.path.isabs(p) else os.path.join(GOC, p)

def doc(p, w):
    st = os.stat(p); k = (p, st.st_mtime_ns, st.st_size, w)
    if w is None: return V.doc(p)
    if k not in _NHO:
        while len(_NHO) > 14: _NHO.pop(next(iter(_NHO)))
        _NHO[k] = V.doc(p, w)
    return _NHO[k]

def tam(p):
    """[x, y] cho sang (dau + than) va khung mo hinh, 0..1 theo anh chua cat"""
    st = os.stat(p); f = os.path.join(GOC, "_work", "mat_tay.json"); k = (p, st.st_mtime_ns, os.path.getmtime(f) if os.path.exists(f) else 0)
    with KHOA_TAM:                       # anh moi: tim mo hinh mat 5-20 giay
        if k not in _TAM:
            import chu_the as CT
            _TAM[k] = (MP.tam(p), (CT.find(p) or {}).get("bbox") or [.15, .08, .85, .95])
        return _TAM[k]

def khung(cat, W, H):
    """khung cat: (cx, cy, w, h, goc rad) pixel. Luon nam tron trong anh, ke ca khi xoay (cung cong thuc voi quy_trinh.html)"""
    r = TL.get((cat or {}).get("tl")) or W / H; g = math.radians(so(cat, "xoay")); c, s = abs(math.cos(g)), abs(math.sin(g)); h = min(W / (r * c + s), H / (r * s + c)) / max(so(cat, "z", 1), 1); w = r * h
    ax, ay = (w * c + h * s) / 2, (w * s + h * c) / 2; return min(max(so(cat, "cx", .5) * W, ax), W - ax), min(max(so(cat, "cy", .5) * H, ay), H - ay), w, h, g

def cat_anh(I, cat):
    H, W = I.shape[:2]; cx, cy, w, h, g = khung(cat, W, H); ow, oh = max(int(round(w)), 8), max(int(round(h)), 8); c, s = math.cos(g), math.sin(g); M = np.float32([[c, s, cx - c * ow / 2 - s * oh / 2], [-s, c, cy + s * ow / 2 - c * oh / 2]])      # goc duong = xoay hinh theo chieu kim dong ho
    if abs(g) < 1e-6: x, y = int(round(cx - ow / 2)), int(round(cy - oh / 2)); x, y = min(max(x, 0), W - ow), min(max(y, 0), H - oh); return I[y:y + oh, x:x + ow], M
    return cv2.warpAffine(I, M, (ow, oh), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE), M

co_nen = lambda n: so(n, "mo") > 0 or so(n, "toi") > 0 or so(n, "am") != 0
def mat_na(p, W, H, tao=False):
    import mat_na_chu as MC
    if not tao and not os.path.isfile(os.path.join(MC.KHO, MC.khoa(p) + ".png")): raise ThieuMatNa()
    return np.asarray(MC.chung(p).resize((W, H), Image.LANCZOS), np.float32) / 255

def lam_nen(I, A, mo, toi, b, am=0.):
    """mo + toi nen, mo hinh giu nguyen; nen mo tinh rieng nen khong lem mau mo hinh; san gan chan giu net hon"""
    H, W = A.shape; o = I.astype(np.float32); y1 = b[3] * H; cao = max((b[3] - b[1]) * H, 1); yy = np.arange(H, dtype=np.float32)[:, None]; A = cv2.GaussianBlur(A, (0, 0), max(max(H, W) / 2400, .6))
    if mo > 0:
        sg = max(H, W) * .022 * mo; q = max(int(sg / 3), 1); g = np.clip(1 - A * 1.25, 0, 1); hw = (max(W // q, 2), max(H // q, 2)); a = cv2.GaussianBlur(cv2.resize(o * g[..., None], hw, interpolation=cv2.INTER_AREA), (0, 0), sg / q); k = cv2.GaussianBlur(cv2.resize(g, hw, interpolation=cv2.INTER_AREA), (0, 0), sg / q)
        a = cv2.resize(a / np.maximum(k, 1e-3)[..., None], (W, H), interpolation=cv2.INTER_LINEAR); xa = np.clip((y1 - .10 * cao - yy) / (.30 * cao), 0, 1); xa = np.maximum(xa, np.clip((yy - y1 - .04 * cao) / (.3 * cao), 0, 1) * .6); nen = o + (a - o) * xa[..., None]
    else: nen = o
    if toi > 0:
        cx = (b[0] + b[2]) / 2 * W; cy = (b[1] * .6 + b[3] * .4) * H; xx = np.arange(W, dtype=np.float32)[None]; g = np.exp(-(((xx - cx) / (.62 * cao)) ** 2 + ((yy - cy) / (.72 * cao)) ** 2)); nen = nen * (1 - toi * (.92 - .42 * g))[..., None]
    if am: nen = nen * np.float32([1 + .2 * am, 1 + .02 * am, 1 - .24 * am])          # am / lanh rieng nen
    return np.clip(o * A[..., None] + nen * (1 - A[..., None]) + .5, 0, 255).astype(np.uint8)

def lam_co(I, co):
    """co sang toi: moi net {"p": [[x,y]..] 0..1 theo anh goc, "c": co co / canh dai, "v": -1..1}; mep net bam theo mep vat trong anh"""
    H, W = I.shape[:2]; k = min(700 / max(H, W), 1); w, h = max(int(W * k), 8), max(int(H * k), 8); G = np.zeros((h, w), np.float32)
    for n in co[:200]:
        P = np.array([[so({"a": q[0]}, "a") * w, so({"a": q[1]}, "a") * h] for q in n.get("p") or []], np.float64); c = max(so(n, "c", .05) * max(h, w), 2)
        if not len(P): continue
        m = np.zeros((h, w), np.uint8); cv2.polylines(m, [np.round(np.clip(P, -4 * w, 4 * w) * 8).astype(np.int32).reshape(-1, 1, 2)], False, 255, max(int(round(c * .62)), 1), cv2.LINE_AA, 3)
        if len(P) < 2: cv2.circle(m, tuple(int(round(v)) for v in P[0]), max(int(round(c * .31)), 1), 255, -1, cv2.LINE_AA)
        G += cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), max(c * .24, .8)) * float(np.clip(so(n, "v"), -1, 1))
    if not np.any(G): return I
    L = RR.lum(cv2.resize(I, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255); r = 2 * max(int(max(h, w) * .012), 2) + 1; b = lambda x: cv2.boxFilter(x, -1, (r, r)); mi, mg = b(L), b(G); a = (b(L * G) - mi * mg) / (b(L * L) - mi * mi + .002); q = b(a) * L + b(mg - a * mi)
    G = cv2.resize(np.clip(q, -1.6, 1.6), (W, H), interpolation=cv2.INTER_LINEAR); X = I.astype(np.float32) / 255; g = 2 ** (np.abs(G) * 1.2); Y = np.clip(X.max(2), 1e-3, 1); Y2 = np.where(G > 0, 1 - (1 - Y) ** g, Y / g)
    return np.clip(X * (Y2 / Y)[..., None] * 255 + .5, 0, 255).astype(np.uint8)

def _tong(I, b):
    """do rieng vung mo hinh (b) va ria anh: phan vi do sang vung giua, trung vi do sang ria, mau trung tinh, do dam"""
    import dong_tong as DT
    H, W = I.shape[:2]; L = cv2.cvtColor(I[::2, ::2], cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32) / 2.55; h, w = L.shape; e = max(int(min(h, w) * .09), 1); ria = np.concatenate([L[:e].ravel(), L[int(h * .3):int(h * .85), :e].ravel(), L[int(h * .3):int(h * .85), -e:].ravel()]); g = L[int(max(b[1], 0) * h):max(int(b[3] * h), 2), int(max(b[0], 0) * w):max(int(b[2] * w), 2)]
    return np.percentile(g if g.size > 50 else L, DT.P), float(np.median(ria)), DT.do(I)

def giong_mau(I, p, m, b):
    """tong giong anh mau p: duong sang tinh tren mo hinh (khong lam xin cho sang), ria anh toi / sang dan theo ria anh mau"""
    import dong_tong as DT
    if not p or not os.path.isfile(dd(p)): return I
    k = min(700 / max(I.shape[:2]), 1); n = cv2.resize(I, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); (pa, ra, da), (pb, rb, db) = _tong(doc(dd(p), 700), (.2, .12, .8, .92)), _tong(n, b)
    d = np.clip(pa - pb, [-14, -16, -18, -16, -9, -6, -3], [10, 14, 18, 20, 18, 14, 8]); H, W = I.shape[:2]; o = []; tv = lambda x: DT.ap(x, (pb + d, da[1], da[2]), (pb, db[1], db[2]), m)
    for y in range(0, H, 800): o.append(tv(I[y:y + 800]))
    I = np.vstack(o); r1 = float(np.median(_tong(tv(n), b)[1])); g = float(np.clip((ra + 7) / (r1 + 7), .24, 1.15)) ** m; cx, cy = (b[0] + b[2]) / 2 * W, (b[1] + b[3]) / 2 * H; rx, ry = max((b[2] - b[0]) * W * .62, W * .25), max((b[3] - b[1]) * H * .60, H * .3); yy, xx = np.ogrid[0:H, 0:W]
    q = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2).astype(np.float32); q = np.clip((q - .35) / 1.35, 0, 1); q = q * q * (3 - 2 * q); return np.clip(I * (1 + (g - 1) * q)[..., None] + .5, 0, 255).astype(np.uint8)

_L = np.float32([.2126, .7152, .0722])
def _tt(v): v = np.asarray(v, np.float32); return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
def _ng(v): v = np.clip(np.asarray(v, np.float32), 0, 1); return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)

def do_can(p, x=None, y=None):
    """CAN MAU: do 1 cho dang le trang / xam (x, y 0..1 theo anh goc), hoac de may tu tim vung trang tren mo hinh. Tra ve he so nhan tung kenh (anh sang that)"""
    I = doc(p, 1400); H, W = I.shape[:2]; tay = x is not None
    if tay:
        r = max(int(max(H, W) * .007), 3); X, Y = int(np.clip(x, 0, 1) * (W - 1)), int(np.clip(y, 0, 1) * (H - 1)); v = I[max(Y - r, 0):Y + r + 1, max(X - r, 0):X + r + 1].reshape(-1, 3); v2 = v[v.max(1) < 252]
        if len(v2) < len(v) * .3: return {"loi": "Chỗ này sáng quá, máy không còn đọc được màu. Bấm chỗ trắng hơi tối hơn, ví dụ phần có bóng nhẹ."}
        c = np.median(v2, 0)
        if c.max() < 38: return {"loi": "Chỗ này tối quá. Bấm chỗ trắng hoặc xám sáng hơn."}
    else:
        b = tam(p)[1]; v = I[int(b[1] * H):int(b[3] * H):2, int(b[0] * W):int(b[2] * W):2].reshape(-1, 3); l = cv2.cvtColor((v[None] / 255).astype(np.float32), cv2.COLOR_RGB2LAB)[0]; C = np.hypot(l[:, 1], l[:, 2]); k = (l[:, 0] > 42) & (v.max(1) < 251) & (C < 34); khong = {"loi": "Máy không tìm thấy vùng trắng hay xám đủ chắc trên mô hình. Bấm tay vào một chỗ trắng giúp nhé."}
        if k.sum() < max(len(v) * .04, 200): return khong
        k &= l[:, 0] >= np.percentile(l[k, 0], 45); h, xe, ye = np.histogram2d(l[k, 1], l[k, 2], bins=52, range=[[-34, 34]] * 2); h = cv2.GaussianBlur(h.astype(np.float32), (0, 0), 1.3); i, j = np.unravel_index(int(h.argmax()), h.shape); a0, b0 = (xe[i] + xe[i + 1]) / 2, (ye[j] + ye[j + 1]) / 2; k &= np.hypot(l[:, 1] - a0, l[:, 2] - b0) < 4.5
        if k.sum() < len(v) * .025: return khong
        c = np.median(v[k], 0)
    l = cv2.cvtColor(np.float32([[c / 255]]), cv2.COLOR_RGB2LAB)[0, 0]; am = float(np.hypot(l[1], l[2])); t = _tt(c / 255); g = np.clip(float(t @ _L) / np.maximum(t, 1e-3), .35, 2.8)
    if tay and am > 42: return {"loi": "Chỗ này có màu rõ, không phải trắng hay xám nên cân theo sẽ sai. Bấm chỗ khác nhé."}
    goc = math.degrees(math.atan2(l[2], l[1])) % 360; mau = "hồng" if goc < 35 or goc >= 335 else "cam" if goc < 70 else "vàng" if goc < 115 else "xanh lá" if goc < 200 else "xanh dương" if goc < 290 else "tím"
    return {"g": [round(float(q), 4) for q in g], "am": round(am, 1), "mau": mau, "c": [int(q) for q in c], "canh": bool(tay and am > 24)}

def can_mau(I, c):
    """nhan tung kenh trong anh sang that; cho trang da chay thi cho ve trang han, khong de am mau nguoc"""
    g = (c or {}).get("g"); m = so(c, "m", 1)
    if not g or len(g) != 3 or m <= 0: return I
    g = np.clip(np.float32([float(q) for q in g]), .3, 3) ** m; t = np.stack([_ng(_tt(np.arange(256) / 255) * q) * 255 for q in g], 1).astype(np.float32); o = np.empty_like(I); mem = lambda q: q * q * (3 - 2 * q)
    for y in range(0, I.shape[0], 600):
        s = I[y:y + 600]; X = np.stack([t[:, i][s[..., i]] for i in range(3)], -1); a = s.max(2).astype(np.float32); w = mem(np.clip((a - 196) / 58, 0, 1)) ** 1.6 * mem(np.clip((s.min(2) - 130.) / 100, 0, 1)); o[y:y + 600] = np.clip(X + (a[..., None] - X) * w[..., None] + .5, 0, 255)
    return o

def anh_sang(I, a):
    v = {k: so(a, k) for k in ("sang", "tp", "vs", "vt", "am", "dam", "net")}
    if not any(v.values()): return I
    H, W = I.shape[:2]; X = (I.astype(np.float32) / 255); L = RR.lum(X); L0 = np.clip(RR.guided(L, max(H, W) * .03, .012), 0, 1) if v["vs"] or v["vt"] or v["net"] else L; k = np.ones_like(L)
    if v["vt"]: k *= 2 ** (v["vt"] * 1.5 * np.clip(1 - L0 / .55, 0, 1) ** 1.2 * np.clip(L0 / .04, .25, 1))        # vung toi, chua goc den tuyen
    if v["vs"]: k *= 2 ** (v["vs"] * .9 * np.clip((L0 - .45) / .5, 0, 1))
    if v["net"] > 0: k *= np.clip(1 + (L - L0) * 1.1 * v["net"] / np.maximum(L, .08), .6, 1.6)                    # ro chi tiet: tuong phan cuc bo
    Y = L * k
    if v["sang"]: Y = 1 - (1 - np.clip(Y, 0, 1)) ** (2 ** (v["sang"] * 1.1)) if v["sang"] > 0 else Y * 2 ** (v["sang"] * 1.3)
    if v["tp"]: z = np.clip(Y, 0, 1); S = z * z * (3 - 2 * z); Y = Y + (S - z) * v["tp"] * 1.1 if v["tp"] > 0 else z + (.5 + (z - .5) * .55 - z) * -v["tp"]
    q = np.minimum(np.clip(Y, 0, None) / np.maximum(L, 1e-3), 8)[..., None]; X = X * q; tr = np.maximum(X.max(2) - 1, 0)[..., None]; X = np.where(tr > 0, X + (np.clip(Y, 0, 1)[..., None] - X) * np.clip(tr / np.maximum(X.max(2)[..., None] - np.clip(Y, 0, 1)[..., None], 1e-3), 0, 1), X)       # chay thi nhat mau dan, khong doi mau
    if v["am"]: m = v["am"]; X = X * np.float32([1 + .13 * m, 1 + .01 * m, 1 - .16 * m]); 
    if v["dam"]:
        g = RR.lum(X)[..., None]; bh = (X.max(2) - X.min(2))[..., None]; X = g + (X - g) * (1 + v["dam"] * (.75 * (1 - np.clip(bh, 0, 1) * .6) if v["dam"] > 0 else 1.))
    if v["net"] > 0: L = RR.lum(X); d = L - cv2.GaussianBlur(L, (0, 0), max(max(H, W) / 2200, .7)); d = np.sign(d) * np.maximum(np.abs(d) - .006, 0); X = X + (d * 1.0 * v["net"])[..., None]
    return np.clip(X * 255 + .5, 0, 255).astype(np.uint8)

def _cong(P):
    """duong cong muot, khong vot (Fritsch-Carlson), qua cac diem [[x, y]..] 0..1 -> bang 256 muc. quy_trinh.html ve cung cong thuc (congT)"""
    P = sorted({round(float(np.clip(x, 0, 1)), 3): float(np.clip(y, 0, 1)) for x, y in P}.items()); t = np.arange(256) / 255
    if len(P) < 2: return t.astype(np.float32)
    x, y = np.array(P).T; h = np.diff(x); d = np.diff(y) / h; m = np.r_[d[0], [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d[:-1], d[1:])], d[-1]]
    i = np.clip(np.searchsorted(x, t, "right") - 1, 0, len(h) - 1); s = np.clip((t - x[i]) / h[i], 0, 1)
    return np.clip((2 * s**3 - 3 * s**2 + 1) * y[i] + (s**3 - 2 * s**2 + s) * h[i] * m[i] + (3 * s**2 - 2 * s**3) * y[i + 1] + (s**3 - s**2) * h[i] * m[i + 1], 0, 1).astype(np.float32)

MAU8 = {"do": 0, "cam": 30, "vang": 58, "luc": 120, "ngoc": 180, "lam": 222, "tim": 268, "hong": 320}      # quy_trinh.html: M8 cung so nay
def _sac(h):
    """sac 0..360 -> rgb dam nhat"""
    h = np.asarray(h, np.float32)[..., None] / 60; return np.clip(np.abs((h + np.float32([0, 4, 2])) % 6 - 3) - 1, 0, 1)

def mau_sau(I, a, tron, phan):
    """diem trang / den + duong cong (a), tron tung mau {"do": [sac, dam, sang] -1..1}, phan mau {"toi": [sac 0..360, luc 0..1], "sang": [...]}"""
    a = a or {}; C = a.get("cong") or {}; tr, de = so(a, "trang"), so(a, "den"); tron = {k: [float(np.clip(float(q), -1, 1)) for q in v] for k, v in (tron or {}).items() if k in MAU8 and len(v) == 3 and any(v)}; P = {k: v for k, v in (phan or {}).items() if k in ("toi", "sang") and float(v[1]) > 0}
    if not (C or tr or de or tron or P): return I
    t = np.arange(256) / 255; t = np.clip(t + .22 * tr * t ** 2.5, 0, 1); t = np.clip(t + .16 * de * (1 - t) ** 4, 0, 1); g = np.arange(256) / 255; cs = _cong(C["s"]) if C.get("s") else None; B = []
    for k in "rgb": b = np.interp(t, g, cs) if cs is not None else t; B.append((np.interp(b, g, _cong(C[k])) if C.get(k) else b).astype(np.float32))
    if tron:
        ks = list(MAU8); x = [MAU8[k] for k in ks]; x = [x[-1] - 360] + x + [360]; v = np.array([tron.get(k, [0, 0, 0]) for k in ks]); v = np.vstack([v[-1:], v, v[:1]]); hh = np.arange(721) / 2; i = np.clip(np.searchsorted(x, hh, "right") - 1, 0, len(x) - 2); q = (hh - np.array(x)[i]) / np.diff(x)[i]; q = (q * q * (3 - 2 * q))[:, None]; T = (v[i] * (1 - q) + v[i + 1] * q).astype(np.float32)
    o = np.empty_like(I); mem = lambda q: q * q * (3 - 2 * q)
    for y in range(0, I.shape[0], 400):
        s = I[y:y + 400]; X = np.stack([B[i][s[..., i]] for i in range(3)], -1)
        if tron:
            mx, mn = X.max(2), X.min(2); c = mx - mn; d = np.maximum(c, 1e-5); r, gg, b = X[..., 0], X[..., 1], X[..., 2]; h = np.where(mx == r, ((gg - b) / d) % 6, np.where(mx == gg, (b - r) / d + 2, (r - gg) / d + 4)) * 60
            w = (mem(np.clip((c / np.maximum(mx, 1e-3) - .04) / .2, 0, 1)) * np.clip(mx / .1, 0, 1))[..., None]; D = T[np.clip(np.round(h * 2), 0, 720).astype(np.int32)] * w; L = (X @ _L)[..., None]      # xam, den thi khong dung toi
            if T[:, 0].any(): X2 = mn[..., None] + c[..., None] * _sac((h + D[..., 0] * 32) % 360); X = np.clip(X2 + L - (X2 @ _L)[..., None], 0, 1)
            X = L + (X - L) * (1 + D[..., 1:2] * np.where(D[..., 1:2] > 0, .9, 1)); X = X * 2 ** (D[..., 2:3] * .9)
        if P:
            L = np.clip(X @ _L, 0, 1)[..., None]; e = np.clip(L / .05, 0, 1) * np.clip((1 - L) / .05, 0, 1)
            for k, W in (("toi", (1 - L) ** 2), ("sang", L ** 2)):
                if k in P: m = _sac(float(P[k][0]) % 360); X = X + W * e * (m - m @ _L) * min(float(P[k][1]), 1) * .3
        o[y:y + 400] = np.clip(X * 255 + .5, 0, 255)
    return o

def ve(Q, w=None, tao=False):
    """w: canh dai toi da khi xem truoc (None = du do phan giai)"""
    p = dd(Q.get("nguon") or Q["goc"]); I = can_mau(doc(p, w), Q.get("can")); H, W = I.shape[:2]; n = Q.get("nen") or {}; mk = (Q.get("mau") or {}).get("k") or ""
    t, b = tam(dd(Q["goc"])) if mk.startswith("phim_") or mk == "mau" or co_nen(n) else ((.5, .4), [0, 0, 1, 1])      # khong can thi khong cho tim mo hinh
    if co_nen(n): I = lam_nen(I, mat_na(p, W, H, tao), so(n, "mo"), so(n, "toi"), b, float(np.clip(so(n, "am"), -1, 1)))
    if Q.get("co"): I = lam_co(I, Q["co"])
    I, M = cat_anh(I, Q.get("cat")); h, w2 = I.shape[:2]; Mi = np.linalg.inv(M[:, :2].astype(np.float64)); q = Mi @ (np.array([t[0] * W, t[1] * H]) - M[:, 2]); g = np.array([Mi @ (np.array([x * W, y * H]) - M[:, 2]) for x in b[::2] for y in b[1::2]]) / (w2, h); bc = (*np.clip(g.min(0), 0, .9), *np.clip(g.max(0), .1, 1)); t = (float(np.clip(q[0] / w2, .1, .9)), float(np.clip(q[1] / h, .1, .9)))
    I = mau_sau(anh_sang(I, Q.get("as")), Q.get("as"), Q.get("tron"), Q.get("phan")); m = Q.get("mau") or {}; k = m.get("k") or ""; mm = so(m, "m", 1)
    if k.startswith("phim_") and k[5:] in MP.ANH: I = MP.loc(np.ascontiguousarray(I), t, k[5:], mm, so(m, "toi", 1))
    elif k == "mau": I = giong_mau(I, m.get("p"), mm, bc)
    elif k.startswith("lut_"): I = np.vstack([LUT.apply(I[y:y + 400], k[4:], mm) for y in range(0, h, 400)])
    v = so(Q, "vien")
    if v > 0: yy, xx = np.ogrid[0:h, 0:w2]; r = ((xx - w2 / 2) / (w2 * .70)) ** 2 + ((yy - h / 2) / (h * .70)) ** 2; I = np.clip(I * (1 - v * .85 * np.clip(r, 0, 1) ** 1.4).astype(np.float32)[..., None] + .5, 0, 255).astype(np.uint8)
    return I

def do(p):
    """do anh de tu chinh: muc sang mo hinh, do nghieng cua nen, khung mo hinh"""
    import bo_cuc as BC
    I = doc(p, 1400); H, W = I.shape[:2]; t, b = tam(p); A = np.zeros((H, W), np.float32); A[int((b[1] + .06 * (b[3] - b[1])) * H):int(b[3] * H), int((b[0] + .15 * (b[2] - b[0])) * W):int((b[2] - .15 * (b[2] - b[0])) * W)] = 1
    try: g, tin = BC.do_nghieng(I, A)[:2]
    except Exception: g, tin = 0., 0.
    X = RR.lum(I[int(b[1] * H):int(b[3] * H):3, int(b[0] * W):int(b[2] * W):3].astype(np.float32) / 255); L = RR.lum(I[::4, ::4].astype(np.float32) / 255); p5, p50, p95 = np.percentile(X, [5, 50, 95]); l2, l98 = np.percentile(L, [1, 99]); kep = lambda x, a, c: round(float(np.clip(x, a, c)), 2)
    a = {"sang": kep((.46 - p50) * 1.5, 0, .45), "tp": kep((.88 - (l98 - l2)) * 1.6, 0, .4), "vt": kep((.13 - p5) * 3.2, 0, .45), "vs": kep((.93 - p95) * 2.5, -.15, 0), "net": .3, "dam": .08, "am": 0}
    return {"as": a, "nghieng": round(g, 2), "tin": round(tin, 2), "khung": [round(float(x), 3) for x in b], "W": W, "H": H, "toi": bool(p50 < .2)}

def main():
    d = json.load(open(sys.argv[1], encoding="utf-8")); Q = d["Q"]; ds = d.get("anh") or [Q["goc"]]; os.makedirs(RA, exist_ok=True)
    for i, p in enumerate(ds):
        q = json.loads(json.dumps(Q))
        if p != Q["goc"]:                    # anh khac trong loat: cung mau, anh sang, nen, ti le; khung thi canh theo mo hinh cua chinh anh do
            q.update(goc=p, nguon="", co=[]); c = q.get("cat") or {}; b = tam(dd(p))[1] if c.get("tl") in TL else [0, 0, 1, 1]; q["cat"] = {"tl": c.get("tl"), "cx": (b[0] + b[2]) / 2, "cy": (b[1] + b[3]) / 2, "z": 1, "xoay": 0}
            if (Q.get("can") or {}).get("k") == "tu": g = do_can(dd(p)); q["can"] = {**Q["can"], "g": g["g"]} if g.get("g") else None      # may tu can: do rieng tung anh; bam tay: cung he so (cung buoi chup)
            if d.get("tu_sang"): a = do(dd(p))["as"]; q["as"] = {**(q.get("as") or {}), **{k: float(np.clip(a[k] + sum(so(y.get("a"), "as." + k) for y in Q.get("mm") or []), -1, 1)) for k in ("sang", "tp", "vt", "vs")}}
        if co_nen(q.get("nen")): print("Tách mô hình khỏi nền (ảnh mới khoảng 20 giây)…", flush=True)
        o = ve(q, None, True); g = os.path.join(RA, os.path.splitext(os.path.basename(p))[0] + "_xong"); r = g + ".jpg"; n = 2
        while os.path.exists(r): r = "%s_%d.jpg" % (g, n); n += 1
        Image.fromarray(o).save(r, quality=95, subsampling=0); print("TIEN_DO %d/%d\nXong: %s" % (i + 1, len(ds), r), flush=True)
if __name__ == "__main__": main()
