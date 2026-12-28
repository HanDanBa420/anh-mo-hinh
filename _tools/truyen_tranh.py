# -*- coding: utf-8 -*-
"""Trang truyen tranh (manga) tu anh mo hinh: python truyen_tranh.py <anh1> [anh2 ...] [--loi loi.txt] [--kieu den_trang|mot_mau|mau] [--khung 4] [--tieu_de ..] [--hat 1]
loi.txt: moi dong = 1 khung (dong trong = khong co chu). Trong dong: "a / b" = 2 bong bong; het bang ! = bong bong gai (la to); bat dau bang * = o loi ke; [ドン] = chu tieng dong.
Anh vao khung theo thu tu; it anh hon so khung thi dung lai anh do o goc can khac. Khung lon nhat: mo hinh tran ra ngoai khung. Ket qua: ket qua/truyen tranh/."""
import argparse, os, re, math, unicodedata, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
import chu_the, poster as PO
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); RA = os.path.join(ROOT, "ket qua", "truyen tranh")
W, H, LE = 2000, 2828, 84
# khung: da giac theo ti le vung trong le (x, y 0..1), kieu cat: toan | vua | can | mat; khung "tran" = mo hinh tran ra ngoai
BO = {
 3: [([(0, 0), (1, 0), (1, .56), (0, .60)], "toan", 1), ([(0, .60), (.46, .582), (.54, 1), (0, 1)], "can", 0), ([(.46, .582), (1, .56), (1, 1), (.54, 1)], "vua", 0)],
 4: [([(0, 0), (.60, 0), (.52, .27), (0, .27)], "vua", 0), ([(.60, 0), (1, 0), (1, .27), (.52, .27)], "can", 0), ([(0, .27), (1, .27), (1, .41), (0, .45)], "mat", 0), ([(0, .45), (1, .41), (1, 1), (0, 1)], "toan", 1)],
 5: [([(0, 0), (.44, 0), (.52, .26), (0, .29)], "can", 0), ([(.44, 0), (1, 0), (1, .24), (.52, .26)], "vua", 0), ([(0, .29), (1, .24), (1, .70), (0, .74)], "toan", 1), ([(0, .74), (.50, .72), (.44, 1), (0, 1)], "vua", 0), ([(.50, .72), (1, .70), (1, 1), (.44, 1)], "can", 0)],
 6: [([(0, 0), (.56, 0), (.48, .23), (0, .23)], "vua", 0), ([(.56, 0), (1, 0), (1, .23), (.48, .23)], "can", 0), ([(0, .23), (.58, .23), (.58, .69), (0, .72)], "toan", 1), ([(.58, .23), (1, .23), (1, .45), (.58, .47)], "can", 0), ([(.58, .47), (1, .45), (1, .67), (.58, .69)], "vua", 0), ([(0, .72), (1, .67), (1, 1), (0, 1)], "mat", 0)]}
def guong(so):
    """bo cuc lat guong cho trang chan (van doc trai -> phai): lat hinh, doi cho 2 khung cung hang"""
    L = [([(1 - x, y) for x, y in (P[1], P[0], P[3], P[2])], k, t) for P, k, t in BO[so]]
    for i, j in {3: [(1, 2)], 4: [(0, 1)], 5: [(0, 1), (3, 4)]}.get(so, []): L[i], L[j] = L[j], L[i]
    return L
