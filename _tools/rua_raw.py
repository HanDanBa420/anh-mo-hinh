import rawpy, numpy as np, sys, os, cv2
from PIL import Image, ImageFilter
out_dir = sys.argv[1]
KHU_SUONG = float(os.environ.get('KHU_SUONG', 0.6))
LAM_NET = float(os.environ.get('LAM_NET', 0.9))
DUOI = os.environ.get('DUOI', '_rua_raw')
for f in sys.argv[2:]:
    r = rawpy.imread(f)
    lin = r.postprocess(use_camera_wb=True, no_auto_bright=True, gamma=(1, 1), output_bps=16,
                        demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD, fbdd_noise_reduction=rawpy.FBDDNoiseReductionMode.Light)
    a = lin.astype(np.float32) / 65535
    H, W, _ = a.shape
    # 1) bu toi 4 goc (ong kinh dien thoai)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = ((xx - W/2)**2 + (yy - H/2)**2) / ((W/2)**2 + (H/2)**2)
    a *= (1 + 0.12*rr + 0.10*rr**2)[..., None]   # bu nhe, giu toi goc cho mat tap trung vao mo hinh
    # 2) can trang theo giap trang (vung giua, sang, it mau)
    c = a[H//6:H*5//6, W//6:W*5//6].reshape(-1, 3)
    lum = c.mean(1); sat = (c.max(1) - c.min(1)) / (c.max(1) + 1e-6)
    m = (lum > np.percentile(lum, 85)) & (sat < 0.25) & (c.max(1) < 0.95)
    g = c[m].mean(0); wb = g.mean() / g
    wb = 1 + 0.7*(wb - 1)            # chinh 70%, giu chut khong khi phong
    wb *= np.array([1.02, 1.0, 0.98])  # am nhe 1 chut
    a *= wb
    # 3) phoi sang: dua giap trang len ~0.62 tuyen tinh
    Lc = a[H//6:H*5//6, W//6:W*5//6].mean(2)
    ev = 0.62 / np.percentile(Lc, 97)
    a *= ev
    # 4) duong cong: vai mem giu chi tiet vung sang
    def tone(x):
        k = 0.8
        return np.where(x < k, x, k + (1-k)*(1 - np.exp(-(x-k)/(1-k))))
    a = tone(np.clip(a, 0, None))
    # 4b) diem den: ha nen bi mo suong
    bp = np.percentile(a.mean(2), 2.0)
    a = np.clip((a - bp)/(1 - bp), 0, None)
    # 5) sRGB gamma
    s = np.where(a <= 0.0031308, 12.92*a, 1.055*np.power(np.clip(a, 0, 1), 1/2.4) - 0.055)
    # 6) tuong phan S nhe
    x = np.clip(s, 0, 1); s = x + 0.35*(x - 0.5)*x*(1 - x)*4*0.5   # S-curve
    # 7) vibrance: tang mau o vung it mau hon
    L = s.mean(2, keepdims=True); sat = (s.max(2, keepdims=True) - s.min(2, keepdims=True))
    amt = 0.30*(1 - np.clip(sat, 0, 1))
    s = L + (s - L)*(1 + amt)
    s = np.clip(s, 0, 1).astype(np.float32)
    # 7b) khu nhieu: manh theo muc day sang (anh chup toi day sang nhieu thi hat nhieu ro)
    kn = float(os.environ.get('KHU_NHIEU', -1))
    if kn < 0:
        kn = min(max((np.log2(ev) - 0.6) / 1.0, 0), 1.2)     # ~0 khi day <0.6 EV, ~1 khi day 1.6 EV
    if kn > 0:
        u8 = (s * 255 + 0.5).astype(np.uint8)
        u8 = cv2.fastNlMeansDenoisingColored(u8, None, 3 + 4 * kn, 6 + 6 * kn, 5, 15)
        s = u8.astype(np.float32) / 255
    # 8) khu suong: tuong phan cuc bo tren do sang (ban kinh lon), manh o vung trung tinh
    Y = 0.299*s[..., 0] + 0.587*s[..., 1] + 0.114*s[..., 2]
    R = max(H, W) / 60.0
    Yb = cv2.GaussianBlur(Y, (0, 0), R)
    w = 4*Y*(1 - Y)                       # it tac dong o vung qua sang/qua toi
    Y2 = Y + KHU_SUONG*(Y - Yb)*w
    # 9) lam net 2 tang tren do sang (khong lam net mau -> khong nhieu mau)
    d1 = Y2 - cv2.GaussianBlur(Y2, (0, 0), 1.0)
    d2 = Y2 - cv2.GaussianBlur(Y2, (0, 0), 3.0)
    d1 = np.sign(d1)*np.maximum(np.abs(d1) - 0.004, 0)   # nguong: bo qua nhieu nho
    Y3 = Y2 + LAM_NET*1.0*d1 + LAM_NET*0.5*d2
    s = s * (np.clip(Y3, 0, 1) / np.maximum(Y, 1e-4))[..., None]
    img = Image.fromarray((np.clip(s, 0, 1)*255 + 0.5).astype(np.uint8))
    if os.environ.get('LUT'):
        import lut as LUT
        img = Image.fromarray(LUT.apply(np.asarray(img), os.environ['LUT']))
    name = os.path.basename(f)[:-4]
    img.save(os.path.join(out_dir, name + DUOI + '.jpg'), quality=95, subsampling=0)
    print(name, 'wb', np.round(wb, 3), 'ev x%.2f (%.2f EV)' % (ev, np.log2(ev)), 'khu nhieu %.2f' % kn)
