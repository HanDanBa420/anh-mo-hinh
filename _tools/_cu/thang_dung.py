"""DUNG THANG ANH (kieu Upright "Vertical" cua Lightroom) + chinh sang nhe - cho anh goc phong, ke tu, ban lam viec.

    python thang_dung.py <anh..> [--muc 1.0] [--khong_sang] [--ra <thu muc>]

1. Do cac duong gan thang dung (canh ke, cot, mep tu, khung tranh) -> tim diem tu cua chung (cac duong dung chum
   lai vi chup ngua / cui may) bang RANSAC.
2. Xoay may ao (dung tieu cu EXIF) cho diem tu ra vo cuc -> duong dung song song, thang dung. Khong anh huong mau.
   --muc 0..1: muc sua (1 = dung han; 0.7 = de lai chut phoi canh cho tu nhien).
3. Cat bo phan trong o mep: hinh chu nhat lon nhat cung ti le anh goc nam tron trong anh. KHONG ve AI.
4. Chinh sang nhe (tat bang --khong_sang): keo vung toi len / vung chay xuong kieu Lightroom (loc giu canh),
   tuong phan cuc bo nhe. Khong doi mau (chi chinh do sang, mau giu theo ti le).
Ket qua: ket qua/chinh anh/<ten>_thang.jpg + <ten>_so_sanh.jpg
"""
import os, sys, argparse
import numpy as np, cv2
from PIL import Image, ImageOps

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)


def tieu_cu(img, W, H):
    try:
        ex = img.getexif().get_ifd(0x8769)
        f35 = ex.get(0xA405)
        if f35:
            return float(f35) / 43.27 * np.hypot(W, H)
    except Exception:
        pass
    return 0.75 * np.hypot(W, H)                                  # ~ 26 mm


def duong_dung(I):
    H, W = I.shape[:2]
    k = 1600 / max(H, W)
    g = cv2.cvtColor(cv2.resize(I, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    L = cv2.createLineSegmentDetector(0).detect(cv2.GaussianBlur(g, (0, 0), 0.8))[0]   # LSD: bat nhieu doan hon Hough
    out = []
    if L is None:
        return np.zeros((0, 4))
    L = L[np.hypot(L[:, 0, 2] - L[:, 0, 0], L[:, 0, 3] - L[:, 0, 1]) > 0.035 * min(g.shape)]
    for x1, y1, x2, y2 in L[:, 0]:
        dx, dy = x2 - x1, y2 - y1
        if abs(dy) > 2.5 * abs(dx):                               # lech thang dung < ~22 do
            out.append((x1 / k, y1 / k, x2 / k, y2 / k))
    return np.array(out, np.float64).reshape(-1, 4)


def diem_tu(D, W, H, log=print):
    """RANSAC diem tu cua cac duong dung. Tra (v homogeneous, ti le duong khop, so duong)."""
    if len(D) < 6:
        return None, 0, len(D)
    p1 = np.c_[D[:, :2], np.ones(len(D))]; p2 = np.c_[D[:, 2:], np.ones(len(D))]
    l = np.cross(p1, p2); l /= np.linalg.norm(l[:, :2], axis=1)[:, None]
    dl = np.hypot(D[:, 2] - D[:, 0], D[:, 3] - D[:, 1])
    mid = (D[:, :2] + D[:, 2:]) / 2
    huong = (D[:, 2:] - D[:, :2]) / dl[:, None]

    def sai(v):                                                   # goc (do) giua duong va huong tu trung diem toi v
        if abs(v[2]) < 1e-9 * np.linalg.norm(v):
            t = np.tile(v[:2], (len(D), 1))
        else:
            t = v[:2] / v[2] - mid
        t = t / (np.linalg.norm(t, axis=1)[:, None] + 1e-9)
        return np.degrees(np.arccos(np.clip(np.abs((t * huong).sum(1)), 0, 1)))

    rng = np.random.default_rng(0)
    best, bv = -1, None
    w = dl / dl.sum()
    for _ in range(600):
        i, j = rng.choice(len(D), 2, replace=False, p=w)
        v = np.cross(l[i], l[j])
        if np.linalg.norm(v) < 1e-12:
            continue
        s = (dl * (sai(v) < 1.0)).sum()
        if s > best:
            best, bv = s, v
    inl = sai(bv) < 1.0
    # tinh lai bang binh phuong nho nhat co trong so tren cac duong khop
    M = (l[inl] * dl[inl, None]).T @ l[inl]
    v = np.linalg.eigh(M)[1][:, 0]
    tl = float(dl[inl].sum() / dl.sum())
    return v, tl, int(inl.sum())


def ma_tran_dung(v, f, W, H, muc=1.0):
    K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1.0]])
    d = np.linalg.inv(K) @ v
    d /= np.linalg.norm(d)
    if d[1] < 0:
        d = -d
    ey = np.array([0, 1.0, 0])
    truc = np.cross(d, ey); s = np.linalg.norm(truc); c = float(d @ ey)
    goc = np.arctan2(s, c) * muc
    if s < 1e-9:
        return np.eye(3), 0.0
    truc /= s
    R = cv2.Rodrigues(truc * goc)[0]
    return K @ R @ np.linalg.inv(K), float(np.degrees(goc))


