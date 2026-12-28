# -*- coding: utf-8 -*-
"""Anh sang tao tu anh mo hinh:
  python sang_tao.py the <anh..> [--ten] [--loai "MG 1/100"] [--chi_so "Công 88;Thủ 74;Tốc độ 65;Độ ngầu 99"] [--ky_nang "Tên: mô tả"] [--hang 1..5]
  python sang_tao.py ban_ve <anh..> [--ten] [--loai] [--cao 18] [--chu_thich "a;b;c;d"]
  python sang_tao.py vs <anh trai> <anh phai> [--ten "A;B"]
Ket qua: ket qua/sang tao/."""
import argparse, os, math, time, zlib, unicodedata, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import truyen_tranh as TT, poster as PO
ROOT = TT.ROOT; RA = os.path.join(ROOT, "ket qua", "sang tao"); SEG = "C:/Windows/Fonts/segoeuib.ttf"; SEGR = "C:/Windows/Fonts/segoeui.ttf"; BAHN = "C:/Windows/Fonts/bahnschrift.ttf"
F = lambda p, c: ImageFont.truetype(p, int(c)); N = lambda s: unicodedata.normalize("NFC", s or "").strip()
CHINH = {}                                                           # nguoi dung keo / phong mo hinh: {duong dan hoac ten anh: {dx, dy, z}}
def nap(p):
    d = dict(TT.anh_vao(p)); d["c"] = PO.chinh_cua(CHINH, p); m = np.asarray(PO.mat_na(p, Image.fromarray(d["im"])), np.float32) / 255; ys, xs = np.nonzero(m > .5); ih, iw = m.shape
    if len(xs) < 500: raise SystemExit("LOI: khong tach duoc mo hinh trong anh nay")
    d["m"] = m; d["b"] = [float(np.percentile(xs, .3)), float(np.percentile(ys, .2)), float(np.percentile(xs, 99.7)), float(np.percentile(ys, 99.8))]; d["mat"] = (d["z"][0] * iw, d["z"][1] * ih); return d
def dat(d, w, h, s, x, y, lat=False):
    """dat anh goc vao khung w x h: diem (x, y) cua khung ung voi goc tren trai cua anh, ti le s -> (rgb, mat na)"""
    I, m = d["im"], d["m"]; k = min(1., s / .8); I2 = cv2.resize(I, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else I; m2 = cv2.resize(m, (I2.shape[1], I2.shape[0]), interpolation=cv2.INTER_AREA) if k < 1 else m; M = np.float32([[s / k, 0, x], [0, s / k, y]])
    if lat: M = np.float32([[-s / k, 0, x + I.shape[1] * s], [0, s / k, y]])
    return cv2.warpAffine(I2, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), np.clip(cv2.warpAffine(m2, M, (w, h), flags=cv2.INTER_LINEAR), 0, 1)
def tron(im, I, m): im.paste(Image.fromarray(I), (0, 0), Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)))
def chi_so(s, ten):
    r = np.random.default_rng(zlib.crc32(ten.encode()) or 1); L = []
    for x in [q.strip() for q in s.replace("\n", ";").split(";") if q.strip()] or ["Công", "Thủ", "Tốc độ", "Độ ngầu"]:
        t = x.rsplit(" ", 1); L.append((t[0].rstrip(":"), int(np.clip(int(t[1]), 0, 100))) if len(t) == 2 and t[1].isdigit() else (x, 99 if "ngầu" in x.lower() else int(r.integers(58, 97))))
    return L[:5]
def nhat(ten):
    import title_card as TC; return TC.DICH.get(ten.upper(), "")
