# -*- coding: utf-8 -*-
"""7 chuyen canh hoc tu MV do hoa (nuphory - absolute, nguoi dung gui 2026-12-31). DANG CHO CHON, chua gan vao transitions.LIB.
Ham (A, B, p) giong transitions.py. Demo danh so: python chuyen_mv.py <anh..> [--nhac ..] [--tieu_de ..] [--nhat ..] [--khung to.jpg]"""
import sys, numpy as np, cv2
TRANG, XANH, DEN = (252, 252, 250), (79, 168, 224), (8, 8, 10)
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

def dia_quay(A, B, p, mau=TRANG):
    """cup den, dia in anh moi quay va lon dan o giua, tam mau vot qua roi hien anh moi"""
    h, w = A.shape[:2]
    if p >= .74: return tam_doc(A, B, .46 + (p - .74) / .26 * .54, mau)
    F = tam(A, DEN); u = ra(seg(p, .0, .62)); R = w * (.07 + .27 * u); c = min(w, h); D = cv2.resize(B[int(h * .46) - c // 2:][:c], (w, w), interpolation=cv2.INTER_AREA)
    y, x = np.mgrid[0:w, 0:w].astype(np.float32); d = np.hypot(x - w / 2, y - w / 2) / (w / 2); g = np.arctan2(y - w / 2, x - w / 2); D = D.astype(np.float32)
    bong = (np.cos(g * 2 + 1.0) ** 12 * .30 + np.cos(g * 2 - .6) ** 20 * .18)[..., None]; D = D * (1 - bong) + 255 * bong; D[(d > .16) & (d < .185)] = 214; D[d <= .16] = 236; v = ((np.abs(d - .985) < .016) | (np.abs(d - .16) < .007)); D[v] = 250
    a = np.clip((1 - d) * w / 2, 0, 1) * np.clip((d - .06) * w / 2, 0, 1); k = R / (w / 2); M = cv2.getRotationMatrix2D((w / 2, w / 2), 150 * (1 - u), k); M[1, 2] += h / 2 - w / 2
    D = cv2.warpAffine(D, M, (w, h), flags=cv2.INTER_AREA); a = cv2.warpAffine(a, M, (w, h))[..., None]; F = (F * (1 - a) + D * a).astype(np.uint8)
    if p > .64: k = int(round(h * (1 - ra(seg(p, .64, .74))))); F[k:] = mau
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

KIEU = [("Khép khe rồi mở", khep_khe, 1.25), ("Sọc chéo lan dần", soc_cheo, 1.15), ("Tấm màu vọt lên", tam_doc, .85), ("Tấm màu quét ngang", tam_ngang, .85), ("Đĩa quay", dia_quay, 1.55), ("Nét mực ô vuông", net_pixel, .62), ("Trượt gương, hãm êm", truot_guong, .8)]

def main():
    import argparse, video_nho as VN
    from PIL import Image, ImageDraw, ImageFont
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); VN.tham_so(p); p.add_argument("--khung", default=""); a = p.parse_args(); a.dai = 22; VN.FPS = 60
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
        P = [.08, .2, .34, .46, .56, .7, .82, .94]; T_ = Image.new("RGB", (8 * 182, 7 * 324))
        for j, (n, h, d) in enumerate(KIEU):
            for k, q in enumerate(P): T_.paste(Image.fromarray(khung(moc[j] - d + d * q)).resize((180, 320)), (k * 182, j * 324))
        T_.save(a.khung, quality=88); print([round(x, 2) for x in moc], "beat", round(T, 3)); return
    VN.xuat(a, "chuyen_mv", khung, min(total, moc[-1] + 2.8), m, st, min(1.9, moc[0] - KIEU[0][2] - .05))
if __name__ == "__main__": main()