def cat_trong(valid, r):
    """Hinh chu nhat lon nhat ti le r (w/h) nam tron trong vung valid (tim tam tren luoi, chieu cao nhi phan)."""
    H, W = valid.shape
    ii = cv2.integral(valid.astype(np.uint8))
    def day(x0, y0, w, h):
        x0, y0 = int(x0), int(y0); x1, y1 = x0 + int(w), y0 + int(h)
        if x0 < 0 or y0 < 0 or x1 > W or y1 > H:
            return False
        return ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0] == (x1 - x0) * (y1 - y0)
    ys, xs = np.where(valid)
    cx0, cy0 = xs.mean(), ys.mean()
    tot = (0, None)
    for dx in np.linspace(-0.06, 0.06, 7) * W:
        for dy in np.linspace(-0.06, 0.06, 7) * H:
            cx, cy = cx0 + dx, cy0 + dy
            lo, hi = 0.0, float(min(H, W / r))
            for _ in range(22):
                h = (lo + hi) / 2; w = h * r
                if day(cx - w / 2, cy - h / 2, w, h):
                    lo = h
                else:
                    hi = h
            if lo > tot[0]:
                tot = (lo, (int(cx - lo * r / 2), int(cy - lo / 2), int(lo * r), int(lo)))
    return tot[1]


def chinh_sang(I, keo=0.22):
    """Keo sang/toi nhe theo do sang (loc giu canh), tuong phan cuc bo nhe; mau giu theo ti le."""
    import rua_raw as RR
    x = I.astype(np.float32) / 255
    lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    Y = RR.lum(lin)
    Yp = np.clip(Y, 1e-5, 1) ** (1 / 2.2)                         # do sang cam nhan
    base = RR.guided(Yp, max(Yp.shape) / 60, 0.01)
    det = Yp - base
    # keo toi len, cháy xuong (chi phan nen, chi tiet giu nguyen)
    lift = keo * (1 - base) ** 2.5 * np.clip(base * 6, 0, 1)
    tuck = 0.18 * np.clip((base - 0.72) / 0.28, 0, 1) ** 1.5
    base2 = base + lift - tuck
    # tuong phan cuc bo nhe (ban kinh lon) - bot "phang"
    mid = RR.guided(Yp, max(Yp.shape) / 15, 0.02)
    base2 = base2 + 0.25 * (base - mid)
    Y2 = np.clip(base2 + det * 1.08, 0, 1)
    # diem den/trang nhe
    lo, hi = np.percentile(Y2, 0.2), np.percentile(Y2, 99.8)
    lo = min(lo, 0.06); hi = max(hi, 0.9)
    Y2 = np.clip((Y2 - lo) / (hi - lo), 0, 1)
    g = (np.clip(Y2, 1e-5, 1) ** 2.2) / np.maximum(Y, 1e-5)
    out = np.clip(lin * g[..., None], 0, 1)
    # giu mau khong vuot: kenh nao vuot 1 thi keo ca 3 kenh ve ti le
    mx = out.max(2, keepdims=True); out = out / np.maximum(mx, 1)
    srgb = np.where(out <= 0.0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - 0.055)
    return (np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)