# ------------------------------------------------------------------ the bai
def the(p, ten, loai, cs, kn, hang):
    W, H = 1500, 2100; d = nap(p); mn = PO.mau_nhan(d["im"], (d["m"] * 255).astype(np.uint8)); cs = chi_so(cs, ten); t = np.array(mn, np.float32); toi = t * .20 + np.array((10, 10, 14)); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    kim = .5 + .5 * np.sin((xx * .55 + yy) / 150) * np.cos((xx - yy * .4) / 260); nen = (np.array((58, 56, 64)) * (1 - kim[..., None]) + np.array((214, 208, 196)) * kim[..., None]) if hang < 5 else (np.array((112, 74, 22)) * (1 - kim[..., None]) + np.array((255, 226, 148)) * kim[..., None]); C = nen.astype(np.uint8); T = Image.fromarray(C); D = ImageDraw.Draw(T)
    D.rounded_rectangle((34, 34, W - 34, H - 34), 46, fill=tuple(int(v) for v in toi)); D.rounded_rectangle((46, 46, W - 46, H - 46), 38, outline=mn, width=4)
    ax0, ay0, ax1, ay1 = 78, 206, W - 78, 1330; b = d["b"]; iw, ih = d["im"].shape[1], d["im"].shape[0]; aw, ah = ax1 - ax0, ay1 - ay0; bh, bw = b[3] - b[1], b[2] - b[0]; s = max(aw / iw, min(1.55 * ah / bh, 1.02 * aw / bw), 1.02 * ah / max(ih - max(b[1] - 30, 0), 1)); c_ = d["c"]; s = max(s * c_["z"], aw / iw, ah / ih); cx = d["mat"][0] * .45 + (b[0] + b[2]) / 2 * .55; x = float(np.clip(ax0 + aw / 2 - cx * s + c_["dx"] * W, ax1 - iw * s, ax0)); dinh = 1.06 if b[1] < 8 else .93; y = ay0 * dinh - b[1] * s + (0 if b[1] < 8 else 6); y = min(y + c_["dy"] * H, ay0); y = max(y, ay1 - ih * s)
    I, m = dat(d, W, H, s, x, y); K = Image.new("L", (W, H), 0); ImageDraw.Draw(K).rounded_rectangle((ax0, ay0, ax1, ay1), 26, fill=255); T.paste(Image.fromarray(I), (0, 0), K)
    q = np.asarray(T, np.float32).copy(); g = np.clip((yy - (ay1 - 330)) / 330, 0, 1) * (yy < ay1) * (np.asarray(K) / 255.) * .62; q = q * (1 - g[..., None]) + toi * g[..., None]; T = Image.fromarray(q.astype(np.uint8)); D = ImageDraw.Draw(T); D.rounded_rectangle((ax0, ay0, ax1, ay1), 26, outline=(236, 230, 214), width=7)
    lo = np.clip((yy - 58) / 40, 0, 1) * (yy < ay1 - 330) * np.clip((xx - 40) / 14, 0, 1) * np.clip((W - 40 - xx) / 14, 0, 1); co = PO.vua("bahn", ten, W * .60, 104); tran = m * lo; bo = Image.fromarray((np.clip(tran, 0, 1) * 200).astype(np.uint8)).filter(ImageFilter.GaussianBlur(16)); ng = np.asarray(K) < 10; T.paste((0, 0, 0), (0, 0), Image.fromarray((np.asarray(bo) * ng * .6).astype(np.uint8))); tron(T, I, tran); PO.chu(T, ten, 84, 128, "bahn", co, (250, 247, 240), .01, "t", .75); D = ImageDraw.Draw(T); D.text((W - 84, 128), loai, font=F(SEG, 46), fill=tuple(min(255, int(v * .55 + 118)) for v in mn), anchor="rm", stroke_width=5, stroke_fill=tuple(int(v) for v in toi)) if loai else None
    if hang >= 4:                                                      # anh cau vong nhe tren phan nen anh, khong phu len mo hinh
        a = np.asarray(T, np.float32); ph = (xx * .9 + yy * 1.25) / 210; cv = np.stack([.5 + .5 * np.sin(ph + k) for k in (0, 2.1, 4.2)], -1) * 255; k = (.20 if hang == 4 else .30) * (np.asarray(K) / 255.) * (1 - m) * (.35 + .65 * (np.sin(ph * 2.2) > .2)); T = Image.fromarray(np.clip(255 - (255 - a) * (255 - cv * cv2.GaussianBlur(k.astype(np.float32), (0, 0), 7)[..., None]) / 255, 0, 255).astype(np.uint8)); D = ImageDraw.Draw(T)
    for i in range(5):                                                 # sao
        X, Y = ax0 + 62 + i * 70, ay1 - 62; P = [(X + math.sin(k * math.pi / 5) * (31 if k % 2 == 0 else 13), Y - math.cos(k * math.pi / 5) * (31 if k % 2 == 0 else 13)) for k in range(10)]; D.polygon(P, fill=(255, 208, 74) if i < hang else (70, 68, 74), outline=(20, 18, 16))
    j = nhat(ten); PO.chu(T, j, ax1 - 40, ay1 - 66, "minh", min(84, aw * .5 / max(len(j), 1)), (250, 248, 240), 0, "p", .6) if j else None
    y0 = 1382; h1 = 74 if len(cs) <= 4 else 62; f1, f2 = F(SEG, 40), F(BAHN, 50)
    for i, (a, v) in enumerate(cs):
        Y = y0 + i * h1; D.text((92, Y + 24), a, font=f1, fill=(232, 228, 220), anchor="lm"); X0, X1 = 470, W - 250; n = 20; 
        for k in range(n): u = X0 + (X1 - X0) * k / n; D.polygon([(u + 8, Y + 6), (u + (X1 - X0) / n, Y + 6), (u + (X1 - X0) / n - 8, Y + 42), (u, Y + 42)], fill=tuple(min(255, int(c * (.75 + .5 * k / n) + 36)) for c in mn) if (k + .5) / n * 100 <= v else (52, 50, 56))
        D.text((W - 92, Y + 24), str(v), font=f2, fill=(255, 255, 255), anchor="rm")
    y1 = y0 + len(cs) * h1 + 16; D.rounded_rectangle((78, y1, W - 78, H - 128), 20, fill=(240, 235, 222)); a, _, c = kn.partition(":"); a, c = (a.strip(), c.strip()) if c else ("Kỹ năng", kn.strip()); D.text((112, y1 + 46), a.upper(), font=F(SEG, 44), fill=tuple(int(v * .8) for v in mn), anchor="lm"); ds, ff = TT.xep_dong(c, 40, W - 240); ff = F(SEGR, 42)
    for i, x_ in enumerate(ds[:4]): D.text((112, y1 + 104 + i * 54), x_, font=ff, fill=(32, 30, 34), anchor="lm")
    D.text((84, H - 86), "No. %03d" % (zlib.crc32(ten.encode()) % 900 + 1), font=F(BAHN, 34), fill=(170, 166, 160), anchor="lm"); D.text((W - 84, H - 86), "★" * 0 + ["Thường", "Khá hiếm", "Hiếm", "Siêu hiếm", "Huyền thoại"][hang - 1], font=F(SEG, 34), fill=(255, 214, 110) if hang >= 4 else (170, 166, 160), anchor="rm")
    A = Image.new("L", (W * 2, H * 2), 0); ImageDraw.Draw(A).rounded_rectangle((0, 0, W * 2 - 1, H * 2 - 1), 130, fill=255); T.putalpha(A.resize((W, H), Image.LANCZOS)); return T
