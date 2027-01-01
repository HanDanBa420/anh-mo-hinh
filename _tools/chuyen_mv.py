# -*- coding: utf-8 -*-
"""10 chuyen canh hoc tu MV do hoa (nuphory - absolute, nguoi dung gui 2026-12-31, duyet cung ngay, bo kieu dia quay). Gan vao transitions.LIB nhom "tay", ten mv_*.
Ham (A, B, p) giong transitions.py. Demo danh so: python chuyen_mv.py <anh..> [--nhac ..] [--tieu_de ..] [--nhat ..] [--khung to.jpg]"""
import sys, numpy as np, cv2
TRANG, XANH = (252, 252, 250), (79, 168, 224)
kep = lambda x: min(1., max(0., x)); seg = lambda p, a, b: kep((p - a) / (b - a))
ra = lambda u: 1 - (1 - u) ** 4; vao = lambda u: u ** 3; io = lambda u: 4 * u ** 3 if u < .5 else 1 - (2 - 2 * u) ** 3 / 2      # ra = nhanh roi cham dan
def tam(A, mau): return np.full_like(A, mau)

def khep_khe(A, B, p, mau=TRANG):
    """anh cu khep vao 1 khe ngang, nen tron, khe mo ra anh moi: mo nua chung, dung 1 nhip, roi mo het"""
    h = A.shape[0]; F = tam(A, mau)
    if p < .42: X, k = A, 1 - ra(seg(p, 0, .42))
    else: X, k = B, .62 * ra(seg(p, .48, .74)) + .38 * io(seg(p, .76, 1))
    r = k * h / 2; a, b = int(round(h / 2 - r)), int(round(h / 2 + r)); F[a:b] = X[a:b]; return F

def _soc(w, h, buoc, nghieng=.16):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); return ((x + y * nghieng) / buoc) % 1, x / w
_nho = {}
def soc_cheo(A, B, p, mau=XANH):
    """soc manh hoi cheo day dan tu trai sang phai thanh nen mau, roi soc mong dan lo anh moi"""
    h, w = A.shape[:2]; buoc = w / 42.
    if (w, h) not in _nho: _nho[(w, h)] = _soc(w, h, buoc)
    s, x = _nho[(w, h)]; X, u = (A, seg(p, 0, .5)) if p < .5 else (B, 1 - seg(p, .54, 1)); x_ = x if p < .5 else 1 - x
    f = np.clip((u * 1.75 - x_) / .75, 0, 1); f = f * f * (3 - 2 * f); m = np.clip((f - s) * buoc + .5, 0, 1); m[f >= 1] = 1; m[f <= 0] = 0; m = m[..., None]
    return (X * (1 - m) + np.array(mau, np.float32) * m).astype(np.uint8)

def tam_doc(A, B, p, mau=TRANG):
    """tam mau tron vot tu duoi len phu kin, dung 1 nhip, roi vot tiep len tren lo anh moi"""
    h = A.shape[0]
    if p < .46: k = int(round(h * (1 - ra(seg(p, .0, .42))))); F = A.copy(); F[k:] = mau
    else: k = int(round(h * (1 - io(seg(p, .46, 1))))); F = B.copy(); F[:k] = mau
    return F

def tam_ngang(A, B, p, mau=XANH):
    """nhu tam_doc nhung quet ngang tu trai sang phai"""
    w = A.shape[1]
    if p < .46: k = int(round(w * ra(seg(p, .0, .42)))); F = A.copy(); F[:, :k] = mau
    else: k = int(round(w * io(seg(p, .46, 1)))); F = B.copy(); F[:, k:] = mau
    return F

def _net(X, cx, cy, z):
    """net muc den tren nen trang, o vuong to, phong vao 1 cho"""
    h, w = X.shape[:2]; cw, ch = w / z, h / z; x, y = int(np.clip(cx * w - cw / 2, 0, w - cw)), int(np.clip(cy * h - ch / 2, 0, h - ch)); g = cv2.cvtColor(X[y:y + int(ch), x:x + int(cw)], cv2.COLOR_RGB2GRAY)
    g = cv2.resize(g, (120, int(120 * h / w)), interpolation=cv2.INTER_AREA); g = cv2.GaussianBlur(g, (0, 0), 1.1); e = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 7); return np.repeat(cv2.resize(e, (w, h), interpolation=cv2.INTER_NEAREST)[..., None], 3, 2)
def net_pixel(A, B, p, mau=None):
    """4 manh net muc o vuong, phong to dan ra, roi hien anh moi"""
    if p >= .92: return B
    i = int(p / .23); X, cx, cy, z = [(A, .5, .28, 2.6), (A, .45, .45, 1.8), (B, .5, .3, 2.2), (B, .5, .45, 1.25)][i]; F = _net(X, cx, cy, z); return np.where(F < 128, np.uint8(18), np.uint8(250))

