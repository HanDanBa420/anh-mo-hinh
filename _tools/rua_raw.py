"""RUA RAW (.dng dien thoai) - ban 2, lam theo quy trinh "anh goc -> hoan nguyen" cua Lightroom
(bai huong dan 闲的发慌omo "三分钟让你处理好你的模型照片": keo vung sang/trang xuong, bong/den len cho
hien het chi tiet, roi dat diem den/trang sat 2 dau histogram, them chut ro net + do tuoi).

  python rua_raw.py <thu muc ra> <a.dng> [b.dng ...]

Bien moi truong (rua_raw.bat dat san):
  KEO_SANG_TOI 0..1  (0.25) keo vung sang xuong + vung toi len (giu chi tiet ca 2 dau)
  KHU_SUONG    0..1  (0.6)  tuong phan cuc bo ban kinh lon (bot xam/suong)
  RO_NET       0..1  (0.25) "ro net/ket cau" ban kinh vua, co nguong bo qua hat nhieu
  LAM_NET      0..1.4 (0)   lam net tan cao - mac dinh TAT (nguoi dung khong thich, de sinh san)
  KHU_NHIEU    -1 = tu dong theo muc day sang, 0 = tat, >0 = muc co dinh
  EP_TOI       0..1  (0.35) ha vung toi xuong lai cho den sau (sau khi keo len)
  DO_TUOI      0..1  (0.25) vibrance: tang mau vung it mau
  CAN_TRANG    0..1  (0.8)  muc tu can bang trang (0 = giu mau may chup)
  DUOI         duoi ten file (mac dinh _rua_raw2) ; LUT = ma LUT (tuy chon)

Diem moi so voi ban 1:
  - Doc bang bu toi goc (GainMap trong OpcodeList2 cua DNG) -> 4 goc het toi/am mau, khong doan.
  - Giu vung chay sang (highlight Blend) thay vi cat.
  - Can trang tim diem trung tinh tren ca anh (khong chi giap trang giua anh) -> anh den phong vang van ve dung.
  - Keo sang/toi bang loc giu canh (guided filter, mien log) -> khong quang sang quanh mep.
  - Diem den/trang tu dat theo histogram (nhu keo duong cong toi khi tam giac canh bao vua sang).
"""
import os, sys, struct
import numpy as np, cv2, rawpy
from PIL import Image

E = os.environ.get
KEO = float(E('KEO_SANG_TOI', 0.25))
KHU_SUONG = float(E('KHU_SUONG', 0.6))
RO_NET = float(E('RO_NET', 0.25))
LAM_NET = float(E('LAM_NET', 0))
DO_TUOI = float(E('DO_TUOI', 0.25))
CAN_TRANG = float(E('CAN_TRANG', 0.8))
EP_TOI = float(E('EP_TOI', 0.35))
DUOI = E('DUOI', '_rua_raw2')


# ---------------------------------------------------------------- DNG GainMap (bu toi goc ong kinh)
def doc_gainmap(path):
    """Tra ve list (top, left, bottom, right, rowpitch, colpitch, originV, originH, spacingV, spacingH, gains[V,H])."""
    f = open(path, 'rb').read()
    bo = '<' if f[:2] == b'II' else '>'
    u16 = lambda o: struct.unpack(bo + 'H', f[o:o + 2])[0]
    u32 = lambda o: struct.unpack(bo + 'I', f[o:o + 4])[0]
    ops = None
    todo, seen = [u32(4)], set()
    while todo and ops is None:
        off = todo.pop(0)
        if not off or off in seen or off + 2 > len(f): continue
        seen.add(off)
        n = u16(off)
        for i in range(n):
            e = off + 2 + 12 * i
            tag, typ, cnt = struct.unpack(bo + 'HHI', f[e:e + 8])
            val = u32(e + 8)
            if tag == 51009:
                ops = f[val:val + cnt]
            elif tag == 330:
                todo += [u32(val + 4 * j) for j in range(cnt)] if cnt > 1 else [val]
        todo.append(u32(off + 2 + 12 * n))
    if ops is None:
        return []
    out = []
    n = struct.unpack('>I', ops[:4])[0]; p = 4
    for _ in range(n):
        oid, _ver, _flags, nb = struct.unpack('>I4sII', ops[p:p + 16]); q = ops[p + 16:p + 16 + nb]; p += 16 + nb
        if oid != 9: continue
        top, left, bottom, right, plane, planes, rp, cp, mv, mh = struct.unpack('>10I', q[:40])
        sv, sh, ov, oh = struct.unpack('>4d', q[40:72])
        mp = struct.unpack('>I', q[72:76])[0]
        g = np.frombuffer(q[76:76 + 4 * mv * mh * mp], '>f4').reshape(mv, mh, mp)[..., 0].astype(np.float32)
        out.append((top, left, bottom, right, rp, cp, ov, oh, sv, sh, g))
    return out