def kim_loai(W, H, hang):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); k = (.5 + .5 * np.sin((xx * .55 + yy) / 150) * np.cos((xx - yy * .4) / 260))[..., None]; a, b = ((112, 74, 22), (255, 226, 148)) if hang == 5 else ((58, 56, 64), (214, 208, 196)); return Image.fromarray((np.array(a) * (1 - k) + np.array(b) * k).astype(np.uint8))
def bo_goc(T):
    W, H = T.size; A = Image.new("L", (W * 2, H * 2), 0); ImageDraw.Draw(A).rounded_rectangle((0, 0, W * 2 - 1, H * 2 - 1), 130, fill=255); T.putalpha(A.resize((W, H), Image.LANCZOS)); return T
def the_tran(p, ten, loai, cs, kn, hang):
    """kieu tran anh: anh phu ca the, chu nam tren lop toi o day"""
    W, H = 1500, 2100; d = nap(p); mn = PO.mau_nhan(d["im"], (d["m"] * 255).astype(np.uint8)); cs = chi_so(cs, ten); b = d["b"]; iw, ih = d["im"].shape[1], d["im"].shape[0]; bh = b[3] - b[1]; s = max((W - 60) / iw, (H - 60) / ih, min(1500 / bh, 1.25 * (W - 60) / (b[2] - b[0]))); c_ = d["c"]; s = max(s * c_["z"], (W - 60) / iw, (H - 60) / ih); cx = d["mat"][0] * .5 + (b[0] + b[2]) / 2 * .5; x = float(np.clip(W / 2 - cx * s + c_["dx"] * W, W - 30 - iw * s, 30)); y = float(np.clip(250 - b[1] * s + c_["dy"] * H, H - 30 - ih * s, 30)); I, m = dat(d, W, H, s, x, y); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); C = I.astype(np.float32); t = np.array(mn, np.float32) * .16 + np.array((8, 8, 12))
    g = np.clip((yy - 1120) / 520, 0, 1) ** .8 * .94; g = np.maximum(g, np.clip((250 - yy) / 230, 0, 1) * .70 * (1 - .75 * m)); C = C * (1 - g[..., None]) + t * g[..., None]
    if hang >= 4: ph = (xx * .9 + yy * 1.25) / 230; cv = np.stack([.5 + .5 * np.sin(ph + k) for k in (0, 2.1, 4.2)], -1) * 255; k = cv2.GaussianBlur((.26 * (1 - m) * (1 - g) * (.3 + .7 * (np.sin(ph * 2.2) > .2))).astype(np.float32), (0, 0), 7)[..., None]; C = 255 - (255 - C) * (255 - cv * k) / 255
    A = Image.fromarray(np.clip(C, 0, 255).astype(np.uint8)); T = kim_loai(W, H, hang); K = Image.new("L", (W, H), 0); ImageDraw.Draw(K).rounded_rectangle((30, 30, W - 30, H - 30), 48, fill=255); T.paste(A, (0, 0), K); D = ImageDraw.Draw(T); D.rounded_rectangle((44, 44, W - 44, H - 44), 38, outline=(246, 240, 226), width=3); vg = (255, 214, 110) if hang >= 4 else (214, 210, 204)
    D.text((W - 92, 116), loai, font=F(SEG, 44), fill=(245, 240, 230), anchor="rm", stroke_width=4, stroke_fill=(14, 14, 18)) if loai else None
    for i in range(hang): X, Y = 116 + i * 68, 116; D.polygon([(X + math.sin(k * math.pi / 5) * (29 if k % 2 == 0 else 12), Y - math.cos(k * math.pi / 5) * (29 if k % 2 == 0 else 12)) for k in range(10)], fill=(255, 208, 74), outline=(20, 18, 16))
    co = PO.vua("imp", ten, W - 190, 190); j = nhat(ten); PO.chu(T, j, 96, 1356, "minh", 70, (255, 244, 214), .06, "t", 1) if j else None; PO.chu(T, ten, 92, 1500, "imp", co, (255, 255, 255), .01, "t", .6); D = ImageDraw.Draw(T); D.rectangle((94, 1616, 300, 1623), fill=mn); w = (W - 184) / len(cs)
    for i, (a, v) in enumerate(cs): X = 92 + w * i; D.text((X, 1662), a, font=F(SEG, 33), fill=(196, 192, 186), anchor="lm"); D.text((X, 1722), str(v), font=F(BAHN, 78), fill=(255, 255, 255), anchor="lm"); D.rectangle((X, 1774, X + w - 40, 1782), fill=(74, 72, 78)); D.rectangle((X, 1774, X + (w - 40) * v / 100, 1782), fill=tuple(min(255, int(c * .9 + 60)) for c in mn))
    a, _, c = kn.partition(":"); a, c = (a.strip(), c.strip()) if c else ("Kỹ năng", kn.strip()); D.text((92, 1840), a, font=F(SEG, 44), fill=vg, anchor="lm"); ds = TT.xep_dong(c, 38, W - 190)[0]; [D.text((92, 1896 + i * 50), q, font=F(SEGR, 38), fill=(236, 232, 226), anchor="lm") for i, q in enumerate(ds[:3])]; return bo_goc(T)