def truot_guong(A, B, p, mau=None):
    """anh cu nhoe vut di, anh moi roi xuong doi guong, nhanh roi ham rat em"""
    h = A.shape[0]
    if p < .22: u = vao(seg(p, 0, .22)); X, dy, v = A, .55 * h * u, 3 * u
    else: u = seg(p, .22, 1); q = (1 - u) ** 4; X, dy, v = B, -1.25 * h * q, 4 * (1 - u) ** 3
    iy = np.arange(h) - dy; iy = np.abs(iy) % (2 * h); iy = np.where(iy >= h, 2 * h - 1 - iy, iy).astype(int); F = X[np.clip(iy, 0, h - 1)]; k = int(h * .07 * min(v, 3)); return cv2.blur(F, (1, k)) if k > 2 else F

def _nhoe(F, k, ux, uy):
    """nhoe theo huong chay (ux, uy), dai k diem anh"""
    if k <= 2: return F
    if not uy: return cv2.blur(F, (k, 1))
    h, w = F.shape[:2]; z = 4 if k > 36 else 1; n = max(3, k // z) | 1; K = np.zeros((n, n), np.float32); c = n // 2; d = np.hypot(ux, uy); x, y = int(round(c * ux / d)), int(round(c * uy / d))
    cv2.line(K, (c - x, c - y), (c + x, c + y), 1, 1, cv2.LINE_AA); K /= K.sum(); X = cv2.resize(F, (w // z, h // z), interpolation=cv2.INTER_AREA) if z > 1 else F
    X = cv2.filter2D(X, -1, K, borderType=cv2.BORDER_REFLECT); return cv2.resize(X, (w, h), interpolation=cv2.INTER_LINEAR) if z > 1 else X
def _guong(ux, uy):
    """nhu truot_guong nhung chay theo huong (ux, uy): 1 = sang phai / xuong, -1 = sang trai / len"""
    def lat(n, d): i = np.abs(np.arange(n) - d) % (2 * n); return np.clip(np.where(i >= n, 2 * n - 1 - i, i).astype(int), 0, n - 1)
    def f(A, B, p, mau=None):
        h, w = A.shape[:2]
        if p < .22: u = vao(seg(p, 0, .22)); X, q, v = A, .55 * u, 3 * u
        else: u = seg(p, .22, 1); X, q, v = B, -1.25 * (1 - u) ** 4, 4 * (1 - u) ** 3
        F = X
        if uy: F = F[lat(h, q * h * uy * (.6 if ux else 1))]
        if ux: F = F[:, lat(w, q * w * ux)]
        return _nhoe(np.ascontiguousarray(F), int((h if uy else w * 1.3) * .07 * min(v, 3)), ux * w, uy * h * .6)
    return f
# them 2026-12-31, nguoi dung giu ca 4 (demo rieng: --guong)
GUONG = [("Trượt gương sang phải", _guong(1, 0), .8), ("Trượt gương sang trái", _guong(-1, 0), .8), ("Trượt gương chéo xuống", _guong(1, 1), .8), ("Trượt gương chéo lên", _guong(-1, -1), .8)]

KIEU = [("Khép khe rồi mở", khep_khe, 1.25), ("Sọc chéo lan dần", soc_cheo, 1.15), ("Tấm màu vọt lên", tam_doc, .85), ("Tấm màu quét ngang", tam_ngang, .85), ("Nét mực ô vuông", net_pixel, .62), ("Trượt gương, hãm êm", truot_guong, .8)] + GUONG

TEN = {"mv_khep_khe": 0, "mv_soc_cheo": 1, "mv_tam_doc": 2, "mv_tam_ngang": 3, "mv_net_pixel": 4, "mv_truot_guong": 5, "mv_guong_phai": 6, "mv_guong_trai": 7, "mv_guong_cheo_xuong": 8, "mv_guong_cheo_len": 9}      # ten trong LIB -> thu tu trong KIEU
def mau_tu_anh(A, M):
    """(mau theo mo hinh, mau tuong phan). A anh RGB, M mat na mo hinh 0..255. Mo hinh gan nhu khong mau (den trang) -> tong toi / tong sang nguoc voi anh"""
    import colorsys
    k = 220 / max(A.shape[:2]); x = cv2.resize(A, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); w = cv2.resize(M, (x.shape[1], x.shape[0])) > 160
    if w.sum() < 80: w[:] = True
    P = cv2.cvtColor(x, cv2.COLOR_RGB2HSV)[w].astype(np.float32); sang = float(x.mean()) / 255
    for nguong, it in ((90, .03), (45, .10)):               # mau ruc it nhat 3% mo hinh; khong co thi mau nhat it nhat 10%
        h = P[(P[:, 1] > nguong) & (P[:, 2] > 60)]
        if len(h) >= it * len(P): break
    else: return ((38, 40, 48), (250, 250, 248)) if sang > .5 else ((236, 236, 232), (24, 25, 30))
    t = np.bincount((h[:, 0] / 7.5).astype(int) % 24, weights=(h[:, 1] / 255) ** 1.5 * h[:, 2] / 255, minlength=24); t = t + .6 * (np.roll(t, 1) + np.roll(t, -1)); H = int(np.argmax(t))
    g = h[np.abs((h[:, 0] / 7.5 - H - .5 + 12) % 24 - 12) < 1.6]; s, v = np.median(g[:, 1]) / 255, np.median(g[:, 2]) / 255; H = ((H + .5) / 24) % 1
    m = lambda *q: tuple(int(round(c * 255)) for c in colorsys.hsv_to_rgb(*q))
    return m(H, min(max(s, .35), .82), min(max(v, .55), .88)), m((H + .5) % 1, min(max(s, .38), .58), .80 if v < .72 else .52)
_mau = {}
def mau_file(path):
    """nhu mau_tu_anh, tu duong dan anh, dung mat na chung (anh moi: tach khoang 20 giay)"""
    if path not in _mau:
        import mat_na_chu; from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB"); M = mat_na_chu.chung(path, im.size); _mau[path] = mau_tu_anh(np.asarray(im), np.asarray(M))
    return _mau[path]
def to_mau(ten, hex_):
    """ham chuyen canh voi mau tam rieng; hex_ trong = mau goc cua kieu do"""
    fn = KIEU[TEN[ten]][1]; h = str(hex_ or "").lstrip("#")
    if len(h) != 6: return fn
    mau = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)); return lambda A, B, p: fn(A, B, p, mau)

def main():
    global KIEU
    import argparse, video_nho as VN
    from PIL import Image, ImageDraw, ImageFont
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); VN.tham_so(p); p.add_argument("--khung", default=""); p.add_argument("--guong", action="store_true"); a = p.parse_args(); a.dai = 14 if a.guong else 32; KIEU = GUONG if a.guong else KIEU; VN.FPS = 60
    from hoc_mat import can
    L = [can(f) for f in a.anh]; m, st, total, beats, down, T = VN.nhac(a); B = [float(b) for b in beats]; gan = lambda t: min(B, key=lambda b: abs(b - t)); moc = []; t = 2.2
    for _, _, d in KIEU: t = gan(t + d + (.55 if moc else 0)); moc.append(t); t += .75           # moc = luc anh moi hien xong
    f1, f2 = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 58), ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 34)
    def canh(i, t):
        t0 = moc[i - 1] if i else 0; t1 = moc[i] if i < len(moc) else total; u = min(1, max(0, (t - t0 + .6) / (t1 - t0 + 1.2))); return VN.zoom(L[i % len(L)], 1 + .045 * (u if i % 2 == 0 else 1 - u))
    def khung(t):
        i = sum(t >= x for x in moc); so = i - 1
        if i < len(moc) and t >= moc[i] - KIEU[i][2]: so = i; fr = KIEU[i][1](canh(i, t), canh(i + 1, t), (t - moc[i] + KIEU[i][2]) / KIEU[i][2])
        else: fr = canh(i, t)
        if so < 0 or t > moc[-1] + 1.2: return fr
        im = Image.fromarray(fr); d = ImageDraw.Draw(im); ten = KIEU[so][0]; w = d.textlength(ten, font=f2); d.rounded_rectangle((44, 60, 158 + w + 26, 146), 16, fill=(0, 0, 0)); d.text((62, 102), "%02d" % (so + 1), font=f1, fill=(255, 214, 60), anchor="lm"); d.text((152, 102), ten, font=f2, fill=(255, 255, 255), anchor="lm"); return np.asarray(im)
    if a.khung:
        P = [.08, .2, .34, .46, .56, .7, .82, .94]; T_ = Image.new("RGB", (8 * 182, len(KIEU) * 324))
        for j, (n, h, d) in enumerate(KIEU):
            for k, q in enumerate(P): T_.paste(Image.fromarray(khung(moc[j] - d + d * q)).resize((180, 320)), (k * 182, j * 324))
        T_.save(a.khung, quality=88); print([round(x, 2) for x in moc], "beat", round(T, 3)); return
    VN.xuat(a, "chuyen_mv", khung, min(total, moc[-1] + 2.8), m, st, min(1.9, moc[0] - KIEU[0][2] - .05))
if __name__ == "__main__":
    if sys.argv[1:2] == ["mau"]: print("MAU " + " ".join("#%02x%02x%02x" % c for c in mau_file(sys.argv[2])))      # phan mem hien o mau
    else: main()