def gain_rgb(maps, pattern, H, W):
    """Anh he so (H, W, 3) cho R, G, B tu cac GainMap theo vi tri CFA."""
    acc = np.zeros((3, H, W), np.float32); cnt = np.zeros(3, np.float32)
    for top, left, bottom, right, rp, cp, ov, oh, sv, sh, g in maps:
        c = int(pattern[top % 2][left % 2]); c = 1 if c == 3 else c
        ys = (np.arange(H, dtype=np.float32) - top) / max(bottom - top, 1)
        xs = (np.arange(W, dtype=np.float32) - left) / max(right - left, 1)
        iy = np.clip((ys - ov) / sv, 0, g.shape[0] - 1); ix = np.clip((xs - oh) / sh, 0, g.shape[1] - 1)
        mx, my = np.meshgrid(ix, iy)
        acc[c] += cv2.remap(g, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        cnt[c] += 1
    if (cnt == 0).any():
        return None
    return (acc / cnt[:, None, None]).transpose(1, 2, 0)


# ---------------------------------------------------------------- loc giu canh
def guided(I, r, eps, s=4):
    """Fast guided filter tu dan (I la anh xam float), tinh o do phan giai 1/s."""
    h, w = I.shape
    lo = cv2.resize(I, (max(w // s, 1), max(h // s, 1)), interpolation=cv2.INTER_AREA)
    rr = max(int(r / s), 1); k = (2 * rr + 1, 2 * rr + 1)
    m = cv2.boxFilter(lo, -1, k); m2 = cv2.boxFilter(lo * lo, -1, k)
    v = m2 - m * m
    a = v / (v + eps); b = m - a * m
    a = cv2.boxFilter(a, -1, k); b = cv2.boxFilter(b, -1, k)
    a = cv2.resize(a, (w, h), interpolation=cv2.INTER_LINEAR); b = cv2.resize(b, (w, h), interpolation=cv2.INTER_LINEAR)
    return a * I + b


def lum(x):
    return 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]


def xoay(a, flip):
    if flip == 3: return a[::-1, ::-1]
    if flip == 5: return np.rot90(a, 1)
    if flip == 6: return np.rot90(a, -1)
    return a


def rua(f, out_dir):
    r = rawpy.imread(f)
    pat = np.array(r.raw_pattern).copy()   # doc truoc: ban nho (half_size) lam mat mau CFA
    flip = r.sizes.flip                     # doc truoc: postprocess(user_flip=0) ghi de gia tri nay
    cam = r.postprocess(output_color=rawpy.ColorSpace.raw, use_camera_wb=True, no_auto_bright=True, gamma=(1, 1),
                        output_bps=16, user_flip=0, demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD,
                        highlight_mode=rawpy.HighlightMode.Blend,
                        fbdd_noise_reduction=rawpy.FBDDNoiseReductionMode.Light,
                        half_size=E('NHO') == '1').astype(np.float32) / 65535    # NHO=1: ban nho xem thu (phan mem)
    H, W, _ = cam.shape
    # 1) bu toi goc theo bang cua chinh may chup
    maps = doc_gainmap(f)
    k_ = 2 if E('NHO') == '1' else 1
    gm = gain_rgb(maps, pat, H * k_, W * k_) if maps else None
    if gm is not None and k_ > 1:
        gm = cv2.resize(gm, (W, H), interpolation=cv2.INTER_AREA)
    if gm is not None:
        cam *= gm
        bu = 'GainMap %.2f-%.2f' % (gm.min(), gm.max())
    else:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        rr = ((xx - W / 2) ** 2 + (yy - H / 2) ** 2) / ((W / 2) ** 2 + (H / 2) ** 2)
        cam *= (1 + 0.12 * rr + 0.10 * rr ** 2)[..., None]; bu = 'uoc luong'
    cam = np.ascontiguousarray(xoay(cam, flip))
    H, W, _ = cam.shape
    # 2) can trang: diem gan trung tinh (it mau, khong toi/chay) tren ca anh, trong so cao o giua
    sm = cv2.resize(cam, (W // 8, H // 8), interpolation=cv2.INTER_AREA).reshape(-1, 3)
    mx = sm.max(1); mn = sm.min(1); L = sm.mean(1)
    chroma = (mx - mn) / np.maximum(mx, 1e-5)
    ok = (mx < 0.92) & (L > np.percentile(L, 40)) & (chroma < np.percentile(chroma, 25))
    if ok.sum() > 200:
        yy, xx = np.mgrid[0:H // 8, 0:W // 8]
        wc = np.exp(-(((xx / (W / 8) - 0.5) ** 2 + (yy / (H / 8) - 0.5) ** 2) / 0.18)).reshape(-1)
        wt = (wc * L)[ok]
        g = (sm[ok] * wt[:, None]).sum(0) / wt.sum()
        wb = g.mean() / g
        wb = np.clip(1 + CAN_TRANG * (wb - 1), 0.6, 1.6)
    else:
        wb = np.ones(3, np.float32)
    cam *= wb.astype(np.float32)
    # 3) sang camera -> sRGB tuyen tinh (ma tran mau cua may)
    M = np.asarray(r.color_matrix, np.float32)[:, :3]
    lin = np.clip(cam.reshape(-1, 3) @ M.T, 0, None).reshape(H, W, 3)
    # 4) keo sang/toi (LR: highlight/white -, shadow/black +) tren mien log, loc giu canh
    Y = np.maximum(lum(lin), 1e-5)
    # phoi sang theo chu the (vung giua): diem sang 97% -> 0.55 tuyen tinh (giap trang sang ma chua chay)
    c = Y[H // 6:H * 5 // 6, W // 6:W * 5 // 6]
    ev = float(np.clip(0.55 / max(np.percentile(c, 97), 1e-4), 0.5, 8.0))
    Lg = np.log2(Y * ev)
    base = guided(Lg, max(H, W) / 30, 0.35)
    det = Lg - base
    tgt = key = np.log2(0.18)
    base2 = tgt + (base - tgt) * (1 - KEO)                          # nen 2 dau ve phia xam trung tinh
    Y2 = np.power(2.0, base2 + det)
    # vai mem cho vung sang (khong cat cung)
    k = 0.70
    Y2 = np.where(Y2 < k, Y2, k + (1 - k) * (1 - np.exp(-(Y2 - k) / (1 - k))))
    g_tone = Y2 / Y
    lin = lin * g_tone[..., None]
    # giu mau o vung qua sang: neu 1 kenh > 1 thi keo ve phia xam thay vi cat lech mau
    Yl = lum(lin)[..., None]; m = lin.max(2, keepdims=True)
    fix = m > 1
    lin = np.where(fix, Yl + (lin - Yl) * np.clip((1 - Yl) / np.maximum(m - Yl, 1e-5), 0, 1), lin)
    lin = np.clip(lin, 0, 1)
    # 5) sRGB gamma
    s = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1 / 2.4) - 0.055).astype(np.float32)
    # 6) diem den/trang theo histogram (nhu keo duong cong toi khi tam giac canh bao vua sang)
    Yd = lum(s)
    lo = min(float(np.percentile(Yd, 0.3)), 0.20); hi = max(float(np.percentile(Yd, 99.6)), 0.70)
    s = np.clip((s - lo) / (hi - lo), 0, 1)
    # 7) tuong phan S nhe + do tuoi
    s = s + 0.25 * (s - 0.5) * s * (1 - s) * 4
    # ep bong nhe (LR: tao them diem o vung toi roi ha xuong) -> den sau lai, trung tinh khong doi
    Ld = np.maximum(lum(s), 1e-5)
    s = s * ((1 - EP_TOI * (1 - Ld) ** 6))[..., None]
    Ld = lum(s)[..., None]; sat = s.max(2, keepdims=True) - s.min(2, keepdims=True)
    s = np.clip(Ld + (s - Ld) * (1 + DO_TUOI * (1 - np.clip(sat * 1.6, 0, 1))), 0, 1)
    # 8) khu nhieu: theo muc day sang thuc te o vung toi (vung toi bi keo len nhieu nhat)
    kn = float(E('KHU_NHIEU', -1))
    dark = Y < np.percentile(Y, 30)
    gain_dark = float(np.median(g_tone[dark])) if dark.any() else 1.0  # gom ca phoi sang
    if kn < 0:
        kn = min(max((np.log2(max(gain_dark, 1e-3)) - 0.8) / 1.2, 0), 1.2)
    if kn > 0:
        u8 = (s * 255 + 0.5).astype(np.uint8)
        u8 = cv2.fastNlMeansDenoisingColored(u8, None, 2.5 + 3 * kn, 5 + 6 * kn, 5, 15)
        s = u8.astype(np.float32) / 255
    # 9) khu suong (ban kinh lon) + ro net (ban kinh vua), loc giu canh -> khong quang; co nguong bo hat
    Yd = lum(s)
    w = 4 * Yd * (1 - Yd)
    big = guided(Yd, max(H, W) / 25, 0.01)
    mid = guided(Yd, max(H, W) / 250, 0.004, s=2)
    dm = Yd - mid
    dm = np.sign(dm) * np.maximum(np.abs(dm) - 0.006, 0)
    Y3 = Yd + 0.5 * KHU_SUONG * (mid - big) * w + 1.2 * RO_NET * dm * w
    if LAM_NET > 0:
        d1 = Y3 - cv2.GaussianBlur(Y3, (0, 0), 1.0)
        d1 = np.sign(d1) * np.maximum(np.abs(d1) - 0.004, 0)
        Y3 = Y3 + LAM_NET * d1
    s = s * (np.clip(Y3, 0, 1) / np.maximum(Yd, 1e-4))[..., None]
    out = (np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)
    if E('LUT'):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import lut as LUT
        out = LUT.apply(out, E('LUT'))
    name = os.path.splitext(os.path.basename(f))[0]
    p = os.path.join(out_dir, name + DUOI + '.jpg')
    Image.fromarray(out).save(p, quality=95, subsampling=0)
    print(name, '|', bu, '| wb', np.round(wb, 3), '| phoi sang %+.2f EV' % np.log2(ev), '| toi day x%.1f' % gain_dark, '| khu nhieu %.2f' % kn)
    return p


if __name__ == '__main__':
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    for f in sys.argv[2:]:
        rua(f, out_dir)
