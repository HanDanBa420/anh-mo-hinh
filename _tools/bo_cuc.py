"""BO CUC ANH: do nghieng + xoay thang (lap goc bang AI), phan tich bo cuc, de xuat khung cat theo ti le / vi tri.

    python bo_cuc.py <anh> [--ti_le 9:16] [--vi_tri tu_dong|giua|trai|phai] [--xuat 1,4] [--xoay <do>]
                           [--khong_xoay] [--lap_goc] [--lap_day 0.8] [--mo_rong 0.15] [--mat_na m.png]
MAC DINH KHONG VE AI (nguoi dung dan "cu cat thoai mai dung ve ai"): xoay xong cat vien; khung chi cat trong anh,
chu the rong qua thi cat bot hai ben (giu mat + trong tam).

Buoc lam:
  1. Do nghieng: tim cac duong thang o NEN (canh ke, mep ban, cot) - bo duong tren mo hinh (giap nhieu duong cheo).
     Duong dung lay theo trung vi co trong so do dai (duong dung hai ben anh nghieng nguoc nhau do phoi canh ->
     trung vi triet tieu), ket hop duong ngang. Lech < 0.3 do: khong xoay. Do khong chac: khong xoay (bao lai).
  2. Xoay thang. Mac dinh LAP 4 goc khuyet bang AI (LaMa) -> anh van du khung; --cat_vien: cat vao trong thay vi lap.
  3. Phan tich: khung chu the (mat na tach nen neu co, khong thi BiRefNet), trong tam (khoi luong mat na), mat
     (face.py), vi tri tren luoi 1/3, chu the chiem bao nhieu % khung, khoang tren dau / duoi chan.
  4. De xuat khung cat (danh so): ti le chinh x 3 vi tri (giua / 1/3 trai / 1/3 phai) + cac ti le khac (tu dong).
     Chu the chiem ~--lap_day chieu cao khung, dau chua ~8%, chan chua ~12%. Khung loi ra ngoai anh thi AI ve them
     nen (toi da 15% moi canh, --khong_mo_rong de tat).
  vi_tri tu_dong: chu the to (rong > 45% khung) -> giua; nho -> dat o 1/3, chua khoang trong ve phia mat huong toi.
Ket qua: ket qua/bo cuc/<ten>_phan_tich.jpg (to danh so), <ten>_thang.jpg (da xoay), <ten>_<so>_<ti le>_<vi tri>.jpg,
         <ten>_bao_cao.txt
"""
import os, sys, argparse
import numpy as np, cv2
from PIL import Image, ImageOps

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
RA = os.path.join(ROOT, 'ket qua', 'bo cuc')
TI_LE = {'9:16': 9 / 16, '3:4': 3 / 4, '4:5': 4 / 5, '1:1': 1.0, '2:3': 2 / 3, '16:9': 16 / 9, '4:3': 4 / 3}
TEN_VT = {'giua': 'giữa', 'trai': '1/3 trái', 'phai': '1/3 phải', 'tu_dong': 'tự động'}


# ---------------------------------------------------------------- mat na chu the
def mat_na(path, I, chi_dinh=None):
    ten = os.path.splitext(os.path.basename(path))[0]
    for p in [chi_dinh, os.path.join(ROOT, 'ket qua', 'tach nen', ten + '_mat_na.png')]:
        if p and os.path.exists(p) and (p == chi_dinh or os.path.getmtime(p) >= os.path.getmtime(path)):      # anh bi thay (cung ten) thi khong dung mat na cu
            m = np.asarray(Image.open(p).convert('L')).astype(np.float32) / 255
            if m.shape == I.shape[:2]:
                return m
    if path.lower().endswith(".dng"):
        import mat_na_net as MN
        luu = os.path.join(ROOT, '_work', 'tach_nen', ten); os.makedirs(luu, exist_ok=True)
        return MN.mat_na(Image.fromarray(I), luu=luu, log=lambda m: None)
    import mat_na_chu                                             # bo cuc chi can biet mo hinh nam dau: 1 luot la du
    return np.asarray(mat_na_chu.chung(path, (I.shape[1], I.shape[0])), np.float32) / 255
