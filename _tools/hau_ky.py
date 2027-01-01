"""HAU KY KIEU POSTER (hoc tu cac bai 闲的发慌omo / 飞来骨炖汤 trong huong dan/3 chinh anh - hau ky).
Chi chay khi nguoi dung yeu cau. Toa do --vung la ti le 0..1: x0,y0,x1,y1 (goc tren-trai -> duoi-phai).

  python hau_ky.py phat_sang <anh> --vung x0,y0,x1,y1 [--vung ...] [--mau #33ff99] [--manh 1] [--ban_kinh 1]
      Mat / den cam bien phat sang (bai "三分钟学会高达发光效果"): chon phan sang co mau trong vung
      (nhu keo Levels de tach mat), to mau, che do Linear Dodge (cong sang), 4 lop mo Gauss giam dan
      (R, R/2, R/4, <=3 px). Khong co --mau thi lay mau cua chinh mat, day len rat tuoi.
      Vung co nhieu mau (mat toi lan trong vien do): them --mau_mat #b07030 = mau hien tai cua mat de chon dung.
  python hau_ky.py keo_vet <anh> [--goc 0] [--dai 0.08] [--mot_phia] [--mat_na m.png]
      Vet chuyen dong ngang ("5秒用手机给模型做横向拖影"): anh goc bi mo chuyen dong theo huong --goc,
      dat mo hinh (tach nen) net len tren -> mo hinh dung yen, vet keo ra 2 ben (hoac 1 phia).
  python hau_ky.py chan_de <anh> --vung x0,y0,x1,y1 [--vung x1,y1,x2,y2,x3,y3..] [--rong 0.02] [--toi] [--mat_na m.png]
      Xoa chan de / thanh do ("两分钟让你消除你的模型支架"): trong vung chon, phan mo hinh to khoi duoc giu,
      phan manh (thanh do, nho hon --rong x chieu ngang anh) va nen bi xoa roi AI (LaMa) ve lai nen.
      --vung 6+ so = da giac (bam theo thanh do cheo). --toi: de nhua den/xam to ban (de chu A): xoa ca phan
      toi + khong mau trong vung, giu phan sang / co mau cua mo hinh -> khoanh vung sat de, tranh khung den cua mo hinh.
      --xoa_them <vung>: xoa het trong vung (bong phan chieu cua de tren mat mica bong), khong bao ve gi.
Mat na mo hinh: lay ket qua/tach nen/<ten>_mat_na.png neu da tach (tach_nen.py), khong thi tu tach.
Ket qua: ket qua/hau ky/<ten>_<lenh>.jpg + _so_sanh.jpg
"""
import os, sys, json, argparse
import numpy as np, cv2
from PIL import Image, ImageOps

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
RA = os.path.join(ROOT, 'ket qua', 'hau ky')


def doc(p):
    return np.asarray(ImageOps.exif_transpose(Image.open(p)).convert('RGB')).astype(np.float32) / 255


def ghi(x, p):
    Image.fromarray((np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)).save(p, quality=95, subsampling=0)


def vung_px(v, H, W):
    x0, y0, x1, y1 = [float(t) for t in v.split(',')]
    return int(x0 * W), int(y0 * H), int(np.ceil(x1 * W)), int(np.ceil(y1 * H))


def mat_na(anh, I, chi_dinh=None):
    ten = os.path.splitext(os.path.basename(anh))[0]
    for p in [chi_dinh, os.path.join(ROOT, 'ket qua', 'tach nen', ten + '_mat_na.png')]:
        if p and os.path.exists(p) and (p == chi_dinh or os.path.getmtime(p) >= os.path.getmtime(anh)):      # anh bi thay (cung ten) thi khong dung mat na cu
            m = cv2.imdecode(np.fromfile(p, np.uint8), 0).astype(np.float32) / 255
            return cv2.resize(m, (I.shape[1], I.shape[0]))
    if anh.lower().endswith(".dng"):
        import tach_nen
        return tach_nen.tach(anh, os.path.join(ROOT, 'ket qua', 'tach nen'))
    import mat_na_chu
    return np.asarray(mat_na_chu.chung(anh, (I.shape[1], I.shape[0])), np.float32) / 255