_FN = {}
def anh_vao(p):
    if p not in _FN:
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); im.thumbnail((3000, 3000), Image.LANCZOS); c = chu_the.find(p) or {}; z = chu_the.diem_zoom(p) or (.5, .33, "")
        fw = 0
        try:
            import face; x = face.find(p); fw = float(x[2]) if x and len(x) > 2 and x[2] and z[2] == "mat" else 0
        except Exception: pass
        b = c.get("bbox") or [.1, .05, .9, .98]; m = None
        try: nh = im.copy(); nh.thumbnail((1100, 1100)); m = np.clip(cv2.resize(np.asarray(chu_the._mat_na(nh), np.float32), im.size), 0, 1)
        except Exception: pass
        if z[2] == "ct" and m is not None:                            # robot: bo phan manh (sung, an ten, kiem) roi moi tim dau
            m = np.asarray(PO.mat_na(p, im), np.float32) / 255          # robot: mat na nhanh hay bat nham, dung ban chac hon
            ys, xs = np.nonzero(m > .5); b = [float(np.percentile(xs, .5)) / im.width, float(np.percentile(ys, .4)) / im.height, float(np.percentile(xs, 99.5)) / im.width, float(np.percentile(ys, 99.7)) / im.height] if len(xs) > 500 else b
            q = cv2.resize(m, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); k = max(5, int((b[2] - b[0]) * q.shape[1] * .085)); q = cv2.morphologyEx((q > .5).astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))); n, lb, st, _ = cv2.connectedComponentsWithStats(q)
            if n > 1:
                q = lb == 1 + int(np.argmax(st[1:, 4])); ys, xs = np.nonzero(q); y0, y1 = np.percentile(ys, [1, 99]); d = q[int(y0):int(y0 + .13 * (y1 - y0)) + 1]; gx = np.nonzero(q[:, :])[1]; hx = np.nonzero(d)[1]; z = (float(hx.mean() * .5 + np.median(gx) * .5) / q.shape[1], float(y0 + .06 * (y1 - y0)) / q.shape[0], "ct")
        try:                                                          # mat nguoi dung da cham tay o the Dung video
            import json; t = json.load(open(os.path.join(ROOT, "_work", "mat_tay.json"), encoding="utf-8")).get(os.path.relpath(p, ROOT).replace("\\", "/")); z = (t["cx"], t["cy"], "tay") if t else z
        except Exception: pass
        _FN[p] = dict(p=p, im=np.asarray(im), z=z, b=b, fw=fw or max(.10, (b[2] - b[0]) * .22), m=m if m is not None else np.ones(im.size[::-1], np.float32))
    return _FN[p]
def cat(d, kieu, w, h, lan):
    """khung nhin trong anh goc (x0, y0, ti le phong) de lap day o w x h"""
    ih, iw = d["im"].shape[:2]; cx, cy = d["z"][0] * iw, d["z"][1] * ih; x0, y0, x1, y1 = [v * k for v, k in zip(d["b"], (iw, ih, iw, ih))]; f = d["fw"] * iw; tl = w / h
    if kieu == "tran":                                               # khung lon: nen duoc thay nen khong can phu kin; dau nho len khoi khung
        bh, bw = max(y1 - y0, 1), max(x1 - x0, 1); s = 1.10 * h / bh; s = max(s, min(1.45 * h / bh, .52 * w / bw)); s = min(s, max(1.15 * w / bw, .9 * h / bh)); cham = (d["b"][0] < .02, d["b"][2] > .98)
        if y1 > ih * .975: s = max(s, (h * 1.09 + 12) / max(ih - y0, 1))              # anh cat ngang nguoi: mep duoi anh phai nam duoi mep khung
        if any(cham): s = max(s, (w * (1.03 if all(cham) else .80)) / iw)
        a = cx * .35 + (x0 + x1) / 2 * .65 - w / s / 2
        if cham[1]: a = min(a, iw - w / s - 4 / s)
        if cham[0]: a = max(a, 4 / s) if not cham[1] else (iw - w / s) / 2
        return a, y0 + h * .085 / s, s
    if kieu == "toan": ch = max((y1 - y0) * 1.04, (x1 - x0) * 1.04 / tl); tx, ty = (x0 + x1) / 2 * .6 + cx * .4, (y0 + y1) / 2
    elif kieu == "vua": ch = max((y1 - y0) * (.56 if lan == 0 else .42), f * 2.2 / tl); tx, ty = cx, cy + ch * .16
    elif kieu == "can": k = 1.35 if d["z"][2] == "ct" else 1; ch = max(f * 2.5, f * 2.3 / tl) * k; tx, ty = cx, cy + ch * .04
    else: k = 1.7 if d["z"][2] == "ct" else 1; ch = max(f * 3.4 / tl, f * .75) * k; tx, ty = cx, cy
    ch = min(ch, ih, iw / tl); cw = ch * tl; a = np.clip(tx - cw / 2, 0, iw - cw); b = np.clip(ty - ch / 2, 0, ih - ch); return a, b, h / ch
def dot(shape, x0, y0, buoc):
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32); u = (xx + x0 + yy + y0) * .7071 * 2 * np.pi / buoc; v = (xx + x0 - yy - y0) * .7071 * 2 * np.pi / buoc; return (np.cos(u) * np.cos(v) + 1) / 2
def muc(rgb, m, x0, y0, nen=.2):
    """anh -> net muc + tram (1 = giay trang, 0 = muc den)"""
    g = cv2.bilateralFilter(rgb, 7, 38, 5); L = cv2.cvtColor(g, cv2.COLOR_RGB2GRAY).astype(np.float32); s = m > .5; v = L[s] if s.sum() > 500 else L.ravel(); a, b = np.percentile(v, 4), np.percentile(v, 93); L = np.clip((L - a) / max(b - a, 40), 0, 1.15)
    L = L + .55 * (L - cv2.GaussianBlur(L, (0, 0), 26)); T = 1 - (1 - L) * (nen + (1 - nen) * m) if nen < 1 else L
    d = dot(L.shape, x0, y0, 11.5); t = np.clip((T - .20) / .50, 0, 1); giay = np.clip((t - (1 - d) * .92) * 5 + .5, 0, 1); giay = np.where(T > .74, 1, np.where(T < .15, 0, giay)); giay = cv2.GaussianBlur(giay.astype(np.float32), (0, 0), .6)
    e1 = cv2.GaussianBlur(L, (0, 0), 1.5); e2 = cv2.GaussianBlur(L, (0, 0), 3.4); net = np.clip(1 - np.maximum(0, (e2 - e1) - .028) * 17, 0, 1); net = 1 - (1 - net) * np.clip(.07 + m, 0, 1); return np.clip(np.minimum(giay, net), 0, 1)