def net_mau(O, net=1.0, mau=1.0):
    """Khu nhieu nhe -> lam net 2 tang co nguong (bo qua dao dong nho = hat) chi tren do sang -> tuoi mau nhe
    (vibrance: tang vung it mau nhieu hon, khong doi tong mau, khong chinh can trang de giu anh den LED)."""
    I = cv2.fastNlMeansDenoisingColored(O, None, 2.5, 2.5, 5, 15).astype(np.float32) / 255
    lab = cv2.cvtColor(I, cv2.COLOR_RGB2LAB)
    L = lab[..., 0] / 100
    def tang(sig, amt, nguong):
        d = L - cv2.GaussianBlur(L, (0, 0), sig)
        m = np.clip((np.abs(d) - nguong) / nguong, 0, 1)       # duoi nguong (hat nhieu) -> khong tang
        return amt * d * m
    L2 = L + net * (tang(1.2, 0.55, 0.008) + tang(4.0, 0.30, 0.01))
    # chong quang sang/toi o canh: khong vuot qua min/max lan can qua 3%
    mx = cv2.dilate(L, np.ones((3, 3), np.uint8)); mn = cv2.erode(L, np.ones((3, 3), np.uint8))
    L2 = np.clip(L2, mn - 0.03, mx + 0.03)
    lab[..., 0] = np.clip(L2, 0, 1) * 100
    a, b = lab[..., 1], lab[..., 2]
    C = np.hypot(a, b)
    k = 1 + mau * 0.22 * np.clip(1 - C / 45, 0, 1)               # vibrance
    lab[..., 1] = a * k; lab[..., 2] = b * k
    out = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def mat_na_vung(H, W, vung):
    """vung: 'tren' | 'duoi' | 'trai' | 'phai' (nua anh, chuyen mem kieu loc chuyen sac) | 'x0,y0,x1,y1' (0..1,
    mep hoa mem) | 'x0,y0,...' 6+ so = da giac. Tra mat na 0..1."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nua = {'tren': 1 - yy / H, 'duoi': yy / H, 'trai': 1 - xx / W, 'phai': xx / W}
    if vung in nua:
        t = np.clip((nua[vung] - 0.35) / 0.4, 0, 1)                # het tac dung o 35%, day du tu 75% ve mep
        return t * t * (3 - 2 * t)
    v = [float(t) for t in vung.split(',')]
    m = np.zeros((H, W), np.uint8)
    if len(v) == 4:
        cv2.rectangle(m, (int(v[0] * W), int(v[1] * H)), (int(v[2] * W), int(v[3] * H)), 255, -1)
    else:
        cv2.fillPoly(m, [np.array([(v[i] * W, v[i + 1] * H) for i in range(0, len(v) - 1, 2)], np.int32)], 255)
    k = 0.06 * max(H, W)
    return np.clip(cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), k / 2), 0, 1)


def sang_vung(O, do_sang=0.0, vungs=()):
    """Tang/giam sang (don vi EV, -0.5 = toi nua stop) ca anh va tung vung, tinh trong anh sang tuyen tinh
    (giu mau, khong bet). vungs: list 'vung:ev'."""
    if not do_sang and not vungs:
        return O
    H, W = O.shape[:2]
    ev = np.full((H, W), do_sang, np.float32)
    for t in vungs:
        vg, e = t.rsplit(':', 1)
        ev += float(e) * mat_na_vung(H, W, vg.strip())
    x = O.astype(np.float32) / 255
    lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4) * (2.0 ** ev)[..., None]
    lin = lin / np.maximum(lin.max(2, keepdims=True), 1)          # kenh nao vuot 1: ha ca 3 kenh, giu mau
    lin = np.clip(lin, 0, 1)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return (np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)


def lam(path, ra, muc=1.0, sang=True, log=print, thang=True, net=0.0, mau=0.0, keo=0.22, do_sang=0.0, vungs=(), duoi='_chinh'):
    im = Image.open(path)
    f0 = tieu_cu(im, *im.size)
    I = np.asarray(ImageOps.exif_transpose(im).convert('RGB'))
    H, W = I.shape[:2]
    ten = os.path.splitext(os.path.basename(path))[0]
    if not thang:                                                 # giu nguyen khung anh goc, chi chinh net/mau/sang
        O = chinh_sang(I, keo) if sang else I
        O = net_mau(O, net, mau)
        O = sang_vung(O, do_sang, vungs)
        os.makedirs(ra, exist_ok=True)
        p = os.path.join(ra, ten + duoi + '.jpg')
        Image.fromarray(O).save(p, quality=95)
        hh = 900
        a = cv2.resize(I, (int(W * hh / H), hh), interpolation=cv2.INTER_AREA)
        b = cv2.resize(O, (int(W * hh / H), hh), interpolation=cv2.INTER_AREA)
        Image.fromarray(np.hstack([a, np.full((hh, 12, 3), 255, np.uint8), b])).save(
            os.path.join(ra, ten + duoi + '_so_sanh.jpg'), quality=88)
        log(f'{ten}: giu khung goc, chinh sang + net + mau -> {p}')
        return p
    D = duong_dung(I)
    v, tl, n = diem_tu(D, W, H)
    if v is None or tl < 0.2 or n < 10:
        log(f'{ten}: it duong thang dung ({n}), khong dung thang'); Hm, goc = np.eye(3), 0.0
    else:
        Hm, goc = ma_tran_dung(v, f0, W, H, muc)
        log(f'{ten}: {n} duong dung khop ({100 * tl:.0f}% do dai), xoay may ao {goc:.1f} do')
        if goc > 8:
            log('  goc lon (>8 do, chup cui/ngua manh) - chi sua 8 do de khong bi keo meo'); Hm, goc = ma_tran_dung(v, f0, W, H, muc * 8 / goc)
    # anh xa vao khung bao cac goc
    c = np.array([[0, 0], [W, 0], [W, H], [0, H]], np.float64)
    cw = cv2.perspectiveTransform(c[None], Hm)[0]
    x0, y0 = cw.min(0); x1, y1 = cw.max(0)
    T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1.0]]) @ Hm
    s = min(1.0, 1.25 * max(W, H) / max(x1 - x0, y1 - y0))
    T = np.diag([s, s, 1.0]) @ T
    Wo, Ho = int((x1 - x0) * s), int((y1 - y0) * s)
    O = cv2.warpPerspective(I, T, (Wo, Ho), flags=cv2.INTER_CUBIC, borderValue=0)
    valid = cv2.warpPerspective(np.full((H, W), 255, np.uint8), T, (Wo, Ho), flags=cv2.INTER_NEAREST) > 0
    valid = cv2.erode(valid.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    k = cat_trong(valid, W / H)
    xk, yk, wk, hk = k
    O = O[yk:yk + hk, xk:xk + wk]
    log(f'  cat con {wk}x{hk} ({100 * wk * hk / (W * H):.0f}% dien tich goc)')
    if sang:
        O = chinh_sang(O)
    os.makedirs(ra, exist_ok=True)
    p = os.path.join(ra, ten + '_thang.jpg')
    Image.fromarray(O).save(p, quality=95, exif=im.getexif().tobytes() if False else b'')
    # so sanh
    hh = 900
    a = cv2.resize(I, (int(W * hh / H), hh), interpolation=cv2.INTER_AREA)
    b = cv2.resize(O, (int(O.shape[1] * hh / O.shape[0]), hh), interpolation=cv2.INTER_AREA)
    for im_ in (a, b):
        for xx in range(0, im_.shape[1], 80):
            cv2.line(im_, (xx, 0), (xx, hh), (0, 255, 0), 1)
    Image.fromarray(np.hstack([a, np.full((hh, 12, 3), 255, np.uint8), b])).save(
        os.path.join(ra, ten + '_so_sanh.jpg'), quality=88)
    return p


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('anh', nargs='+')
    ap.add_argument('--muc', type=float, default=1.0)
    ap.add_argument('--khong_sang', action='store_true')
    ap.add_argument('--khong_thang', action='store_true', help='giu nguyen khung goc (khong dung thang, khong cat)')
    ap.add_argument('--net', type=float, default=1.0, help='muc lam net (0 = tat)')
    ap.add_argument('--mau', type=float, default=1.0, help='muc tuoi mau (0 = tat)')
    ap.add_argument('--keo_toi', type=float, default=0.22, help='muc keo sang vung toi (0 = khong keo)')
    ap.add_argument('--do_sang', type=float, default=0.0, help='tang/giam sang ca anh, don vi EV (vd -0.3)')
    ap.add_argument('--vung_sang', action='append', default=[],
                    help="sang/toi tung vung: 'tren:-0.5' | 'duoi:0.3' | 'trai:..' | 'phai:..' | 'x0,y0,x1,y1:-0.4' (0..1)")
    ap.add_argument('--duoi', default='_chinh', help='duoi ten file ra')
    ap.add_argument('--ra', default=os.path.join(ROOT, 'ket qua', 'chinh anh'))
    g = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    for p in g.anh:
        lam(p, g.ra, g.muc, not g.khong_sang, thang=not g.khong_thang, net=g.net, mau=g.mau,
            keo=g.keo_toi, do_sang=g.do_sang, vungs=g.vung_sang, duoi=g.duoi)
