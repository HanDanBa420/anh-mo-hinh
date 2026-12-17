"""TACH NEN 1 LENH - xuat PNG nen trong suot giu nguyen chat luong anh goc.

    python tach_nen.py <anh.jpg|png|dng> [anh khac ...] [--khong_sua_khe] [--giu_de] [--ra <thu muc>]

Quy trinh (giong bai 无趣. "如何实现原画质抠图": AI chi lay vien, diem anh lay tu anh goc o do phan giai goc):
  1. BiRefNet chay toan anh + tung o 1024 px (mat_na_net.py) -> vien chi tiet toc, ngon tay, nong sung.
  2. Tinh lai alpha o mep theo mau (mat_na_net.tinh_vien).
  2b. Bo de / chan de (MobileSAM, tat bang --giu_de): AI hay tinh de mica / de den la mo hinh.
  3. Tu sua "khe nen" lot giua cac lon toc / khe tay-sung ma AI nhan nham la mo hinh:
     diem gan vien, mau giong nen ngay canh, ben ngoai phong nen mo (it chi tiet) -> cat bo.
  4. Lam gon: vung alpha lung chung xa vien (mo xam lo lung quanh de nhua trong) ve han trong/duc.
  5. Khu vien mau nen o mep (khong con quang sang/toi cua nen cu khi dat len nen moi).
  6. File .dng thi rua bang rua_raw.py truoc.
Ket qua (ket qua/tach nen/):
  <ten>.png           RGBA nen trong suot, do phan giai goc
  <ten>_mat_na.png    mat na trang/den (dung cho spotlight.py, doi_nen.py ...)
  <ten>_xem.jpg       xem nhanh tren nen den / trang / o caro + 3 cho can vien 1:1
"""
import os, sys, time, argparse
import numpy as np, cv2
from PIL import Image, ImageOps

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import mat_na_net as MN


def _lab(I):
    return cv2.cvtColor(I.astype(np.float32), cv2.COLOR_RGB2LAB)