def tia(w, h, cx, cy, hat, den=False, trong=.42):
    """vach tap trung (集中線)"""
    r = np.random.default_rng(hat); I = Image.new("L", (w, h), 0 if den else 255); d = ImageDraw.Draw(I); R = math.hypot(w, h); n = 230
    for k in range(n):
        g = 2 * math.pi * (k + r.uniform(-.4, .4)) / n; ro = min(w, h) * (trong + r.uniform(0, .30)); dd = r.uniform(.0025, .0105); c = lambda q, rr: (cx + math.cos(q) * rr, cy + math.sin(q) * rr); d.polygon([c(g, ro), c(g - dd, R), c(g + dd, R)], fill=255 if den else 0)
    return np.asarray(I.filter(ImageFilter.GaussianBlur(.7)), np.float32) / 255
def to_mau(rgb, giay, m, kieu, mn):
    G = giay[..., None] * np.array((252, 251, 247), np.float32) + (1 - giay[..., None]) * np.array((16, 15, 18), np.float32)
    if kieu == "mau":
        f = cv2.bilateralFilter(rgb, 9, 45, 7).astype(np.float32); q = np.clip(f * 1.06 + 4, 0, 255); return q * (.30 + .70 * np.minimum(1, giay * .55 + .45))[..., None]
    if kieu == "mot_mau":
        hsv = cv2.cvtColor(cv2.GaussianBlur(rgb, (0, 0), 1.6), cv2.COLOR_RGB2HSV).astype(np.float32); h0 = cv2.cvtColor(np.uint8([[mn]]), cv2.COLOR_RGB2HSV)[0, 0, 0]; dh = np.abs((hsv[..., 0] - h0 + 90) % 180 - 90); k = np.clip((17 - dh) / 5, 0, 1) * np.clip((hsv[..., 1] - 95) / 45, 0, 1) * np.clip((hsv[..., 2] - 45) / 40, 0, 1) * m; k = cv2.GaussianBlur(k, (0, 0), 1.4)[..., None]; q = hsv.copy(); q[..., 1] = np.clip(q[..., 1] * 1.25 + 25, 0, 255); q[..., 2] = np.clip(q[..., 2] * 1.15 + 38, 0, 255); G = G * (1 - k) + cv2.cvtColor(q.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32) * (.45 + .55 * giay[..., None]) * k
    return G
def chu_font(s, co):
    if PO.la_cjk(s): return PO.font("goth", co, s)
    return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", int(co))
def xep_dong(s, co, r):
    f = chu_font(s, co); d, c = [], ""
    for t in s.split():
        q = (c + " " + t).strip()
        if c and f.getlength(q) > r: d.append(c); c = t
        else: c = q
    return d + [c], f
def bong_bong(s, wmax):
    """-> (anh RGBA bong bong, tam, kieu). dang elip / gai / o ke"""
    ke = s.startswith("*"); s = s.lstrip("* ").strip(); het = s.endswith("!") and not ke; t = s if ke else s.upper(); co = 47 if len(t) < 34 else 41; best = None
    for r in range(170, int(wmax * .74), 22):
        ds, f = xep_dong(t, co, r); w = max(f.getlength(x) for x in ds); h = len(ds) * co * 1.24; diem = abs(w / h - (1.9 if ke else 1.45)) + (.6 if len(ds) > 6 else 0) + sum(.25 for x in ds if len(x) < 3)
        if best is None or diem < best[0]: best = (diem, ds, f, w, h)
    _, ds, f, w, h = best; bw, bh = (w + 56, h + 40) if ke else (w * 1.38 + 62, h * 1.42 + 58); D = 46; I = Image.new("RGBA", (int(bw + 2 * D), int(bh + 2 * D)), (0, 0, 0, 0)); d = ImageDraw.Draw(I); cx, cy = I.width / 2, I.height / 2
    if ke: d.rectangle((D, D, D + bw, D + bh), fill=(255, 255, 255, 255), outline=(14, 14, 16, 255), width=6)
    elif het:
        r = np.random.default_rng(len(t)); n = 26; P = []
        for k in range(2 * n): g = math.pi * k / n; q = 1.0 if k % 2 else r.uniform(1.13, 1.27); P.append((cx + math.cos(g) * bw / 2 * q, cy + math.sin(g) * bh / 2 * q))
        d.polygon(P, fill=(255, 255, 255, 255)); d.line(P + P[:2], fill=(14, 14, 16, 255), width=8, joint="curve")
    else: d.ellipse((D, D, D + bw, D + bh), fill=(255, 255, 255, 255), outline=(14, 14, 16, 255), width=6)
    for i, x in enumerate(ds): d.text((cx, cy - h / 2 + (i + .5) * co * 1.24), x, font=f, fill=(12, 12, 14, 255), anchor="mm")
    return I, (bw, bh), "ke" if ke else "gai" if het else "tron"