def mat_sau(hang=5, chu=True):
    W, H = 1500, 2100; T = kim_loai(W, H, hang); D = ImageDraw.Draw(T); D.rounded_rectangle((34, 34, W - 34, H - 34), 46, fill=(22, 24, 38)); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); A = np.asarray(T, np.float32).copy(); r = np.hypot(xx - W / 2, yy - H / 2); g = np.arctan2(yy - H / 2, xx - W / 2); q = (np.sin(g * 24) > 0) * np.clip((r - 330) / 60, 0, 1) * np.clip((1120 - r) / 500, 0, 1); K = Image.new("L", (W, H), 0); ImageDraw.Draw(K).rounded_rectangle((60, 60, W - 60, H - 60), 34, fill=255); k = (cv2.GaussianBlur((q * (np.asarray(K) / 255.)).astype(np.float32), (0, 0), 1) * .5)[..., None]; A = A * (1 - k) + np.array((150, 34, 44)) * k; T = Image.fromarray(A.astype(np.uint8)); D = ImageDraw.Draw(T); vg = (232, 200, 122); D.rounded_rectangle((60, 60, W - 60, H - 60), 34, outline=vg, width=5)
    for R, w in ((372, 6), (340, 3)): D.ellipse((W / 2 - R, H / 2 - R, W / 2 + R, H / 2 + R), fill=(22, 24, 38), outline=vg, width=w)
    if chu: PO.chu(T, "模型", W / 2, H / 2 - 40, "minh", 250, (250, 244, 228)); PO.chu(T, "BỘ SƯU TẬP", W / 2, H / 2 + 150, "viet", 54, vg, .16)
    return bo_goc(T)
def to_in(L):
    """to A4 300 dpi: 9 the 63x88 mm + vach cat, to ke tiep la mat sau (lat theo canh dai)"""
    W, H, w, h, g = 2480, 3508, 744, 1039, 24; x0, y0 = (W - 3 * w - 2 * g) // 2, (H - 3 * h - 2 * g) // 2; ra = []; ms = mat_sau()
    for k in range(0, len(L), 9):
        for sau in (0, 1):
            T = Image.new("RGB", (W, H), "white"); D = ImageDraw.Draw(T)
            for i, c in enumerate(L[k:k + 9]):
                X, Y = x0 + ((2 - i % 3) if sau else i % 3) * (w + g), y0 + i // 3 * (h + g); c = (ms if sau else c).resize((w, h), Image.LANCZOS); T.paste(c, (X, Y), c)
                for a, b, e, f in ((X, Y, -1, -1), (X + w, Y, 1, -1), (X, Y + h, -1, 1), (X + w, Y + h, 1, 1)): D.line((a, b + f * 3, a, b + f * 11), fill=(120, 120, 120), width=2); D.line((a + e * 3, b, a + e * 11, b), fill=(120, 120, 120), width=2)
            ra.append(T)
    return ra