# ---------------------------------------------------------------- do nghieng
def do_nghieng(I, A):
    """Tra ve (goc do, tin cay 0..1, duong) ; goc > 0: anh bi nghieng theo chieu kim dong ho."""
    H, W = I.shape[:2]
    k = 1400 / max(H, W)
    g = cv2.cvtColor(cv2.resize(I, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    ngan_ = min(g.shape)
    a = cv2.resize(A, (g.shape[1], g.shape[0])) > 0.5
    canh = cv2.Canny(cv2.GaussianBlur(g, (0, 0), 1.2), 40, 110)
    canh[cv2.dilate(a.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0] = 0       # bo duong tren mo hinh
    b = max(4, int(0.012 * ngan_)); canh[:b] = 0; canh[-b:] = 0; canh[:, :b] = 0; canh[:, -b:] = 0   # bo mep anh
    ngan = min(g.shape)
    L = cv2.HoughLinesP(canh, 1, np.pi / 720, threshold=50, minLineLength=int(0.06 * ngan), maxLineGap=5)
    dung, ngang, duong = [], [], []
    ys_a = np.where(a.any(1))[0]
    y_san = (ys_a.max() - 0.04 * g.shape[0]) if len(ys_a) else g.shape[0]   # duoi muc chan = mat san
    if L is not None:
        for x1, y1, x2, y2 in L[:, 0]:
            dx, dy = x2 - x1, y2 - y1
            if dy < 0 or (dy == 0 and dx < 0):
                dx, dy = -dx, -dy
            ang = np.degrees(np.arctan2(dy, dx))                 # 0..180, y huong xuong
            dl = np.hypot(dx, dy)
            if abs(ang - 90) < 20:
                if (y1 + y2) / 2 > y_san:                        # duong doc tren mat san = duong chay vao sau, bo
                    continue
                dung.append((ang - 90, dl)); duong.append((x1 / k, y1 / k, x2 / k, y2 / k, 'd'))
            elif ang < 20 or ang > 160:
                d = ang if ang < 90 else ang - 180
                ngang.append((d, dl)); duong.append((x1 / k, y1 / k, x2 / k, y2 / k, 'n'))

    def dinh(v):
        """Dinh (mode) cua phan bo goc co trong so do dai: phoi canh lam goc toa rong, nhung cac duong that su
        thang dung / nam ngang dong lai quanh 1 goc. Tra (goc, ti le trong so quanh dinh +-1 do, tong do dai)."""
        if not v:
            return None, 0.0, 0.0
        v = np.array(v); t = np.arange(-20, 20.01, 0.05)
        kd = (v[None, :, 1] * np.exp(-0.5 * ((t[:, None] - v[None, :, 0]) / 0.35) ** 2)).sum(1)
        m = float(t[np.argmax(kd)])
        gan = np.abs(v[:, 0] - m) < 1.0
        mm = float(np.average(v[gan, 0], weights=v[gan, 1]))
        return mm, float(v[gan, 1].sum() / v[:, 1].sum()), float(v[gan, 1].sum())
    md, pd, wd = dinh(dung)
    mn, pn, wn = dinh(ngang)
    sd, sn = pd, pn
    # diem tin cay moi huong: tong do dai duong dong quanh dinh (so voi canh ngan) x ti le dong
    td = min(1, wd / (1.2 * ngan)) * min(1, pd / 0.35) if md is not None else 0
    tn = min(1, wn / (1.2 * ngan)) * min(1, pn / 0.35) if mn is not None else 0
    if td < 0.15 and tn < 0.15:
        return 0.0, 0.0, duong, (md, sd, wd, mn, sn, wn)
    if md is not None and mn is not None and td >= 0.15 and tn >= 0.15:
        if abs(md - mn) < 1.2:
            goc = (md * td + mn * tn) / (td + tn); tin = min(1, 0.5 + 0.5 * max(td, tn))
        else:                                                      # hai huong noi khac nhau
            goc, tin = (md, 0.6 * td) if td >= tn else (mn, 0.5 * tn)
    elif td >= tn:
        goc, tin = md, 0.75 * td
    else:
        goc, tin = mn, 0.6 * tn
    return float(goc), tin, duong, (md, sd, wd, mn, sn, wn)


def xoay(I, A, goc, lap=True):
    H, W = I.shape[:2]
    M = cv2.getRotationMatrix2D((W / 2, H / 2), goc, 1.0)
    R = cv2.warpAffine(I, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    Ar = cv2.warpAffine(A, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    trong = cv2.warpAffine(np.ones((H, W), np.uint8), M, (W, H), flags=cv2.INTER_NEAREST, borderValue=0) == 0
    if lap:
        if trong.any():
            import xoa_vat
            m = cv2.dilate(trong.astype(np.uint8), np.ones((7, 7), np.uint8)) * 255
            R = xoa_vat.inpaint(R, m, max_side=1100)
        return R, Ar
    # cat vao trong: hinh chu nhat lon nhat cung ti le nam tron trong anh da xoay
    t = np.radians(abs(goc)); c, s = np.cos(t), np.sin(t)
    k = 1 / (c + s * max(W / H, H / W))
    w2, h2 = int(W * k), int(H * k)
    x0, y0 = (W - w2) // 2, (H - h2) // 2
    return R[y0:y0 + h2, x0:x0 + w2].copy(), Ar[y0:y0 + h2, x0:x0 + w2].copy()   # giu do phan giai goc, khong phong


# ---------------------------------------------------------------- phan tich chu the
def chu_the(I, A):
    H, W = I.shape[:2]
    m = (A > 0.5).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n > 2:                                                     # khoi chinh + manh to nam sat no (vu khi, canh)
        i0 = 1 + int(np.argmax(st[1:, 4]))
        bx0, by0, bw0, bh0 = st[i0, :4]; mg = 0.1 * max(bw0, bh0)
        keep = np.zeros(n, bool); keep[i0] = True
        for i in range(1, n):
            x, y, w, h = st[i, :4]
            if st[i, 4] > 0.08 * st[i0, 4] and x < bx0 + bw0 + mg and x + w > bx0 - mg and y < by0 + bh0 + mg and y + h > by0 - mg:
                keep[i] = True
        m = keep[lab].astype(np.uint8)
    ys, xs = np.where(m > 0)
    if len(ys) == 0:
        return None
    q = lambda v, p_: int(np.percentile(v, p_))                   # bo soi manh le te o mep
    hop = (q(xs, 0.2), q(ys, 0.1), q(xs, 99.8), q(ys, 99.9))
    # truc than: giua khoi mo hinh o doan 15-55% chieu cao (dau -> hong), lay theo hang -> it bi tay/vu khi/ao choang keo lech
    hh = hop[3] - hop[1]
    hang = [np.median(np.where(m[y] > 0)[0]) for y in range(int(hop[1] + 0.15 * hh), int(hop[1] + 0.55 * hh), 4) if m[y].any()]
    than = float(np.median(hang)) if hang else float(xs.mean())
    tam = (float(xs.mean()), float(ys.mean()))
    mat = None
    try:
        import face
        k = 1600 / max(H, W)
        bgr = cv2.cvtColor(cv2.resize(I, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)
        for cx, cy, w in face.detect(bgr):
            cx, cy, w = cx / k, cy / k, w / k
            mm = cv2.dilate(m, np.ones((31, 31), np.uint8))
            if (hop[0] <= cx <= hop[2] and hop[1] <= cy <= hop[1] + 0.35 * (hop[3] - hop[1]) and mm[int(cy), int(cx)]
                    and abs(cx - than) < 0.2 * (hop[2] - hop[0]) + w):      # mat phai o dau, gan truc than
                mat = (cx, cy, w); break
    except Exception:
        pass
    return dict(hop=hop, tam=tam, mat=mat, than=than, dt=float(m.mean()))


def khung(H, W, ct, r, vi_tri, lap_day=0.8, mo_rong=0.15):
    """Khung cat (x0, y0, w, h) co the loi ra ngoai anh toi `mo_rong`. Tra them vi tri that su dat duoc."""
    x0, y0, x1, y1 = ct['hop']
    bw, bh = x1 - x0, y1 - y0
    # kich thuoc: chu the chiem ~lap_day chieu cao, nhung khong vuot anh (khong can ve them nen)
    h = bh / lap_day
    if bw / r > h * 0.92:
        h = bw / (0.92 * r)                                       # chu the ngang -> theo chieu ngang
    h = min(h, H, W / r)
    # it nhat phai chua tron chu the + le toi thieu (dau 3%, chan 3%, hai ben 2%); thieu thi moi ve them nen
    h = max(h, bh * 1.07, bw * 1.04 / r)
    cat_bot = h > min(H * (1 + 2 * mo_rong), W * (1 + 2 * mo_rong) / r) + 1
    if cat_bot:                                                   # khong vua: cat bot hai ben chu the, giu mat/than
        h = min(H * (1 + 2 * mo_rong), W * (1 + 2 * mo_rong) / r)
    w = h * r
    # doc: dau chua ~40% phan le, chan ~60% (dung tren mat dat)
    du = h - bh
    yy = y0 - 0.4 * du
    # ngang: diem neo = tron giua tam khung chu the va trong tam khoi
    cx = 0.5 * (x0 + x1) * 0.5 + ct['tam'][0] * 0.5
    if cat_bot:                                                   # cat bot: lay mat + trong tam lam tam khung
        cx = (ct['mat'][0] * 0.5 + ct['than'] * 0.5) if ct['mat'] else ct['than']
    if vi_tri == 'tu_dong':
        if bw > 0.45 * w or ct['mat'] is None:
            vi_tri = 'giua'
        else:
            lech = (ct['mat'][0] - 0.5 * (x0 + x1)) / max(bw, 1)
            vi_tri = 'giua' if abs(lech) < 0.08 else ('trai' if lech > 0 else 'phai')   # mat huong phai -> dat ben trai
    neo = {'giua': 0.5, 'trai': 1 / 3, 'phai': 2 / 3}[vi_tri]
    xx = cx - neo * w
    if not cat_bot:
        xx = min(max(xx, x1 + 0.02 * w - w), x0 - 0.02 * w)      # khong cat vao chu the
    # gioi han mo rong ra ngoai anh
    # 1) uu tien nam tron trong anh (khong phai ve them); 2) khong cat vao chu the; 3) mo rong toi da mo_rong
    def kep(v, lo, hi):
        return min(max(v, lo), hi) if lo <= hi else (lo + hi) / 2
    xx = kep(xx, 0, W - w); yy = kep(yy, 0, H - h)
    if not cat_bot:
        xx = kep(xx, x1 + 0.01 * w - w, x0 - 0.01 * w)
    yy = kep(yy, y1 + 0.02 * h - h, y0 - 0.02 * h)
    mx, my = mo_rong * w, mo_rong * h
    xx = kep(xx, -mx, W + mx - w); yy = kep(yy, -my, H + my - h)
    if w <= W + 1 and (xx < 0 or xx + w > W) and min(-xx, xx + w - W) < 0.015 * w:
        xx = kep(xx, 0, W - w)                                    # loi ra vai px: thu vao trong, khong can AI ve
    if h <= H + 1 and (yy < 0 or yy + h > H) and min(-yy, yy + h - H) < 0.015 * h:
        yy = kep(yy, 0, H - h)
    return (int(round(xx)), int(round(yy)), int(round(w)), int(round(h))), vi_tri


def cat(I, k, lap=True, kieu='tu_dong'):
    """Cat khung k. Phan loi ra ngoai anh: lap=False -> to xam (xem truoc); lap=True -> lap day:
       kieu 'ai'  : LaMa ve tiep nen (chi dep khi thieu it, <= ~6% moi canh)
       kieu 'mo'  : nen mo toi (chinh anh phong to, lam mo + toi, noi mem) - hop khi thieu nhieu
       'tu_dong'  : thieu <= 6% -> ai, nhieu hon -> mo."""
    H, W = I.shape[:2]
    x, y, w, h = k
    px0, py0, px1, py1 = max(0, -x), max(0, -y), max(0, x + w - W), max(0, y + h - H)
    if not (px0 or py0 or px1 or py1):
        return I[y:y + h, x:x + w], False
    thieu_max = max(px0 / w, px1 / w, py0 / h, py1 / h)
    if kieu == 'tu_dong':
        kieu = 'ai' if thieu_max <= 0.06 else 'mo'
    P = cv2.copyMakeBorder(I, py0, py1, px0, px1, cv2.BORDER_REPLICATE)
    thieu = np.zeros(P.shape[:2], np.uint8)
    thieu[:py0] = 255; thieu[P.shape[0] - py1:] = 255; thieu[:, :px0] = 255; thieu[:, P.shape[1] - px1:] = 255
    x, y = x + px0, y + py0
    if not lap:
        P = P.copy(); P[thieu > 0] = (P[thieu > 0] * 0.35 + 90).astype(np.uint8)
        return P[y:y + h, x:x + w], True
    if kieu == 'ai':
        import xoa_vat
        mo = cv2.GaussianBlur(P, (0, 0), max(8, 0.02 * max(P.shape[:2])))     # khong dung anh soi guong
        P = np.where(thieu[..., None] > 0, mo, P)
        P = xoa_vat.inpaint(P, cv2.dilate(thieu, np.ones((7, 7), np.uint8)), max_side=1100)
        return P[y:y + h, x:x + w], True
    # nen mo toi: anh goc phong cho phu kin khung, mo manh, toi 45%; anh that dat len, mep hoa mem vao nen
    C = P[y:y + h, x:x + w].copy(); T = thieu[y:y + h, x:x + w]
    s_ = max(w / W, h / H) * 1.08
    B = cv2.resize(I, (int(W * s_), int(H * s_)), interpolation=cv2.INTER_AREA)
    by, bx = (B.shape[0] - h) // 2, (B.shape[1] - w) // 2
    B = B[by:by + h, bx:bx + w].astype(np.float32)
    k_ = 0.04 * max(w, h)
    B = cv2.GaussianBlur(cv2.resize(B, None, fx=0.25, fy=0.25), (0, 0), k_ / 4)
    B = cv2.resize(B, (w, h)) * 0.45
    d = cv2.distanceTransform((T == 0).astype(np.uint8), cv2.DIST_L2, 5)
    a = np.clip(d / max(8, 0.035 * max(w, h)), 0, 1)[..., None]                 # mep anh that mo dan vao nen
    a = a * a * (3 - 2 * a)
    return (C * a + B * (1 - a)).astype(np.uint8), True


# ---------------------------------------------------------------- ve to phan tich
def chu(im, t, xy, s=1.0, mau=(255, 255, 255)):
    from PIL import ImageDraw, ImageFont
    p = Image.fromarray(im); d = ImageDraw.Draw(p)
    try:
        f = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', int(28 * s))
    except Exception:
        f = ImageFont.load_default()
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        d.text((xy[0] + ox, xy[1] + oy), t, font=f, fill=(0, 0, 0))
    d.text(xy, t, font=f, fill=mau)
    return np.asarray(p).copy()


def luoi(im, mau=(255, 255, 255)):
    h, w = im.shape[:2]
    for i in (1, 2):
        cv2.line(im, (w * i // 3, 0), (w * i // 3, h), mau, max(1, w // 400))
        cv2.line(im, (0, h * i // 3), (w, h * i // 3), mau, max(1, w // 400))
    return im


def o_luoi(x, y, W, H):
    c = ['trái', 'giữa', 'phải'][min(2, int(3 * x / W))]
    r = ['trên', 'giữa', 'dưới'][min(2, int(3 * y / H))]
    return f'ô {r}-{c}'


def ds_khung(H, W, ct, r0, vi_tri='tu_dong', lap_day=0.8, mo=0):
    """cac khung cat de xuat [(ti le, vi tri, (x, y, w, h))], dung chung cho luc Chay va xem truoc"""
    if r0 not in TI_LE:
        a_, b_ = r0.split(':'); TI_LE[r0] = float(a_) / float(b_)
    de_xuat = []
    for vt in dict.fromkeys((vi_tri, 'tu_dong', 'giua', 'trai', 'phai')):
        k, vt2 = khung(H, W, ct, TI_LE[r0], vt, lap_day, mo)
        if vt == vi_tri:
            de_xuat.append((r0, f'tu_dong({vt2})' if vt == 'tu_dong' else vt, k))
        elif not any(d[0] == r0 and abs(d[2][0] - k[0]) < 0.04 * k[2] and abs(d[2][1] - k[1]) < 0.04 * k[3]
                     for d in de_xuat):                          # bo khung gan trung (chu the to, khong dich duoc)
            de_xuat.append((r0, f'tu_dong({vt2})' if vt == 'tu_dong' else vt, k))
    for r in ('9:16', '3:4', '4:5', '1:1'):
        if r != r0:
            k, vt2 = khung(H, W, ct, TI_LE[r], 'tu_dong', lap_day, mo)
            de_xuat.append((r, f'tu_dong({vt2})', k))
    return de_xuat


def goc_xoay(goc, tin, dat=None):
    return dat if dat is not None else goc if tin >= 0.4 and abs(goc) >= 0.3 else 0


def phan_tich(path, I, ti_le='9:16', vi_tri='tu_dong', dat=None):
    A = mat_na(path, I); goc, tin = do_nghieng(I, A)[:2]; g = goc_xoay(goc, tin, dat)
    if g:
        I, A = xoay(I, A, g, lap=False)
    ct = chu_the(I, A)
    if ct is None:
        raise ValueError('Không tìm thấy mô hình trong ảnh')
    return dict(I=I, goc_x=g, tin=tin, de_xuat=ds_khung(I.shape[0], I.shape[1], ct, ti_le, vi_tri))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('anh')
    ap.add_argument('--ti_le', default='9:16')
    ap.add_argument('--vi_tri', default='tu_dong', choices=['tu_dong', 'giua', 'trai', 'phai'])
    ap.add_argument('--xuat', default='1', help='so khung trong to phan tich can xuat, vd 1,4')
    ap.add_argument('--xoay', type=float, help='tu dat goc xoay (do, + = xoay nguoc kim dong ho)')
    ap.add_argument('--khong_xoay', action='store_true')
    ap.add_argument('--lap_goc', action='store_true', help='xoay xong cho AI ve lai 4 goc thay vi cat vien (mac dinh cat vien)')
    ap.add_argument('--lap_day', type=float, default=0.8, help='chu the chiem bao nhieu chieu cao khung')
    ap.add_argument('--khong_mo_rong', action='store_true')
    ap.add_argument('--mo_rong', type=float, default=0.0, help='cho phep khung loi ra ngoai anh (AI/nen mo lap) toi da bao nhieu moi canh; mac dinh 0 = chi cat')
    ap.add_argument('--mat_na')
    ap.add_argument('--lap', default='tu_dong', choices=['tu_dong', 'ai', 'mo'], help='cach lap phan khung loi ra ngoai anh')
    g = ap.parse_args()

    I = np.asarray(ImageOps.exif_transpose(Image.open(g.anh)).convert('RGB'))
    H, W = I.shape[:2]
    ten = os.path.splitext(os.path.basename(g.anh))[0][:40]
    os.makedirs(RA, exist_ok=True)
    A = mat_na(g.anh, I, g.mat_na)
    bc = []

    # 1-2. nghieng
    goc, tin, duong, ct_do = do_nghieng(I, A)
    md, sd, wd, mn, sn, wn = ct_do
    bc.append(f'ẢNH: {os.path.basename(g.anh)}  {W}x{H}  (tỉ lệ {W / H:.3f})')
    bc.append(f'NGHIÊNG: đo được {goc:+.2f}° (đường dọc {"%.2f°" % md if md is not None else "-"}, '
              f'đường ngang {"%.2f°" % mn if mn is not None else "-"}), độ tin cậy {tin:.2f}')
    if md is not None and md == md:
        bc.append(f'  đường dọc đồng hướng {100 * sd:.0f}%, đường ngang đồng hướng {100 * sn:.0f}%')
    if g.xoay is not None:
        goc_x = g.xoay; bc.append(f'  -> xoay theo yêu cầu {goc_x:+.2f}°')
    elif g.khong_xoay:
        goc_x = 0; bc.append('  -> không xoay (--khong_xoay)')
    elif tin < 0.4:
        goc_x = 0; bc.append('  -> không chắc chắn (ít đường thẳng ở nền / đường lệch nhau) nên KHÔNG xoay; '
                             'muốn xoay thì thêm --xoay <độ>')
    elif abs(goc) < 0.3:
        goc_x = 0; bc.append('  -> ảnh đã thẳng, không cần xoay')
    else:
        goc_x = goc; bc.append(f'  -> xoay thẳng {goc_x:+.2f}°, ' + ('4 góc khuyết được AI vẽ lại' if g.lap_goc else 'cắt bỏ 4 góc khuyết (không vẽ AI)'))
    I0 = I
    if goc_x:
        I, A = xoay(I, A, goc_x, lap=g.lap_goc)
        H, W = I.shape[:2]
        Image.fromarray(I).save(os.path.join(RA, ten + '_thang.jpg'), quality=95)

    # 3. phan tich
    ct = chu_the(I, A)
    if ct is None:
        sys.exit('Không tìm thấy chủ thể')
    x0, y0, x1, y1 = ct['hop']
    bc.append(f'CHỦ THỂ: khung ({x0},{y0})-({x1},{y1}), chiếm {100 * (y1 - y0) / H:.0f}% chiều cao, '
              f'{100 * (x1 - x0) / W:.0f}% chiều ngang ảnh')
    bc.append(f'  trọng tâm khối: {o_luoi(*ct["tam"], W, H)} ({100 * ct["tam"][0] / W:.0f}% ngang, {100 * ct["tam"][1] / H:.0f}% dọc)')
    if ct['mat']:
        bc.append(f'  mặt: {o_luoi(ct["mat"][0], ct["mat"][1], W, H)} ({100 * ct["mat"][0] / W:.0f}% ngang, {100 * ct["mat"][1] / H:.0f}% dọc)')
    bc.append(f'  khoảng trên đầu {100 * y0 / H:.0f}%, dưới chân {100 * (H - y1) / H:.0f}%, '
              f'trái {100 * x0 / W:.0f}%, phải {100 * (W - x1) / W:.0f}%')
    lech_tam = (0.5 * (x0 + x1) - W / 2) / W
    if abs(lech_tam) > 0.08:
        bc.append(f'  nhận xét: chủ thể lệch {"phải" if lech_tam > 0 else "trái"} {abs(lech_tam) * 100:.0f}% so với giữa ảnh')
    if y0 / H < 0.04:
        bc.append('  nhận xét: đầu sát mép trên, thiếu khoảng thở')
    if (H - y1) / H < 0.03:
        bc.append('  nhận xét: chân sát / chạm mép dưới')

    # 4. de xuat khung
    r0 = g.ti_le
    mo = 0 if g.khong_mo_rong else g.mo_rong
    de_xuat = ds_khung(H, W, ct, r0, g.vi_tri, g.lap_day, mo)
    bc.append(f'ĐỀ XUẤT KHUNG (tỉ lệ chính {r0}):')
    for i, (r, vt, (x, y, w, h)) in enumerate(de_xuat, 1):
        ra = max(0, -x) + max(0, -y) + max(0, x + w - W) + max(0, y + h - H)
        cx0, cy0, cx1, cy1 = ct['hop']
        cb = [t for t, v in (('trái', x > cx0 + 2), ('phải', x + w < cx1 - 2), ('trên', y > cy0 + 2), ('dưới', y + h < cy1 - 2)) if v]
        bc.append(f'  {i}. {r} {vt.replace("tu_dong", "tự động").replace("giua", "giữa").replace("trai", "1/3 trái").replace("phai", "1/3 phải")}: '
                  f'{w}x{h}' + (' (lấp mép: AI vẽ nếu thiếu ít, nền mờ nếu thiếu nhiều)' if ra else '') + (f' - cắt bớt mô hình phía {", ".join(cb)}' if cb else ''))

    # to phan tich
    k = 900 / I0.shape[0]
    goc_v = cv2.resize(I0, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    for x1_, y1_, x2_, y2_, t in duong[:400]:
        cv2.line(goc_v, (int(x1_ * k), int(y1_ * k)), (int(x2_ * k), int(y2_ * k)), (0, 255, 255) if t == 'd' else (255, 160, 0), 2)
    goc_v = chu(goc_v, f'GỐC  nghiêng {goc:+.1f}° (tin cậy {tin:.2f})', (10, 10))
    k2 = 900 / I.shape[0]                                         # anh da xoay + cat vien co the nho hon goc
    pv = luoi(cv2.resize(I, None, fx=k2, fy=k2, interpolation=cv2.INTER_AREA))
    cv2.rectangle(pv, (int(x0 * k2), int(y0 * k2)), (int(x1 * k2), int(y1 * k2)), (0, 255, 0), 2)
    cv2.circle(pv, (int(ct['tam'][0] * k2), int(ct['tam'][1] * k2)), 8, (255, 0, 0), -1)
    if ct['mat']:
        cv2.circle(pv, (int(ct['mat'][0] * k2), int(ct['mat'][1] * k2)), int(ct['mat'][2] * k2 / 2), (255, 0, 255), 3)
    pv = chu(pv, 'ĐÃ XOAY' if goc_x else 'PHÂN TÍCH', (10, 10))
    hang1 = np.hstack([goc_v, np.full((900, 10, 3), 255, np.uint8), pv])
    o_ = []
    for i, (r, vt, kk) in enumerate(de_xuat, 1):
        c, _ = cat(I, kk, lap=False)
        c = luoi(cv2.resize(c, (int(560 * c.shape[1] / c.shape[0]), 560), interpolation=cv2.INTER_AREA))
        c = chu(c, f'{i}', (10, 6), 1.6, (255, 230, 0))
        c = chu(c, f'{r} {vt.split("(")[-1].rstrip(")")}', (10, 520), 0.8)
        o_.append(np.hstack([c, np.full((560, 10, 3), 255, np.uint8)]))
    hang2 = np.hstack(o_)
    Wt = max(hang1.shape[1], hang2.shape[1])
    pad = lambda a: np.hstack([a, np.full((a.shape[0], Wt - a.shape[1], 3), 255, np.uint8)])
    to = np.vstack([pad(hang1), np.full((10, Wt, 3), 255, np.uint8), pad(hang2)])
    Image.fromarray(to).save(os.path.join(RA, ten + '_phan_tich.jpg'), quality=90)

    # xuat
    for s in [int(t) for t in g.xuat.split(',') if t.strip()]:
        if 1 <= s <= len(de_xuat):
            r, vt, kk = de_xuat[s - 1]
            c, them = cat(I, kk, lap=True, kieu=g.lap)
            vt_ten = vt.split('(')[-1].rstrip(')')
            p = os.path.join(RA, f'{ten}_{s}_{r.replace(":", "x")}_{vt_ten}.jpg')
            Image.fromarray(c).save(p, quality=95)
            bc.append(f'ĐÃ XUẤT {s}: {p}' + (' (có vẽ thêm nền)' if them else ''))
    txt = '\n'.join(bc)
    open(os.path.join(RA, ten + '_bao_cao.txt'), 'w', encoding='utf8').write(txt + '\n')
    sys.stdout.reconfigure(encoding="utf-8", errors="replace"); print(txt)


if __name__ == '__main__':
    main()