def tieng_dong(im, s, x, y, co, goc, mau):
    f = PO.font("goth", co, s) if PO.la_cjk(s) else ImageFont.truetype("C:/Windows/Fonts/impact.ttf", int(co)) if not PO.co_dau(s) else ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", int(co)); w = int(sum(f.getlength(c) for c in s) + co); L = Image.new("L", (w, int(co * 1.9)), 0); d = ImageDraw.Draw(L); X = co * .4
    for i, c in enumerate(s): d.text((X, co * (.28 + (.10 if i % 2 else 0))), c, font=f, fill=255, stroke_width=int(co * .035), stroke_fill=255); X += f.getlength(c) * .96
    L = L.transform(L.size, Image.AFFINE, (1, .22, -co * .2, 0, 1, 0), Image.BICUBIC).rotate(goc, expand=True, resample=Image.BICUBIC); v = L.filter(ImageFilter.MaxFilter(2 * int(co * .055) + 1)); vv = v.filter(ImageFilter.MaxFilter(7)); p = (int(x - L.width / 2), int(y - L.height / 2)); im.paste((14, 14, 16), p, vv); im.paste((255, 255, 255), p, v); im.paste(mau, p, L)
def trang(ds, loi, kieu="mot_mau", so=0, tieu_de="", hat=1, lat=False, so_trang=0, chinh=None):
    CH = lambda i: PO.chinh_cua(chinh, "%d.%d" % (so_trang, i))       # nguoi dung keo hinh / doi anh tung khung
    so = so if so in BO else min(max(len(ds), 4), 6) if len(ds) != 3 else 3; bo = guong(so) if lat and so in (3, 4, 5) else BO[so]; T = Image.new("RGB", (W, H), (255, 255, 255)); dinh = 150 if tieu_de else 0; vw, vh = W - 2 * LE, H - 2 * LE - dinh; A = np.asarray(T, np.float32).copy(); lon = next(i for i, b in enumerate(bo) if b[2]); mn = None; O = []; dung = {}
    for i, (P, kc, tr) in enumerate(bo):
        print("TIEN_DO %d/%d" % (i, so + 1), flush=True); c_ = CH(i); f_ = ds[int(c_["a"] if c_["a"] is not None else i) % len(ds)]; d = anh_vao(f_); lan = dung.get(f_, 0); dung[f_] = lan + 1; pg = np.array([(LE + x * vw, LE + dinh + y * vh) for x, y in P], np.float32); x0, y0 = np.floor(pg.min(0)).astype(int); x1, y1 = np.ceil(pg.max(0)).astype(int); w, h = x1 - x0, y1 - y0; a, b, s = cat(d, "tran" if tr else kc, w, h, lan)
        if c_["dx"] or c_["dy"] or c_["z"] != 1:
            ih, iw = d["im"].shape[:2]; s2 = s * c_["z"]; s2 = s2 if tr else max(s2, w / iw, h / ih); a += (w / s - w / s2) / 2 - c_["dx"] * w / s2; b += (h / s - h / s2) / 2 - c_["dy"] * h / s2; s = s2
            if not tr: a, b = float(np.clip(a, 0, max(iw - w / s, 0))), float(np.clip(b, 0, max(ih - h / s, 0)))
        if tr: d["m2"] = np.asarray(PO.mat_na(d["p"], Image.fromarray(d["im"])), np.float32) / 255
        lan_ = 190 if tr else 0; X0, Y0 = max(0, x0 - lan_), max(0, y0 - lan_); X1, Y1 = min(W, x1 + lan_), min(H, y1 + lan_); M = np.float32([[s, 0, x0 - X0 - a * s], [0, s, y0 - Y0 - b * s]]); it = cv2.INTER_AREA if s < .7 else cv2.INTER_CUBIC; sz = (X1 - X0, Y1 - Y0)
        src, ms = d["im"], d.get("m2") if tr else d["m"]
        if s < .6: k = s / .8; src = cv2.resize(src, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); ms = cv2.resize(ms, (src.shape[1], src.shape[0]), interpolation=cv2.INTER_AREA); M[:, :2] /= k
        R = cv2.warpAffine(src, M, sz, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); m = np.clip(cv2.warpAffine(ms, M, sz, flags=cv2.INTER_LINEAR), 0, 1)
        if mn is None or tr: mn = PO.mau_nhan(R, (m * 255).astype(np.uint8)) if tr or mn is None else mn
        O.append(dict(P=pg, R=R, m=m, o=(X0, Y0), tr=tr, mat=(x0 + (d["z"][0] * d["im"].shape[1] - a) * s, y0 + (d["z"][1] * d["im"].shape[0] - b) * s), f=d["fw"] * d["im"].shape[1] * s, box=(x0, y0, x1, y1), kc=kc))
    MK = []
    for i, q in enumerate(O):                                         # ve tung khung
        X0, Y0 = q["o"]; h, w = q["m"].shape; K = np.zeros((h, w), np.uint8); cv2.fillPoly(K, [np.round((q["P"] - (X0, Y0)) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4); g = 11; K = cv2.erode(cv2.copyMakeBorder(K, 1, 1, 1, 1, cv2.BORDER_CONSTANT), np.ones((2 * g + 1, 2 * g + 1), np.uint8))[1:-1, 1:-1]; V = cv2.erode(cv2.copyMakeBorder(K, 1, 1, 1, 1, cv2.BORDER_CONSTANT), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))[1:-1, 1:-1]
        giay = muc(q["R"], q["m"], X0, Y0, 1 if q["tr"] else .2); C = to_mau(q["R"], giay, q["m"], kieu, mn); m = q["m"][..., None]
        if q["tr"]:
            nb = q["R"][(q["m"] < .1) & (K > 0)]; toi = len(nb) > 500 and nb.mean() < 105; t = tia(w, h, q["mat"][0] - X0, q["mat"][1] - Y0, hat, toi)[..., None]; nen = t * 252 + (1 - t) * (15 if not toi else 14)
            if kieu == "mau": nen = nen * .25 + .75 * cv2.GaussianBlur(q["R"], (0, 0), 14).astype(np.float32) if not toi else np.maximum(cv2.GaussianBlur(q["R"], (0, 0), 14) * .8, t * 200)
            mm = cv2.GaussianBlur(np.clip((q["m"] - .35) / .3, 0, 1), (0, 0), .8); vi = cv2.GaussianBlur(cv2.dilate((mm > .5).astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))), (0, 0), 1)[..., None]; C2 = nen * (1 - vi) + 253 * vi; C2 = C2 * (1 - mm[..., None]) + C * mm[..., None]; q["C"], q["mm"], q["vi"] = C, mm, vi; C = C2
        k, v = K[..., None] / 255., V[..., None] / 255.; Z = A[Y0:Y0 + h, X0:X0 + w]; Z[:] = Z * (1 - k) + 14 * k; Z[:] = Z * (1 - v) + C * v; MK.append((K, V))
    q = O[lon]; X0, Y0 = q["o"]; h, w = q["m"].shape; yy = np.arange(h)[:, None] + Y0; xx = np.arange(w)[None] + X0       # mo hinh tran ra ngoai khung: len tren va hai ben, mep duoi giu trong khung
    bx = q["box"]; duoi = cv2.fillPoly(np.zeros((h, w), np.float32), [np.round(np.array([(-9, -9), (w + 9, -9), (w + 9, q["P"][2][1] - Y0 - 27), (-9, q["P"][3][1] - Y0 - 27)])).astype(np.int32)], 1.0); ro = np.clip((yy - (bx[1] - 188)) / 12., 0, 1) * np.clip((xx - 18) / 30., 0, 1) * np.clip((W - 18 - xx) / 30., 0, 1) * duoi
    for p in O:                                                       # khong de tran de len mat o khung khac
        if p is not q: ro = ro * np.clip((np.hypot(xx - p["mat"][0], (yy - p["mat"][1])) - p["f"] * .55) / 6., 0, 1)
    Z = A[Y0:Y0 + h, X0:X0 + w]; vi = q["vi"] * ro[..., None]; Z[:] = Z * (1 - vi) + 253 * vi; mm = (q["mm"] * ro)[..., None]; Z[:] = Z * (1 - mm) + q["C"] * mm
    tr_ = np.zeros((H, W), np.uint8); tr_[Y0:Y0 + h, X0:X0 + w] = np.clip(q["vi"][..., 0] * ro, 0, 1) * 255; trang.khung, trang.tran, trang.lon = [p["P"] for p in O], tr_, lon       # cho truyen_dong.py
    T = Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)); chiem = np.zeros((H, W), np.uint8)
    for i, q in enumerate(O):                                         # chu
        s = loi[i] if i < len(loi) else ""; sfx = re.findall(r"\[([^\]]+)\]", s); s = re.sub(r"\[[^\]]*\]", "", s); X0, Y0 = q["o"]; V = MK[i][1]; tr = np.zeros((H, W), np.uint8); tr[Y0:Y0 + V.shape[0], X0:X0 + V.shape[1]] = V; mh = np.zeros((H, W), np.float32); mh[Y0:Y0 + V.shape[0], X0:X0 + V.shape[1]] = q["m"]; bx = q["box"]; F = np.zeros((H, W), np.float32); cv2.circle(F, (int(q["mat"][0]), int(q["mat"][1])), int(max(q["f"] * .72, 40)), 1, -1)
        gia = cv2.integral(mh * .9 + F * 14 + (tr == 0) * 5. + chiem / 255. * 30); c = [x.strip() for x in s.split(" / ") if x.strip()]
        def tim(w, h, uu):
            best = None
            for y in range(max(20, bx[1] - 26), min(H - 20, bx[3] + 20) - int(h), 24):
                for x in range(max(16, bx[0] - 20), min(W - 16, bx[2] + 20) - int(w), 24):
                    x2, y2 = int(x + w), int(y + h); g = (gia[y2, x2] - gia[y, x2] - gia[y2, x] + gia[y, x]) / (w * h); g += uu(x + w / 2, y + h / 2)
                    if best is None or g < best[0]: best = (g, x, y)
            return best
        tc_ = None
        for k, x in enumerate(c):
            I, (bw, bh), kb = bong_bong(x, bx[2] - bx[0]); D = 46; ngang, doc = max(bx[2] - bx[0], 1), max(bx[3] - bx[1], 1); uu = (lambda u, v: (.35 * (u - bx[0]) / ngang + .6 * (v - bx[1]) / doc) if kb == "ke" else (.55 * abs((v - bx[1]) / doc - (.12 if k == 0 else .8)) + ((.12 if len(c) == 1 else .35) * (u - bx[0]) / ngang if k == 0 else -.12 * (u - bx[0]) / ngang) + (3. if tc_ and v < tc_[1] + bh * .55 and u < tc_[0] else 0) + (3. if tc_ and v < tc_[1] - 30 else 0)))      # bong bong sau phai o ben phai hoac thap hon han
            r = tim(bw * .94, bh * .94, uu)
            if not r: continue
            _, x_, y_ = r; cx, cy = x_ + bw * .47, y_ + bh * .47; tc_ = (cx, cy)
            if kb != "ke":                                            # duoi bong bong huong ve mat
                g = math.atan2(q["mat"][1] - cy, q["mat"][0] - cx); kc = math.hypot(q["mat"][0] - cx, q["mat"][1] - cy); bien = 1 / math.sqrt((math.cos(g) / (bw / 2)) ** 2 + (math.sin(g) / (bh / 2)) ** 2); dai = min(bien + 95, max(bien + 30, kc - q["f"] * .55)); L = Image.new("RGBA", T.size, (0, 0, 0, 0)); e = lambda dg, rr: (cx + math.cos(g + dg) * rr, cy + math.sin(g + dg) * rr); R = [e(-.20, bien * .93), e(.05, dai), e(.20, bien * .93)]; dd = ImageDraw.Draw(L); T.paste(I, (int(cx - I.width / 2), int(cy - I.height / 2)), I); dd.polygon(R, fill=(255, 255, 255, 255)); dd.line(R, fill=(14, 14, 16, 255), width=6, joint="curve"); T.paste(L, (0, 0), L); L = Image.new("L", I.size, 0); ImageDraw.Draw(L).ellipse((D + 7, D + 7, D + bw - 7, D + bh - 7), fill=255); T.paste(I, (int(cx - I.width / 2), int(cy - I.height / 2)), L)
            else: T.paste(I, (int(cx - I.width / 2), int(cy - I.height / 2)), I)
            cv2.rectangle(chiem, (int(cx - bw / 2 - 10), int(cy - bh / 2 - 10)), (int(cx + bw / 2 + 10), int(cy + bh / 2 + 10)), 255, -1); gia = cv2.integral(mh * .9 + F * 14 + (tr == 0) * 5. + chiem / 255. * 30)
        for k, x in enumerate(sfx):
            co = min((bx[2] - bx[0]) * (.62 if q["tr"] else .5) / max(len(x), 1.6), (bx[3] - bx[1]) * .42, 330); r = tim(co * len(x) * 1.0, co * 1.15, lambda u, v: .3 * abs((v - bx[1]) / max(bx[3] - bx[1], 1) - .72))
            if r: tieng_dong(T, x, r[1] + co * len(x) * .5, r[2] + co * .57, co, 9 if k % 2 == 0 else -8, tuple(mn) if kieu != "den_trang" else (14, 14, 16)); cv2.rectangle(chiem, (r[1], r[2]), (int(r[1] + co * len(x)), int(r[2] + co * 1.15)), 255, -1)
    if tieu_de:
        d = ImageDraw.Draw(T); k = "goth" if PO.la_cjk(tieu_de) else "imp"; co = PO.vua(k, tieu_de, vw * .9, 128); PO.chu(T, tieu_de, LE, LE + 52, k, co, (14, 14, 16) if kieu == "den_trang" else mn, .02, "t")
    if so_trang: ImageDraw.Draw(T).text((W / 2, H - 42), str(so_trang), font=ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 40), fill=(20, 20, 24), anchor="mm")
    print("TIEN_DO %d/%d" % (so + 1, so + 1), flush=True); return T