# ------------------------------------------------------------------ ban ve ky thuat
def ban_ve(p, ten, loai, cao, ct):
    W, H = 2000, 2828; d = nap(p); b = d["b"]; bw, bh = b[2] - b[0], b[3] - b[1]; vx0, vy0, vx1, vy1 = 380, 330, 1620, 2130; s = min((vx1 - vx0) / bw, (vy1 - vy0) / bh); x, y = (vx0 + vx1) / 2 - (b[0] + b[2]) / 2 * s, vy1 - b[3] * s; I, m = dat(d, W, H, s, x, y); ban_ve.map = (x / W, y / H, d["im"].shape[1] * s / W, d["im"].shape[0] * s / H); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); nen = np.array((17, 58, 112), np.float32) * (1.12 - .30 * np.hypot((xx - W / 2) / W, (yy - H / 2) / H))[..., None]; r = np.random.default_rng(3); nen *= 1 + cv2.GaussianBlur(r.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 3)[..., None] * .10
    for bu, k in ((40, .055), (200, .13)): l = ((xx % bu < 1.6) | (yy % bu < 1.6)); nen += (np.array((150, 200, 255)) - nen) * (l * k)[..., None]
    g = cv2.cvtColor(cv2.bilateralFilter(I, 7, 32, 5), cv2.COLOR_RGB2GRAY).astype(np.float32); v = g[m > .5]; a_, b_ = np.percentile(v, 3), np.percentile(v, 96); L = np.clip((g - a_) / max(b_ - a_, 30), 0, 1.1); L = L + .5 * (L - cv2.GaussianBlur(L, (0, 0), 24)); e1, e2 = cv2.GaussianBlur(L, (0, 0), 1.2), cv2.GaussianBlur(L, (0, 0), 2.6); net = np.clip(np.abs(e1 - e2) * 13 - .22, 0, 1) * (cv2.erode(m, np.ones((3, 3))) > .5); mm = (m > .5).astype(np.uint8); vi = cv2.GaussianBlur((cv2.dilate(mm, np.ones((5, 5), np.uint8)) - cv2.erode(mm, np.ones((3, 3), np.uint8))).astype(np.float32), (0, 0), .8)
    A = nen * (1 - .42 * m[..., None]) + np.array((60, 118, 190)) * (.55 * np.clip(L, 0, 1) * m)[..., None]; ga = ((xx + yy) % 15 < 1.9) * (np.clip(L, 0, 1) < .30) * m; tr = np.array((226, 240, 255), np.float32); k = np.clip(net * .95 + vi + ga * .33, 0, 1)[..., None]; A = A * (1 - k) + tr * k; T = Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)); D = ImageDraw.Draw(T); mu = (214, 232, 252); mo = (140, 180, 226); f = lambda c, dam=0: F(SEG if dam else SEGR, c)
    def mui(x0, y0, x1, y1): 
        D.line((x0, y0, x1, y1), fill=mu, width=3); a = math.atan2(y1 - y0, x1 - x0)
        for X, Y, q in ((x0, y0, a), (x1, y1, a + math.pi)): D.polygon([(X, Y), (X + 24 * math.cos(q + .22), Y + 24 * math.sin(q + .22)), (X + 24 * math.cos(q - .22), Y + 24 * math.sin(q - .22))], fill=mu)
    X0, Y0, X1, Y1 = x + b[0] * s, y + b[1] * s, x + b[2] * s, y + b[3] * s; D.line((X0 - 10, Y0, 190, Y0), fill=mo, width=2); D.line((X0 - 10, Y1, 190, Y1), fill=mo, width=2); mui(214, Y0, 214, Y1); so = lambda c: ("%.1f" % c).rstrip("0").rstrip(".").replace(".", ",") + " cm"; L_ = Image.new("RGBA", (420, 70), (0, 0, 0, 0)); ImageDraw.Draw(L_).text((210, 35), so(cao), font=f(50, 1), fill=mu + (255,), anchor="mm"); L_ = L_.rotate(90, expand=True); T.paste(L_, (136, int((Y0 + Y1) / 2 - 210)), L_); D.line((X0, Y1 + 12, X0, Y1 + 96), fill=mo, width=2); D.line((X1, Y1 + 12, X1, Y1 + 96), fill=mo, width=2); mui(X0, Y1 + 74, X1, Y1 + 74); D.text(((X0 + X1) / 2, Y1 + 116), so(cao * bw / bh), font=f(44, 1), fill=mu, anchor="mm")
    for i in range(0, 8): D.line((W / 2, 250 + i * 0, W / 2, 250), fill=mo)
    for q in range(int(Y0) - 60, int(Y1) + 40, 46): D.line(((X0 + X1) / 2, q, (X0 + X1) / 2, q + (28 if (q // 46) % 2 else 8)), fill=mo, width=2)
    d["mat"] = (d["mat"][0], d["mat"][1] - (.16 * d["fw"] * d["im"].shape[1] if d["z"][2] == "mat" else 0)); mx, my = x + d["mat"][0] * s, y + d["mat"][1] * s; R0 = max(62, bh * s * .055, d["fw"] * d["im"].shape[1] * s * .72 if d["z"][2] != "ct" else 0); R0 = min(R0, 165); R1 = 250; CX, CY = W - 350, 540; k = R1 / R0; I2, m2 = dat(d, 2 * R1, 2 * R1, s * k, R1 - d["mat"][0] * s * k, R1 - d["mat"][1] * s * k); g2 = cv2.cvtColor(cv2.bilateralFilter(I2, 9, 30, 7), cv2.COLOR_RGB2GRAY).astype(np.float32); v2 = g2[m2 > .5]; a2, b2 = (np.percentile(v2, 4), np.percentile(v2, 90)) if len(v2) > 200 else (a_, b_); L2 = np.clip((g2 - a2) / max(b2 - a2, 30), 0, 1.1); n2 = np.clip(np.abs(cv2.GaussianBlur(L2, (0, 0), 1.8) - cv2.GaussianBlur(L2, (0, 0), 4)) * 13 - .22, 0, 1) * m2; Z = np.array((14, 46, 92)) * np.ones((2 * R1, 2 * R1, 1)) + np.array((78, 128, 190)) * (np.clip(L2, 0, 1) * m2)[..., None]; Z = Z * (1 - n2[..., None]) + tr * n2[..., None]; K = Image.new("L", (2 * R1, 2 * R1), 0); ImageDraw.Draw(K).ellipse((2, 2, 2 * R1 - 3, 2 * R1 - 3), fill=255)
    an = math.atan2(CY - my, CX - mx); D.line((mx + R0 * math.cos(an), my + R0 * math.sin(an), CX - R1 * math.cos(an), CY - R1 * math.sin(an)), fill=mu, width=3); D.ellipse((mx - R0, my - R0, mx + R0, my + R0), outline=mu, width=4); T.paste(Image.fromarray(np.clip(Z, 0, 255).astype(np.uint8)), (CX - R1, CY - R1), K); D.ellipse((CX - R1, CY - R1, CX + R1, CY + R1), outline=mu, width=5); D.text((CX, CY + R1 + 38), "Chi tiết A  ·  phóng %s lần" % ("%.1f" % k).replace(".", ","), font=f(36), fill=mu, anchor="mm")
    ds = [q.strip() for q in ct.replace("\n", ";").split(";") if q.strip()] or ["Thân trên", "Thắt lưng", "Phần chân"]; M8 = m > .5                       # chu thich: diem nam tren mo hinh, chu ben phai
    for i, q in enumerate(ds[:5]):
        ty = Y0 + (Y1 - Y0) * (.40 + .52 * (i + .5) / len(ds[:5])); h = np.nonzero(M8[int(np.clip(ty, 0, H - 1))])[0]; px = float(np.percentile(h, 78)) if len(h) else (X0 + X1) / 2; ly = max(ty - 40, 930 + i * 150); wl = [z for z in TT.xep_dong(q, 40, 300)[0]]; tx = W - 100 - max(F(SEG, 40).getlength(z) for z in wl); D.ellipse((px - 9, ty - 9, px + 9, ty + 9), fill=mu); D.line((px, ty, tx - 60, ly, tx - 16, ly), fill=mu, width=3); [D.text((tx, ly + (j - (len(wl) - 1) / 2) * 50), z, font=F(SEG, 40), fill=mu, anchor="lm") for j, z in enumerate(wl)]
    D.rectangle((60, 60, W - 60, H - 60), outline=mu, width=5); D.rectangle((78, 78, W - 78, H - 78), outline=mo, width=2); co = PO.vua("bahn", ten, W * .56, 120); PO.chu(T, ten, 130, 180, "bahn", co, tr.astype(int), .03, "t"); by = H - 440; D.line((78, by, W - 78, by), fill=mu, width=4); j = nhat(ten); cot = [78, 830, 1330, W - 78]; [D.line((q, by, q, H - 78), fill=mo, width=2) for q in cot[1:3]]; D.line((830, by + 181, W - 78, by + 181), fill=mo, width=2)
    o = lambda X, Y, a, c, z=46: (D.text((X, Y), a, font=f(32), fill=mo, anchor="ls"), D.text((X, Y + 66), c, font=F(SEG, z), fill=mu, anchor="ls")); o(860, by + 60, "Loại", loai or "Mô hình lắp ráp"); o(1360, by + 60, "Chiều cao", so(cao)); o(860, by + 241, "Ngày vẽ", time.strftime("%d/%m/%Y")); o(1360, by + 241, "Bản vẽ số", "%04d" % (zlib.crc32(ten.encode()) % 9000 + 1000)); PO.chu(T, j or ten, 454, by + 160, "minh" if j else "bahn", PO.vua("minh" if j else "bahn", j or ten, 620, 130), mu); D.text((454, by + 285), "Mặt trước, không theo tỉ lệ in", font=f(34), fill=mo, anchor="mm"); return T
# ------------------------------------------------------------------ doi dau
def vs(p1, p2, t1, t2):
    W, H = 1440, 2560; ds = [nap(p1), nap(p2)]; mn = [PO.mau_nhan(d["im"], (d["m"] * 255).astype(np.uint8)) for d in ds]; hs = [cv2.cvtColor(np.uint8([[c]]), cv2.COLOR_RGB2HSV)[0, 0, 0] for c in mn]
    if abs((int(hs[0]) - int(hs[1]) + 90) % 180 - 90) < 22: mn = [(196, 38, 44), (30, 84, 190)]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); C = np.zeros((H, W, 3), np.float32); ph = H * .5 + (W / 2 - xx) * .34; tren = yy < ph; V = []; lop = []
    for i, d in enumerate(ds):
        b = d["b"]; bw, bh = b[2] - b[0], b[3] - b[1]; fx, fy = d["mat"]; s = min(1080 / max((b[3] - b[1]) * .62, 1), 1500 / bw); s = max(s, 1010 / bh) * d["c"]["z"]; cx = W * (.40 if i == 0 else .62); mat_y = 600 if i == 0 else 1690; lat = (fx - (b[0] + b[2]) / 2) * (1 if i == 0 else -1) < -.12 * bw; iw = d["im"].shape[1]; gx = (b[0] + b[2]) / 2 * .5 + fx * .5; gx = iw - gx if lat else gx; x, y = cx - gx * s, max(mat_y - fy * s, (300 if i == 0 else 1210) - b[1] * s); x, y = x + d["c"]["dx"] * W, y + d["c"]["dy"] * H; I, m = dat(d, W, H, s, x, y, lat); lop.append((I, m)); c = np.array(mn[i], np.float32); ty = TT.tia(W, H, cx, mat_y, 5 + i, True, .30); n = c * (.34 + .62 * np.clip(1 - np.hypot((xx - cx) / W, (yy - mat_y) / (H * .52)), 0, 1))[..., None]; n = n + (255 - n) * (ty * .34)[..., None]; q = tren if i == 0 else ~tren; C[q] = n[q]
    T = Image.fromarray(np.clip(C, 0, 255).astype(np.uint8))
    for i, (I, m) in enumerate(lop):                                    # moi ben nam trong nua cua minh; dau ben duoi duoc nho qua vach
        q = np.clip((ph - yy) / 2 + .5, 0, 1) if i == 0 else np.clip((yy - ph + 230) / 2 + .5, 0, 1); a = cv2.GaussianBlur(np.clip((m - .35) / .3, 0, 1), (0, 0), .8); 
        if i == 1: ImageDraw.Draw(T).line([(-20, H * .5 + (W / 2 + 20) * .34), (W + 20, H * .5 - (W / 2 + 20) * .34)], fill=(255, 255, 255), width=20)
        vi = cv2.GaussianBlur(cv2.dilate((a > .5).astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))), (0, 0), 1.2); T.paste((255, 255, 255), (0, 0), Image.fromarray((vi * q * 255).astype(np.uint8))); tron(T, I, a * q)
    A = np.asarray(T, np.float32); g = np.clip(1 - yy / 420, 0, 1) * .62 + np.clip((yy - (H - 520)) / 520, 0, 1) * .72; T = Image.fromarray((A * (1 - g[..., None])).astype(np.uint8)); D = ImageDraw.Draw(T)
    for i, ten in enumerate((t1, t2)):                                  # thanh mau + ten
        Y = 92 if i == 0 else H - 150; X0, X1 = 70, W - 70; w = (X1 - X0) * (.86 if i == 0 else .74); D.polygon([(X0 + 18, Y - 6), (X1 + 8, Y - 6), (X1 - 18, Y + 58), (X0 - 8, Y + 58)], fill=(14, 14, 18)); c = tuple(min(255, int(v * .9 + 50)) for v in mn[i]); u = X0 + 18 if i == 0 else X1 - w; D.polygon([(u + 6, Y + 2), (u + w - 14, Y + 2), (u + w - 34, Y + 50), (u - 14, Y + 50)], fill=c); D.polygon([(u + 6, Y + 2), (u + w - 14, Y + 2), (u + w - 20, Y + 16), (u, Y + 16)], fill=tuple(min(255, v + 60) for v in c)); co = PO.vua("imp", ten, W * .72, 170); PO.chu(T, ten, X0 if i == 0 else X1, 260 if i == 0 else H - 258, "imp", co, (255, 255, 255), .01, "t" if i == 0 else "p", .7); D = ImageDraw.Draw(T)
    L = Image.new("L", (900, 620), 0); ImageDraw.Draw(L).text((450, 300), "VS", font=F("C:/Windows/Fonts/impact.ttf", 430), fill=255, anchor="mm"); L = L.transform(L.size, Image.AFFINE, (1, .24, -74, 0, 1, 0), Image.BICUBIC).rotate(9, resample=Image.BICUBIC); v1 = L.filter(ImageFilter.MaxFilter(27)); v2 = v1.filter(ImageFilter.MaxFilter(13)); o = (W // 2 - 450, H // 2 - 320); T.paste((14, 14, 18), o, v2); T.paste((255, 255, 255), o, v1); gr = np.zeros((620, 900, 3), np.uint8); gr[:] = (np.array((255, 214, 60)) * (1 - np.linspace(0, 1, 620)[:, None, None]) + np.array((224, 38, 32)) * np.linspace(0, 1, 620)[:, None, None]).astype(np.uint8); T.paste(Image.fromarray(gr), o, L); return T
def mot_the(f, i, tens, loai, cs, kn, hang, kieu):
    k = [x for x in N(kn).split("|") if x.strip()] or ["Tỏa sáng: Đứng yên trên kệ cũng khiến người đi ngang phải ngoái nhìn."]
    return (the_tran if kieu == "tran" else the)(f, tens[i % len(tens)], N(loai), N(cs), k[i % len(k)].strip(), min(5, max(1, hang)))
def cac_ten(s): t = N(s).upper() or "GUNPLA"; return [x.strip() for x in t.split(";") if x.strip()] or [t]
def main():
    p = argparse.ArgumentParser(); p.add_argument("viec", choices=["the", "ban_ve", "vs"]); p.add_argument("anh", nargs="+"); p.add_argument("--ten", default=""); p.add_argument("--loai", default=""); p.add_argument("--chi_so", default=""); p.add_argument("--ky_nang", default=""); p.add_argument("--hang", type=int, default=5); p.add_argument("--kieu", default="khung"); p.add_argument("--in_a4", action="store_true"); p.add_argument("--video", action="store_true"); p.add_argument("--vid_en", default=""); p.add_argument("--vid_nhat", default=""); p.add_argument("--nhac", default="ngau_nhien"); p.add_argument("--tk", default=""); p.add_argument("--cao", type=float, default=18); p.add_argument("--chu_thich", default=""); p.add_argument("--chinh", default=""); a = p.parse_args(); CHINH.update(__import__("json").load(open(a.chinh, encoding="utf-8")) if a.chinh else {}); os.makedirs(RA, exist_ok=True); ten = N(a.ten).upper() or "GUNPLA"; tens = [x.strip() for x in ten.split(";") if x.strip()] or [ten]; L = []
    if a.viec == "vs":
        if len(a.anh) < 2: raise SystemExit("LOI: chon 2 anh, moi anh 1 mo hinh")
        t = [x.strip() for x in ten.split(";")] + ["", ""]; L.append((a.anh[0], vs(a.anh[0], a.anh[1], t[0] or "PLAYER 1", t[1] or "PLAYER 2")))
    else:
        for i, f in enumerate(a.anh[:18]): print("TIEN_DO %d/%d" % (i, len(a.anh[:18])), flush=True); ten = tens[i % len(tens)]; L.append((f, mot_the(f, i, tens, a.loai, a.chi_so, a.ky_nang, a.hang, a.kieu) if a.viec == "the" else ban_ve(f, ten, N(a.loai), max(1, a.cao), N(a.chu_thich))))
    fs = []
    for f, T in L:
        goc = os.path.splitext(os.path.basename(f))[0][:40]; e = "png" if T.mode == "RGBA" else "jpg"; n = 1
        while os.path.exists(os.path.join(RA, "%s_%s%d.%s" % (goc, a.viec, n, e))): n += 1
        o = os.path.join(RA, "%s_%s%d.%s" % (goc, a.viec, n, e)); T.save(o, **({} if e == "png" else dict(quality=93, subsampling=0))); fs.append(o); print("Xong:", o, flush=True)
    if a.in_a4 and a.viec == "the": P = to_in([T for _, T in L]); o = os.path.join(RA, "to_in_the_%s.pdf" % time.strftime("%m%d_%H%M%S")); P[0].save(o, save_all=True, append_images=P[1:], resolution=300); P[0].resize((992, 1403), Image.LANCZOS).save(o[:-4] + "_xem.jpg", quality=90); print("Xong:", o, flush=True)
    if a.video and a.viec == "the": import subprocess, sys; sys.exit(subprocess.run([sys.executable, os.path.join(TT.TOOLS, "the_dong.py")] + fs[:9] + ["--tieu_de=" + (a.vid_en or "MY COLLECTION"), "--nhat=" + (a.vid_nhat or ("" if a.vid_en else "模型図鑑")), "--nhac=" + (a.nhac or "ngau_nhien"), "--tk=" + a.tk]).returncode)
if __name__ == "__main__": main()