def so_sanh(a, b, p, them=None):
    H, W = a.shape[:2]; h = 1000; w = int(W * h / H)
    ims = [a, b] + ([them] if them is not None else [])
    v = np.hstack([np.pad(cv2.resize(x, (w, h), interpolation=cv2.INTER_AREA), ((0, 0), (0, 8), (0, 0)), constant_values=1) for x in ims])
    ghi(v, p)


# ------------------------------------------------------------------ phat sang
def chon_phan_sang(I, x0, y0, x1, y1, mau_mat=None):
    """Trong vung: phan vua sang vua co mau (mat, den cam bien) - tuong duong keo Levels roi khoanh."""
    c = I[y0:y1, x0:x1]
    hsv = cv2.cvtColor(c, cv2.COLOR_RGB2HSV)
    S, V = hsv[..., 1], hsv[..., 2]
    # phan co mau (bo giap trang/xam), lay nua sang hon -> mat/den (ke ca mat bi toi nhu bai huong dan)
    co_mau = (S > 0.30) & (V > 0.08)
    if co_mau.sum() < 6:
        co_mau = S > 0.15
    if not co_mau.any():
        return np.zeros(I.shape[:2], np.float32), hsv
    # mau cua phan sang nhat (mat), roi chi giu diem cung mau (+-28 do) va sang tu muc 60% tro len
    Hh = hsv[..., 0]
    if mau_mat:                                                     # nguoi dung noi mat mau gi (vd mat bi toi mau cam nau)
        h_ = mau_mat.lstrip('#'); rgb = np.array([[[int(h_[k:k + 2], 16) / 255 for k in (0, 2, 4)]]], np.float32)
        h0 = float(cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[0, 0, 0])
    else:
        top = co_mau & (V >= np.percentile(V[co_mau], 90))
        h0 = np.angle(np.mean(np.exp(1j * np.radians(Hh[top]))), deg=True) % 360
    dh = np.abs((Hh - h0 + 180) % 360 - 180)
    cung = co_mau & (dh < 28)
    t = np.percentile(V[cung], 40) if cung.sum() > 10 else 0
    m = (cung & (V >= t)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    keep = np.zeros(n, bool); keep[1:] = st[1:, 4] >= max(6, 0.03 * st[1:, 4].max(initial=0))
    m = keep[lab].astype(np.float32)
    m = cv2.GaussianBlur(m, (0, 0), 0.7)
    full = np.zeros(I.shape[:2], np.float32); full[y0:y1, x0:x1] = m
    return full, hsv


def vung_chon(v, H, W):
    """1 vung nguoi dung chon -> (khung diem anh, mat na trong khung). v: chuoi x0,y0,x1,y1 (cu) hoac dict {"k": "vuong|tron|co|da", "a": [x0,y0,x1,y1], "v": [da giac..]}"""
    if isinstance(v, str): v = {"k": "vuong", "a": [float(t) for t in v.split(",")]}
    if v["k"] == "da":
        P = [np.array(q, np.float64).reshape(-1, 2) * [W, H] for q in v["v"] if len(q) > 2]; T = np.vstack(P); x0, y0, x1, y1 = T[:, 0].min(), T[:, 1].min(), T[:, 0].max(), T[:, 1].max()
    else: x0, y0, x1, y1 = np.array(v["a"], np.float64) * [W, H, W, H]
    x0, y0, x1, y1 = max(int(x0), 0), max(int(y0), 0), min(int(np.ceil(x1)) + 1, W), min(int(np.ceil(y1)) + 1, H)
    if x1 - x0 < 2 or y1 - y0 < 2: return None
    m = np.zeros((y1 - y0, x1 - x0), np.uint8); h, w = m.shape
    if v["k"] == "da": cv2.fillPoly(m, [np.round((q - [x0, y0]) * 8).astype(np.int32) for q in P], 1, cv2.LINE_8, 3)
    elif v["k"] == "tron": cv2.ellipse(m, (int((w - 1) * 4), int((h - 1) * 4)), (int(w * 4), int(h * 4)), 0, 0, 360, 1, -1, cv2.LINE_8, 3)
    else: m[:] = 1
    return (x0, y0, x1, y1), m


def phat_sang(I, vungs, mau=None, manh=1.0, ban_kinh=1.0, mau_mat=None, tl=1.0):
    """tl: ti le anh dang ve / anh goc (ban xem truoc nho thi quang sang nho theo)"""
    H, W = I.shape[:2]
    out = I.copy(); sel_all = np.zeros((H, W), np.float32)
    for v in vungs:
        z = vung_chon(v, H, W)
        if z is None: continue
        (x0, y0, x1, y1), hinh = z; c = I[y0:y1, x0:x1]; ca = isinstance(v, dict) and bool(v.get("ca"))
        if not ca:
            m, hsv = chon_phan_sang(c * hinh[..., None], 0, 0, x1 - x0, y1 - y0, mau_mat); m = m * hinh
            if m.sum() < 3 * tl * tl:
                if isinstance(v, str): print('  vung', v, ': khong thay phan sang co mau'); continue
                ca = True; print('  Vùng này không có chỗ nào đang sáng, máy cho sáng cả vùng.')
        if ca:                                                       # sang ca vung: phan toi trong vung sang it hon chut cho con thay khoi
            if isinstance(v, dict) and v["k"] in ("vuong", "co") and not v.get("ca"): hinh = vung_chon({**v, "k": "tron"}, H, W)[1]; hinh = hinh[:y1 - y0, :x1 - x0]
            V = c.max(2); m = hinh.astype(np.float32); t = np.percentile(V[m > 0], 90) if (m > 0).any() else 1; hsv = cv2.cvtColor(c, cv2.COLOR_RGB2HSV); m = cv2.GaussianBlur(m, (0, 0), max(.7, .02 * np.sqrt(m.sum()))) * (.45 + .55 * np.clip(V / max(t, .05), 0, 1))
        if mau:
            h_ = mau.lstrip('#'); col = np.array([int(h_[k:k + 2], 16) for k in (0, 2, 4)], np.float32) / 255
        else:
            sel = m > 0.4
            if not sel.any(): sel = m > 0
            q = hsv[..., 1][sel] * hsv[..., 2][sel] + 1e-4
            hue = np.angle(np.sum(q * np.exp(1j * np.radians(hsv[..., 0][sel]))) if ca else np.mean(np.exp(1j * np.radians(hsv[..., 0][sel] * 1.0))), deg=True) % 360; bh = 0.80
            if ca: bh = 0.80 * float(np.clip((np.average(hsv[..., 1][sel], weights=hsv[..., 2][sel] + 1e-4) - .10) / .18, 0, 1))      # vung trang / xam: sang trang, khong bia mau
            col = cv2.cvtColor(np.array([[[hue, bh, 1.0]]], np.float32), cv2.COLOR_HSV2RGB)[0, 0]
        dt = float(m.sum()); R = ban_kinh * max(6.0 * tl, 0.7 * np.sqrt(dt))
        e = int(R * 4) + 4; X0, Y0, X1, Y1 = max(x0 - e, 0), max(y0 - e, 0), min(x1 + e, W), min(y1 + e, H); M = np.zeros((Y1 - Y0, X1 - X0), np.float32); M[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = m     # chi tinh quanh vung cho nhanh
        lop = np.zeros(M.shape + (3,), np.float32)
        for r in [R, R / 2, R / 4, min(3.0 * tl, R / 8)]:                       # 4 lop mo giam dan, cong sang (Linear Dodge)
            lop += cv2.GaussianBlur(M, (0, 0), max(r, 0.6 * tl, .3))[..., None] * col
        lop *= manh * (.62 if ca else 1.)
        out[Y0:Y1, X0:X1] += lop
        sel_all[y0:y1, x0:x1] = np.maximum(sel_all[y0:y1, x0:x1], m)
        print(f'  vung: {int(dt)} px, mau #{"".join(f"{int(c_ * 255):02x}" for c_ in col)}, R={R:.0f}')
    return np.clip(out, 0, 1), sel_all


# ------------------------------------------------------------------ keo vet
def mo_chuyen_dong(I, dai, goc, mot_phia=False):
    L = max(3, int(dai))
    k = np.zeros((2 * L + 1, 2 * L + 1), np.float32)
    c = L; ang = np.radians(goc)
    t = np.linspace(0 if mot_phia else -L, L, 4 * L + 1)
    w = np.linspace(1.0, 0.25, len(t)) if mot_phia else np.ones(len(t))   # 1 phia: vet nhat dan ve sau
    for ti, wi in zip(t, w):
        x = int(round(c - ti * np.cos(ang))); y = int(round(c + ti * np.sin(ang)))
        k[y, x] += wi
    k /= k.sum()
    return cv2.filter2D(I, -1, k, borderType=cv2.BORDER_REFLECT)


def keo_vet(I, A, goc=0.0, dai=0.08, mot_phia=False):
    H, W = I.shape[:2]
    bg = mo_chuyen_dong(I, dai * W, goc, mot_phia)
    a = cv2.GaussianBlur(A, (0, 0), 1.0)[..., None]
    return I * a + bg * (1 - a)


# ------------------------------------------------------------------ chan de
def ve_vung(vungs, H, W):
    """--vung: 4 so = hinh chu nhat x0,y0,x1,y1; 6+ so = da giac x1,y1,x2,y2,... (ti le 0..1)."""
    box = np.zeros((H, W), np.uint8)
    for v in vungs:
        t = [float(a) for a in v.split(',')]
        if len(t) == 4:
            x0, y0, x1, y1 = vung_px(v, H, W); box[y0:y1, x0:x1] = 1
        else:
            pts = np.array([[t[i] * W, t[i + 1] * H] for i in range(0, len(t) - 1, 2)], np.int32)
            cv2.fillPoly(box, [pts], 1)
    return box


def chan_de(I, A, vungs, rong=0.02, toi=False, xoa_them=()):
    import xoa_vat
    H, W = I.shape[:2]
    box = ve_vung(vungs, H, W)
    m = (A > 0.5).astype(np.uint8)
    k = max(5, int(rong * W) | 1)
    than = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))   # bo phan manh (thanh do)
    if toi:
        # de nhua den / xam: trong vung chon, xoa phan toi va khong mau; giu phan sang hoac co mau cua mo hinh
        lab = cv2.cvtColor((I * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
        L = lab[..., 0] * 100 / 255; C = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
        den = ((L < 38) & (C < 14)).astype(np.uint8)
        den = cv2.morphologyEx(den, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))       # lay ca vien sang tren mep de
        den = cv2.morphologyEx(den, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
        than = than * (1 - den)
    giu = np.where(box > 0, than, m)                                    # ngoai vung chon: giu nguyen mo hinh
    giu = cv2.dilate(giu, np.ones((5, 5), np.uint8))
    # chi xoa phan thuoc mat na (thanh do) + vien quanh no; nen trong vung de nguyen neu khong dinh thanh do
    xoa = ((box > 0) & (giu == 0) & (cv2.dilate(m, np.ones((15, 15), np.uint8)) > 0)).astype(np.uint8) * 255
    xoa = cv2.dilate(xoa, np.ones((9, 9), np.uint8))
    xoa[giu > 0] = 0
    if xoa_them:                                   # xoa het trong vung nay (bong phan chieu cua de tren mat mica bong...)
        xoa[ve_vung(xoa_them, H, W) > 0] = 255
    u8 = (I * 255 + 0.5).astype(np.uint8)
    r = xoa_vat.inpaint(u8, xoa)
    return r.astype(np.float32) / 255, xoa


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('lenh', choices=['phat_sang', 'keo_vet', 'chan_de'])
    ap.add_argument('anh')
    ap.add_argument('--vung', action='append', default=[])
    ap.add_argument('--mau'); ap.add_argument('--mau_mat'); ap.add_argument('--manh', type=float, default=1.0); ap.add_argument('--ban_kinh', type=float, default=1.0)
    ap.add_argument('--goc', type=float, default=0.0); ap.add_argument('--dai', type=float, default=0.08)
    ap.add_argument('--mot_phia', action='store_true'); ap.add_argument('--mat_na')
    ap.add_argument('--rong', type=float, default=0.02); ap.add_argument('--toi', action='store_true'); ap.add_argument('--xoa_them', action='append', default=[])
    ap.add_argument('--duoi', default=''); ap.add_argument('--vung_file', default=''); ap.add_argument('--them', default='')      # json: danh sach vung (tron, vuong, da giac...)
    g = ap.parse_args()
    I = doc(g.anh)
    ten = os.path.splitext(os.path.basename(g.anh))[0][:40]
    os.makedirs(RA, exist_ok=True)
    out = os.path.join(RA, f'{ten}_{g.lenh}{g.duoi}.jpg')
    if g.lenh == 'phat_sang':
        if g.vung_file: g.vung = json.load(open(g.vung_file, encoding='utf-8'))
        if not g.vung: sys.exit('Can --vung quanh mat / den (ti le 0..1)')
        R, sel = phat_sang(I, g.vung, g.mau, g.manh, g.ban_kinh, g.mau_mat)
        ghi(R, out)
        # so sanh can: cat quanh cac vung
        H, W = I.shape[:2]
        xs = []; ys = []
        for v in g.vung:
            z = vung_chon(v, H, W)
            if z: x0, y0, x1, y1 = z[0]; xs += [x0, x1]; ys += [y0, y1]
        if not xs: sys.exit('LOI: vùng chọn nhỏ quá, chọn lại to hơn một chút.')
        cx, cy = (min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2
        s = int(max(max(xs) - min(xs), max(ys) - min(ys)) * 2.2) + 60
        x0 = int(np.clip(cx - s // 2, 0, max(0, W - s))); y0 = int(np.clip(cy - s // 2, 0, max(0, H - s)))
        c1, c2 = I[y0:y0 + s, x0:x0 + s], R[y0:y0 + s, x0:x0 + s]
        z = 700 / c1.shape[0]
        ghi(np.hstack([cv2.resize(c1, None, fx=z, fy=z), np.ones((int(c1.shape[0] * z), 8, 3)), cv2.resize(c2, None, fx=z, fy=z)]),
            os.path.join(RA, f'{ten}_{g.lenh}{g.duoi}_can.jpg'))
        so_sanh(I, R, os.path.join(RA, f'{ten}_{g.lenh}{g.duoi}_so_sanh.jpg'))
    elif g.lenh == 'keo_vet':
        A = mat_na(g.anh, I, g.mat_na)
        if g.vung_file:
            import xem_cc; A = xem_cc.sua_mat_na(A, json.load(open(g.vung_file, encoding='utf-8')))[0]
        import chinh_them as CT; t = CT.sach(g.them); R = np.asarray(CT.ca_anh(CT.tren_anh(keo_vet(I, A, g.goc, g.dai, g.mot_phia), A, t) * 255, t), np.float32) / 255
        ghi(R, out); so_sanh(I, R, os.path.join(RA, f'{ten}_{g.lenh}{g.duoi}_so_sanh.jpg'))
    else:
        if not g.vung: sys.exit('Can --vung quanh chan de / thanh do (ti le 0..1)')
        A = mat_na(g.anh, I, g.mat_na)
        R, xoa = chan_de(I, A, g.vung, g.rong, g.toi, g.xoa_them)
        vis = I.copy(); vis[xoa > 0] = vis[xoa > 0] * 0.4 + np.array([1, 0, 0]) * 0.6
        ghi(R, out); so_sanh(I, R, os.path.join(RA, f'{ten}_{g.lenh}{g.duoi}_so_sanh.jpg'), vis)
    print(out)


if __name__ == '__main__':
    main()