def bia(p, ten, tap, tk=""):
    """bia mau: anh that phu kin trang, mo hinh che len ten truyen"""
    d = anh_vao(p); im = d["im"]; ih, iw = im.shape[:2]; mk = np.asarray(PO.mat_na(p, Image.fromarray(im)), np.float32) / 255; ys, xs = np.nonzero(mk > .5); b = [np.percentile(xs, .5), np.percentile(ys, .3), np.percentile(xs, 99.5), np.percentile(ys, 99.7)] if len(xs) > 500 else [0, 0, iw, ih]; s = max(W / iw, H / ih, 2100 / max(b[3] - b[1], 1)); cx = (b[0] + b[2]) / 2 * .5 + d["z"][0] * iw * .5; x = float(np.clip(W / 2 - cx * s, W - iw * s, 0)); t = ten.upper(); tu = t.split(); ds = [t] if len(t) <= 9 or len(tu) < 2 else min(([" ".join(tu[:i]), " ".join(tu[i:])] for i in range(1, len(tu))), key=lambda q: abs(len(q[0]) - len(q[1]))); k = "goth" if PO.la_cjk(t) else "viet" if PO.co_dau(t) else "imp"; cs = [PO.vua(k, q, W * .92, 430 if len(ds) == 1 else 330) for q in ds]; cao = sum(c * (1.0 if k == "imp" else 1.14) for c in cs); y = float(np.clip(560 - b[1] * s, H - ih * s, 0))
    tr = cv2.GaussianBlur(im[:max(8, ih // 25)], (0, 0), 6).astype(np.float32); muot = tr.std((0, 1)).max() < 16; can = 100 + cao - min(150, cs[-1] * .45) - b[1] * s     # dinh dau chi duoc cham phan duoi cua dong cuoi
    duoi = can > y + 30 and not muot; y = max(y, can) if not duoi else y                          # nen tren tron deu thi keo dai them; nen roi thi dat ten truyen xuong duoi
    M = np.float32([[s, 0, x], [0, s, y]]); I = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); m = np.clip(cv2.warpAffine(mk, M, (W, H)), 0, 1); mn = PO.mau_nhan(I, (m * 255).astype(np.uint8)); yy = np.arange(H, dtype=np.float32)[:, None] / H
    g = np.clip((yy - (.50 if duoi else .72)) / (.34 if duoi else .28), 0, 1) * .9; C = I * (1 - g[..., None]) + np.array((10, 10, 14)) * g[..., None]; T = Image.fromarray(C.astype(np.uint8)); goc = T.copy(); D = ImageDraw.Draw(T); D.rectangle((0, 0, W, 74), fill=mn); D.text((70, 38), "TRUYỆN TRANH MÔ HÌNH", font=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 38), fill=(255, 255, 255), anchor="lm"); D.text((W - 70, 38), "TẬP %d" % tap, font=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 38), fill=(255, 255, 255), anchor="rm")
    Y = H - 210 - cao if duoi else 100
    for q, co in zip(ds, cs):
        f = PO.font(k, co, q); w = f.getlength(q); L = Image.new("L", (W, int(co * 1.5)), 0); ImageDraw.Draw(L).text(((W - w) / 2, co * .10), q, font=f, fill=255); v = L.filter(ImageFilter.MaxFilter(2 * int(co * .035) + 1)).filter(ImageFilter.MaxFilter(9)); T.paste((255, 255, 255), (0, int(Y)), v); T.paste(tuple(mn), (0, int(Y)), L); Y += co * (1.0 if k == "imp" else 1.14)
    che = m * np.clip((np.arange(H, dtype=np.float32)[:, None] - 170) / 60, 0, 1) * (0 if duoi else 1); T.paste(goc, (0, 0), Image.fromarray((cv2.GaussianBlur(np.clip((che - .35) / .3, 0, 1).astype(np.float32), (0, 0), .8) * 255).astype(np.uint8))); D = ImageDraw.Draw(T); D.text((70, H - 96), tk, font=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 48), fill=(255, 255, 255), anchor="lm") if tk else None; D.text((W - 70, H - 96), "Chụp từ mô hình thật", font=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 42), fill=(236, 234, 230), anchor="rm"); return T