def sua_khe(img, a, xa=110, log=print):
    """Cat khe nen lot vao trong mat na (AI nhan nham la mo hinh).
    Diem bi cat phai: nam gan vien (< xa px), mau gan mau nen lan can hon mau mo hinh lan can,
    it chi tiet (nen thuong mo), va thuoc cum nho nam sat vien."""
    I = np.asarray(img).astype(np.float32) / 255
    H, W = a.shape
    s = 2 if max(H, W) > 2500 else 1                       # tinh o 1/2 cho nhanh, ap lai len anh goc
    Is = cv2.resize(I, (W // s, H // s), interpolation=cv2.INTER_AREA)
    As = cv2.resize(a, (W // s, H // s), interpolation=cv2.INTER_AREA)
    xa_s = xa / s
    inn = (As > 0.5).astype(np.uint8)
    d_in = cv2.distanceTransform(inn, cv2.DIST_L2, 5)
    d_out = cv2.distanceTransform(1 - inn, cv2.DIST_L2, 5)
    bgw = ((As < 0.03) & (d_out < 60 / s)).astype(np.float32)          # vanh nen ngay ngoai vien
    fgw = ((As > 0.97) & (d_in > 6 / s) & (d_in < 70 / s)).astype(np.float32)   # vanh mo hinh ngay trong
    if bgw.sum() < 100 or fgw.sum() < 100:
        return a, 0
    L = _lab(cv2.GaussianBlur(Is, (0, 0), 1.0))
    # mau giong nen hay giong mo hinh: so voi diem mau GAN NHAT (ca mau lan vi tri) trong vanh nen / vanh mo hinh,
    # khong lay trung binh (nen nhieu mang mau khac nhau -> trung binh sai)
    from scipy.spatial import cKDTree
    hs, ws_ = inn.shape
    yy, xx = np.mgrid[0:hs, 0:ws_].astype(np.float32)
    kxy = 0.10 * s                                          # 10 px (anh goc) ~ 1 don vi Lab
    feat = np.dstack([L, xx * kxy, yy * kxy])
    rng = np.random.default_rng(0)
    def mau(wm, n=60000):
        idx = np.flatnonzero(wm.ravel() > 0)
        if len(idx) > n: idx = rng.choice(idx, n, replace=False)
        return cKDTree(feat.reshape(-1, 5)[idx])
    cand = (inn > 0) & (d_in < xa_s)
    q = feat[cand]
    dB = np.full(inn.shape, 99, np.float32); dF = np.full(inn.shape, 99, np.float32)
    dB[cand] = mau(bgw).query(q, k=1, workers=-1)[0]
    # mau "mo hinh" chi lay diem trong vanh KHONG giong nen (neu khong, chinh khe nen lam mau -> khong cat duoc)
    fg_ref = (fgw > 0) & (dB >= 12)
    if fg_ref.sum() < 100:
        return a, 0
    dF[cand] = mau(fg_ref).query(q, k=1, workers=-1)[0]
    # do chi tiet tung cum (nen phia sau thuong mo, it chi tiet)
    g = cv2.cvtColor(Is, cv2.COLOR_RGB2GRAY)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    tex = cv2.GaussianBlur(np.sqrt(gx * gx + gy * gy), (0, 0), 1.0)
    tex_bg = float(np.median(tex[bgw > 0]))
    tex_fg = float(np.median(tex[fg_ref]))
    nghi = cand & (dB < 7) & (dB < 0.5 * dF)
    nghi = cv2.morphologyEx(nghi.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(nghi, 8)
    tong = int(inn.sum()); giu = np.zeros(n, bool); cat = 0
    # 20% day mo hinh (chan, giay, de): khoang nen giua chan va de bi "bao quanh" gia -> khong cat o day (tung cat mat ong chan)
    ys_m = np.where(inn.any(1))[0]
    y_day = ys_m.min() + 0.80 * (ys_m.max() - ys_m.min()) if len(ys_m) else hs
    sat_vien = (d_in < 4 / s + 1)
    for i in range(1, n):
        ar = st[i, cv2.CC_STAT_AREA]
        if ar < 40 / (s * s) or ar > 0.015 * tong:
            continue
        x, y, w, h = st[i, 0], st[i, 1], st[i, 2], st[i, 3]
        sub = lab[y:y + h, x:x + w] == i
        # do sau (diem xa vien nhat) va do chi tiet phan LOI cum (bo 3 px quanh cum: canh toc/vien lam tang chi tiet gia)
        dmax = float(d_in[y:y + h, x:x + w][sub].max()) * s
        core = cv2.erode(sub.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        tex_in = float(np.median(tex[y:y + h, x:x + w][core])) if core.sum() > 8 else 9.0
        Lm = float(np.median(L[y:y + h, x:x + w, 0][sub]))
        nguong = max(2.0 * tex_bg, 0.8 * tex_fg)
        # khe that bi mo hinh bao quanh phan lon; mep ngoai (vd tap dep trang sat nen xam) thi mot ben la nen
        y0_, x0_ = max(y - 2, 0), max(x - 2, 0)
        sub2 = lab[y0_:y + h + 2, x0_:x + w + 2] == i
        vanh = cv2.dilate(sub2.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & ~sub2
        ngoai = float((inn[y0_:y + h + 2, x0_:x + w + 2][vanh] == 0).mean()) if vanh.any() else 1.0
        ok = dmax >= 8 and tex_in <= nguong and Lm >= 22 and ngoai <= 0.25 and (y + h / 2) < y_day
        if os.environ.get('KHE_DEBUG'):
            log(f"    cum ({(x + w // 2) * s},{(y + h // 2) * s}) dt={ar * s * s} sau={dmax:.0f} tex_loi={tex_in:.3f}/{nguong:.3f} "
                f"L={Lm:.0f} ngoai={ngoai:.2f} -> {'CAT' if ok else '-'}")
        if not ok:
            continue                 # mong sat vien (tinh_vien lo) / nhieu chi tiet (la mo hinh) / qua toi (giay den, bong: de nham)
        giu[i] = True; cat += ar
    k = giu[lab].astype(np.float32)
    # mem hoa theo muc giong nen
    p = np.clip((9 - dB) / 4, 0, 1) * k
    p = cv2.GaussianBlur(p, (0, 0), 0.8)
    p = cv2.resize(p, (W, H), interpolation=cv2.INTER_LINEAR)
    out = a * (1 - np.clip(p, 0, 1))
    log(f"  sua khe: cat {giu.sum()} cum, {cat * s * s} px ({100.0 * cat / max(tong, 1):.2f}% mo hinh)")
    return out, int(giu.sum())


def lam_gon(a, rong=None):
    """Vung alpha lung chung (mo xam lo lung: de nhua trong, bong tren san) nam xa duong vien -> ve han 0 hoac 1.
    Chi giu alpha mem trong dai hep sat vien (ngon toc, mep mo) rong ~`rong` px."""
    H, W = a.shape
    rong = rong or max(4.0, 6.0 * max(H, W) / 4096)
    hard = (a > 0.5).astype(np.uint8)
    d = np.where(hard > 0, cv2.distanceTransform(hard, cv2.DIST_L2, 5), cv2.distanceTransform(1 - hard, cv2.DIST_L2, 5))
    k = np.clip((d - rong) / rong, 0, 1)
    return a + k * (hard.astype(np.float32) - a)


def khu_vien_mau(I, A):
    """Mau mep: F = B + (I - B) / a, B = mau nen lan can -> bo anh mau nen cu dinh o mep."""
    H, W = A.shape
    sc = 4
    w = (A < 0.05).astype(np.float32)
    Is = cv2.resize(I, (W // sc, H // sc), interpolation=cv2.INTER_AREA)
    ws = cv2.resize(w, (W // sc, H // sc), interpolation=cv2.INTER_AREA)
    Bs = MN._fill(Is, ws, sigmas=(3, 8, 20, 50))
    B = cv2.resize(Bs, (W, H), interpolation=cv2.INTER_LINEAR)
    Ae = np.maximum(A, 0.5)[..., None]
    F = np.clip(B + (I - B) / Ae, 0, 1)
    edge = ((A > 0.01) & (A < 0.97))[..., None]
    return np.where(edge, F, I)


def xem(I, A, ten):
    H, W = A.shape
    h = 900; w = int(W * h / H)
    Is = cv2.resize(I, (w, h), interpolation=cv2.INTER_AREA); As = cv2.resize(A, (w, h), interpolation=cv2.INTER_AREA)[..., None]
    yy, xx = np.mgrid[0:h, 0:w]
    caro = np.where(((yy // 16 + xx // 16) % 2)[..., None] > 0, 0.80, 0.62).astype(np.float32) * np.ones(3, np.float32)
    nen = [np.zeros(3, np.float32), np.ones(3, np.float32), caro]
    pan = [Is * As + n * (1 - As) for n in nen]
    top = np.hstack([pan[0], np.ones((h, 8, 3)), pan[1], np.ones((h, 8, 3)), pan[2]])
    # 3 cho can: diem vien co alpha trung gian nhieu nhat (toc/ngon tay)
    mid = ((A > 0.08) & (A < 0.92)).astype(np.float32)
    dens = cv2.boxFilter(mid, -1, (301, 301))
    crops = []
    for _ in range(3):
        y, x = np.unravel_index(np.argmax(dens), dens.shape)
        x0 = int(np.clip(x - 150, 0, W - 300)); y0 = int(np.clip(y - 150, 0, H - 300))
        c = I[y0:y0 + 300, x0:x0 + 300] * A[y0:y0 + 300, x0:x0 + 300, None] + 0.12 * (1 - A[y0:y0 + 300, x0:x0 + 300, None])
        c2 = I[y0:y0 + 300, x0:x0 + 300] * A[y0:y0 + 300, x0:x0 + 300, None] + 0.95 * (1 - A[y0:y0 + 300, x0:x0 + 300, None])
        crops.append(np.vstack([c, c2]))
        dens[max(0, y - 300):y + 300, max(0, x - 300):x + 300] = 0
    bot = np.hstack([np.pad(c, ((0, 0), (0, 8), (0, 0)), constant_values=1) for c in crops])
    bot = cv2.resize(bot, (top.shape[1], int(bot.shape[0] * top.shape[1] / bot.shape[1])), interpolation=cv2.INTER_NEAREST)
    v = np.vstack([top, np.ones((8, top.shape[1], 3)), bot])
    cv2.imwrite(ten, cv2.cvtColor((np.clip(v, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])


def bo_de(img, a, log=print):
    """Bo de / chan de (mica trong, de den...) ma AI tinh la mo hinh: MobileSAM cham "giu" vao diem thap nhat
    cua mat na (thuong la de), "bo" vao than phia tren -> khoanh ra tam de, giay/chan la vat khac nen khong bi lay.
    Chi xoa khi vung khoanh giong de: nam o day, rong, it mau, khong an len than. Khong co de -> giu nguyen."""
    import sam
    I = np.asarray(img)
    A = a > 0.5
    ys, xs = np.where(A)
    if len(ys) == 0:
        return a
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max(); h = y1 - y0
    cy0 = int(y0 + 0.6 * h); cy1 = min(I.shape[0], y1 + 60)
    cx0 = max(0, x0 - 100); cx1 = min(I.shape[1], x1 + 100)
    crop = I[cy0:cy1, cx0:cx1]; Ac = A[cy0:cy1, cx0:cx1]
    yb = (y1 - cy0) - int(0.02 * h); row = np.where(Ac[yb])[0]
    yt = int(0.05 * Ac.shape[0]); row_t = np.where(Ac[yt])[0]
    if len(row) == 0 or len(row_t) == 0:
        return a
    pb = (int(np.median(row)), yb); pt = (int(np.median(row_t)), yt)
    S = sam.Anh(crop)
    tot = None
    for m, diem in S.khoanh([pb, pt], [1, 0]):
        B = m & Ac
        if B.sum() < 0.002 * A.sum():
            continue
        by = np.where(B.any(1))[0]; bx = np.where(B.any(0))[0]
        rong = (bx.max() - bx.min()) / max(1, (x1 - x0))
        tren = (by.min() + cy0 - y0) / h                         # mep tren vung khoanh, tinh theo chieu cao mo hinh
        lab = cv2.cvtColor(crop, cv2.COLOR_RGB2LAB).astype(np.float32)
        C = float(np.median(np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)[B]))
        ok = diem > 0.8 and tren > 0.7 and rong > 0.25 and C < 12
        log(f"  de? tin={diem:.2f} tu {tren:.2f} chieu cao, rong {rong:.2f}, mau {C:.1f} -> {'BO' if ok else '-'}")
        if ok and (tot is None or diem > tot[1]):
            tot = (B, diem)
    if tot is None:
        return a
    Bc = tot[0]
    # bao ve chan / giay dung tren de: SAM hay nuot than giay vao tam de. Moi ong chan con lai (manh mo hinh thap
    # hon mep tren de) -> BiRefNet nhin rieng 1 khung quanh dau duoi ong chan: chi thay giay, khong lay de.
    by0 = np.where(Bc.any(1))[0].min()
    con = (Ac & ~Bc).astype(np.uint8); con[:by0, :] = 0
    con = cv2.morphologyEx(con, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))      # bo vien mong le te quanh de
    n, lab_, st, cen = cv2.connectedComponentsWithStats(con)
    giu = np.zeros(A.shape, bool)
    o = int(0.23 * max(I.shape[:2]) / 4096 * 3072)                              # ~700 px o anh 3072x4096
    ss = None
    for i in range(1, n):
        if st[i, 4] < 0.0005 * A.sum():
            continue
        yy, xx = np.where(lab_ == i)
        yl = int(yy.max()); xl = int(np.median(xx[yy > yl - 30]))
        gx, gy = xl + cx0, yl + cy0
        tx = int(np.clip(gx - o / 2, 0, I.shape[1] - o)); ty = int(np.clip(gy - 0.65 * o, 0, I.shape[0] - o))   # khung lech len: thay giay nhieu, de it
        if ss is None:
            from rembg import new_session
            ss = new_session("birefnet-general")
        m = MN._remove(img.crop((tx, ty, tx + o, ty + o)), ss) > 0.5
        M = np.zeros(A.shape, bool); M[ty:ty + o, tx:tx + o] = m
        M &= A
        # chi lay manh dinh voi ong chan nay (bo phan khac trong khung)
        nn, ll, _, _ = cv2.connectedComponentsWithStats(M.astype(np.uint8))
        if nn > 1:
            k = ll[gy, gx] if M[gy, gx] else np.bincount(ll[M].ravel()).argmax()
            M = ll == k
        log(f"    giay tai ({gx},{gy}): {int(M.sum())} px")
        giu |= M
    B = np.zeros(A.shape, bool); B[cy0:cy1, cx0:cx1] = Bc
    if giu.any():
        log(f"  giu lai giay tren de: {int((giu & B).sum())} px")
        B &= ~cv2.dilate(giu.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    B = cv2.morphologyEx(B.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    a = a * (1 - cv2.GaussianBlur(B.astype(np.float32), (0, 0), 1.0))
    # bo manh vun con sot lai cua de
    n, lab_, st, _ = cv2.connectedComponentsWithStats((a > 0.5).astype(np.uint8))
    if n > 2:
        keep = np.r_[False, st[1:, 4] > st[1:, 4].max() * 0.01]
        a = a * cv2.dilate(keep[lab_].astype(np.uint8), np.ones((5, 5), np.uint8))
    log(f"  bo de: {int(B.sum())} px")
    return a


def tach(path, ra, sua=True, log=print, giu_de=False):
    t = time.time()
    ten = os.path.splitext(os.path.basename(path))[0]
    if path.lower().endswith('.dng'):
        import rua_raw
        path = rua_raw.rua(path, os.path.join(ROOT, 'ket qua', 'raw'))
    img = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    luu = os.path.join(ROOT, '_work', 'tach_nen', ten)
    os.makedirs(luu, exist_ok=True)
    log(f"{ten}: {img.size[0]}x{img.size[1]}")
    a = MN.mat_na(img, luu=luu, log=lambda m: log('  ' + m))
    if not giu_de:
        a = bo_de(img, a, log=log)
    if sua:
        a, _ = sua_khe(img, a, log=log)
    a = lam_gon(a)                                                     # het mang mo xam lo lung
    a = np.clip(cv2.GaussianBlur(a, (0, 0), 0.6), 0, 1)               # mep min, het rang cua
    I = np.asarray(img).astype(np.float32) / 255
    F = khu_vien_mau(I, a)
    os.makedirs(ra, exist_ok=True)
    rgba = np.dstack([(F * 255 + 0.5).astype(np.uint8), (a * 255 + 0.5).astype(np.uint8)])
    Image.fromarray(rgba, 'RGBA').save(os.path.join(ra, ten + '.png'), optimize=False, compress_level=4)
    cv2.imwrite(os.path.join(ra, ten + '_mat_na.png'), (a * 255 + 0.5).astype(np.uint8))
    xem(F, a, os.path.join(ra, ten + '_xem.jpg'))
    log(f"  xong {time.time() - t:.0f} giay -> {os.path.join(ra, ten + '.png')}")
    return a


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('anh', nargs='+')
    ap.add_argument('--khong_sua_khe', action='store_true')
    ap.add_argument('--giu_de', action='store_true')
    ap.add_argument('--ra', default=os.path.join(ROOT, 'ket qua', 'tach nen'))
    g = ap.parse_args()
    for p in g.anh:
        tach(p, g.ra, sua=not g.khong_sua_khe, giu_de=g.giu_de)