def chia_trang(ds, loi):
    """ca tap: loi chia trang bang dong '---'; so dong moi trang = so khung (3-6) -> [(anh, loi) moi trang]"""
    P, c = [], []
    for x in loi + ["---"]:
        if x.startswith("---"): (P.append(c) if c else None); c = []
        else: c.append(x)
    P = [p[:6] + [""] * (3 - len(p)) for p in ([x if any(q for q in x) else [] for x in P]) if p][:12] or [[""] * 4]; ra = []; i = 0
    for k, p in enumerate(P):
        while p and len(p) > 3 and not p[-1]: p = p[:-1]
        n = len(p); q = [ds[(i + j) % len(ds)] for j in range(n)]; i += n; ra.append((q, p))
    return ra
def tap(ds, loi, kieu, ten, tk, so_tap, chinh=None):
    P = chia_trang(ds, loi); ra = [bia(ds[0], ten or "Chuyện trên kệ", so_tap, tk)]
    for k, (q, p) in enumerate(P): print("Trang %d/%d" % (k + 1, len(P)), flush=True); ra.append(trang(q, p, kieu, len(p), "", k + 1, k % 2 == 1, k + 1, chinh))
    return ra
def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); p.add_argument("--loi", default=""); p.add_argument("--kieu", default="mot_mau"); p.add_argument("--tap", type=int, default=0); p.add_argument("--tk", default=""); p.add_argument("--khung", type=int, default=0); p.add_argument("--tieu_de", default=""); p.add_argument("--hat", type=int, default=1); p.add_argument("--chinh", default=""); a = p.parse_args(); loi = [unicodedata.normalize("NFC", x.strip()) for x in open(a.loi, encoding="utf-8-sig").read().split("\n")] if a.loi else []
    if a.tap:
        L = tap(a.anh[:24], loi, a.kieu, unicodedata.normalize("NFC", a.tieu_de.strip()), a.tk and "@" + a.tk.lstrip("@"), a.tap, a.chinh); ten = re.sub(r"[^\w]+", "_", unicodedata.normalize("NFC", a.tieu_de.strip()) or "Chuyện trên kệ").strip("_")[:40]; od = os.path.join(RA, "%s_tap%d" % (ten, a.tap)); n = 2; goc = od
        while os.path.exists(od): od = "%s_%d" % (goc, n); n += 1
        os.makedirs(od); [t.save(os.path.join(od, "bia.jpg" if i == 0 else "trang_%02d.jpg" % i), quality=93, subsampling=0) for i, t in enumerate(L)]; f = os.path.join(RA, os.path.basename(od) + ".pdf"); L[0].save(f, save_all=True, append_images=L[1:], resolution=280, quality=90); w = 420; v = Image.new("RGB", (w * len(L[:6]) + 12 * (len(L[:6]) + 1), int(w * H / W) + 24), (60, 60, 66)); [v.paste(t.resize((w, int(w * H / W)), Image.LANCZOS), (12 + i * (w + 12), 12)) for i, t in enumerate(L[:6])]; v.save(f[:-4] + "_xem.jpg", quality=90); print("Xong:", f); return
    T = trang(a.anh[:6], loi, a.kieu, a.khung, unicodedata.normalize("NFC", a.tieu_de.strip()), a.hat, chinh=a.chinh); os.makedirs(RA, exist_ok=True); goc = os.path.splitext(os.path.basename(a.anh[0]))[0][:40]; n = 1
    while os.path.exists(os.path.join(RA, "%s_manga%d.jpg" % (goc, n))): n += 1
    f = os.path.join(RA, "%s_manga%d.jpg" % (goc, n)); T.save(f, quality=93, subsampling=0); print("Xong:", f)
if __name__ == "__main__": main()
