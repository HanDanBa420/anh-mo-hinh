"""Lam mo hau canh (do sau truong anh), lam toi moi truong, den spotlight cheo trai->phai,
tang net / tuong phan / chi tiet chat lieu tren mo hinh. Giu mau goc cua mo hinh.

    python spotlight.py <anh> <alpha.npy hoac _mat_na.png> <ra.jpg> [--chan Y] [--mo 0.4] [--toi 0.42] [--den 1.0] [--net 1.0]

alpha: mat na mo hinh (.npy float 0..1, hoac PNG tu tach_nen.py: ket qua/tach nen/<ten>_mat_na.png).
--chan : toa do y (pixel) cua chan mo hinh = mat phang net (san quanh chan giu net).
"""
import argparse
import numpy as np
import cv2
from PIL import Image, ImageOps


def masked_blur(img, w, sigma, scale):
    """Lam mo chi lay mau nen (khong lem mau mo hinh vao nen)."""
    h, wd = w.shape
    s_img = cv2.resize(img * w[..., None], (wd // scale, h // scale), interpolation=cv2.INTER_AREA)
    s_w = cv2.resize(w, (wd // scale, h // scale), interpolation=cv2.INTER_AREA)
    sg = sigma / scale
    b = cv2.GaussianBlur(s_img, (0, 0), sg)
    bw = cv2.GaussianBlur(s_w, (0, 0), sg)[..., None]
    out = b / np.maximum(bw, 1e-3)
    return cv2.resize(out, (wd, h), interpolation=cv2.INTER_CUBIC)


def luma(x):
    return x[..., 0] * 0.2126 + x[..., 1] * 0.7152 + x[..., 2] * 0.0722


def lam(I, A, mo=0.4, toi=0.42, den=1.0, goc_den=24, sang=0.45, bong=0.30, net=1.0, khu_nhieu=2.5, chan=None, tam=None):
    """I: RGB 0..1, A: mat na mo hinh 0..1. tam: (x, y) ti le = cho den roi vao (mac dinh nguc mo hinh)."""
    H, W = I.shape[:2]
    A = cv2.GaussianBlur(A, (0, 0), 0.8)                   # vien muot, khong rang cua
    ys, xs = np.where(A > 0.5)
    if not len(ys):
        raise ValueError("Không thấy mô hình trong ảnh này")
    top, bot = ys.min(), ys.max()
    cx = float(np.median(xs))
    chan = chan if chan else bot
    hgt = bot - top
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)

    # ---------------- 1. do sau truong anh: nen sau mo hinh mo manh, san quanh chan net
    d = np.clip((chan - 0.12 * hgt - Y) / (0.45 * hgt), 0, 1)       # phia sau (cao hon chan)
    d = np.maximum(d, np.clip((Y - chan - 0.05 * hgt) / (0.35 * hgt), 0, 1) * 0.45)  # tien canh
    d = d ** 0.8 * mo
    wbg = np.clip(1 - A * 1.2, 0, 1)
    levels = [(0, None), (5, 2), (14, 4), (32, 8), (60, 8)]
    stack = [I]
    for sg, sc in levels[1:]:
        stack.append(masked_blur(I, wbg, sg * W / 3072, sc))
    pos = d * (len(stack) - 1)
    i0 = np.clip(np.floor(pos).astype(int), 0, len(stack) - 2)
    f = (pos - i0)[..., None]
    bg = np.zeros_like(I)
    for k in range(len(stack) - 1):
        m = (i0 == k)[..., None]
        bg += m * (stack[k] * (1 - f) + stack[k + 1] * f)

    # ---------------- 2. spotlight: nguon tren-trai ngoai khung, chieu cheo xuong mo hinh
    # huong den: tu trai sang phai, nghieng xuong ~24 do (goc --goc_den)
    tgt = np.array([cx, top + 0.42 * hgt])
    if tam is not None:                                     # nguoi dung bam cho muon roi den
        tgt = np.array([min(max(tam[0] * W, 0), W - 1), min(max(tam[1] * H, 0), H - 1)])
    gr = np.radians(goc_den)
    dv = np.array([np.cos(gr), np.sin(gr)])
    src = tgt - dv * 1.3 * W
    vx, vy = X - src[0], Y - src[1]
    along = vx * dv[0] + vy * dv[1]
    perp = np.abs(vx * dv[1] - vy * dv[0])
    ang = perp / np.maximum(along, 1)                      # tan goc lech khoi truc den
    cone = np.exp(-(ang / 0.22) ** 2)                      # chum den mem
    fall = np.clip(along / np.linalg.norm(tgt - src), 0.3, 2) ** -0.6
    L = cone * fall
    L = L / L[int(tgt[1]), int(tgt[0])]
    # vung sang tren san quanh chan
    pool = np.exp(-(((X - cx) / (0.55 * hgt)) ** 2 + ((Y - chan) / (0.12 * hgt)) ** 2))

    # nen: toi di, chi con sang trong chum den + vung san
    vig = 1 - 0.35 * np.clip(np.sqrt(((X - cx) / W) ** 2 + ((Y - tgt[1]) / H) ** 2) / 0.6, 0, 1) ** 2
    g_bg = toi * vig + den * (0.45 * L + 0.35 * pool)
    g_bg = np.clip(g_bg, 0.12, 1.05)
    bgo = bg * g_bg[..., None]
    # hat bui trong chum den (rat nhe, trung tinh hoi am)
    haze = (cone * np.clip(1 - along / (np.linalg.norm(tgt - src) * 1.6), 0, 1)) * 0.06 * den
    bgo += haze[..., None] * np.array([1.0, 0.97, 0.92], np.float32)

    # ---------------- 3. mo hinh: chieu sang theo huong den (trai-tren sang, phai-duoi toi)
    fw = float(np.percentile(xs, 95) - np.percentile(xs, 5))
    proj = (X - tgt[0]) / (0.5 * fw) * dv[0] + (Y - tgt[1]) / (0.5 * hgt) * dv[1]   # <0 phia den chieu, >0 phia khuat
    p = np.tanh(proj * 1.8)
    g_fg = 1.0 + den * np.where(p < 0, -sang * p, -bong * p)
    # khu vien mau nen cu o mep (toc, ngon tay): uoc luong mau that F tu I = A*F + (1-A)*B
    Bc = masked_blur(I, (A < 0.05).astype(np.float32), 10 * W / 3072, 2)
    Ae = np.maximum(A, 0.5)[..., None]                     # khong khuech dai nhieu o mep
    F = np.clip(Bc + (I - Bc) / Ae, 0, 1)
    edge = ((A > 0.01) & (A < 0.97))[..., None]
    fg = np.where(edge, F, I)
    if khu_nhieu > 0:                                   # khu hat truoc khi tang chi tiet
        u8 = (np.clip(fg, 0, 1) * 255 + 0.5).astype(np.uint8)
        fg = cv2.fastNlMeansDenoisingColored(u8, None, khu_nhieu, khu_nhieu, 5, 15).astype(np.float32) / 255
    # chi tiet chat lieu: tuong phan cuc bo + net 2 tang, tinh tren do sang roi nhan ty le de giu mau
    # (lam mo chi lay mau tren mo hinh -> khong ra quang sang/toi quanh vien)
    Ly = luma(fg) + 1e-4
    Am = np.clip(A, 0, 1)

    def mblur(x, sg):
        return cv2.GaussianBlur(x * Am, (0, 0), sg) / np.maximum(cv2.GaussianBlur(Am, (0, 0), sg), 1e-3)
    big = mblur(Ly, 22 * W / 3072)
    mid = mblur(Ly, 3.0 * W / 3072)
    fine = cv2.GaussianBlur(Ly, (0, 0), 1.2 * W / 3072)
    s = net
    md = fine - mid
    md = np.sign(md) * np.maximum(np.abs(md) - 0.006, 0)   # bo dao dong nho (hat) - chi giu chi tiet that
    det = 0.28 * s * (Ly - big) + 0.55 * s * md
    det = np.tanh(det / 0.08) * 0.08                       # chan vien trang/den qua da
    L2 = np.clip(Ly + det, 0, 1)
    # S-curve nhe cho tuong phan
    L2 = L2 + 0.18 * s * (L2 - 0.5) * (1 - np.abs(2 * L2 - 1))
    fg = fg * (L2 / Ly)[..., None]
    fg = fg * g_fg[..., None]
    # nen vung sang: khong cho trang tap de bi chay
    lf = luma(fg)
    over = np.clip((lf - 0.85) / 0.4, 0, 1)
    fg = fg / (1 + over[..., None] * (lf[..., None] - 0.85))

    # ---------------- 4. ghep
    Af = A[..., None]
    out = fg * Af + bgo * (1 - Af)
    out = np.clip(out, 0, 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("anh"); ap.add_argument("alpha", help="file mat na, hoac chung = kho mat na dung chung"); ap.add_argument("ra")
    ap.add_argument("--chan", type=float, default=None)
    ap.add_argument("--mo", type=float, default=0.4, help="do mo hau canh (nguoi dung thich 0.2-0.4; 1.0 la qua tay)")
    ap.add_argument("--toi", type=float, default=0.42, help="do sang nen con lai (0..1)")
    ap.add_argument("--den", type=float, default=1.0, help="cuong do spotlight")
    ap.add_argument("--goc_den", type=float, default=24, help="goc nghieng chum den (do, 0 = ngang tu trai)")
    ap.add_argument("--sang", type=float, default=0.45, help="phia duoc chieu sang them (0.2 = +20%%)")
    ap.add_argument("--bong", type=float, default=0.30, help="phia khuat toi di (0.2 = -20%%)")
    ap.add_argument("--net", type=float, default=1.0, help="tuong phan cuc bo + chi tiet chat lieu (khong lam net tan cao)")
    ap.add_argument("--khu_nhieu", type=float, default=2.5, help="khu nhieu mo hinh (NLMeans h), 0 = tat")
    ap.add_argument("--vung_file", default="", help="json cac cho nguoi dung bam sua / cho roi den")
    ap.add_argument("--them", default="", help="json cac thanh chinh them, xem chinh_them.py")
    a_ = ap.parse_args(); import chinh_them as CT; them = CT.sach(a_.them)

    img = ImageOps.exif_transpose(Image.open(a_.anh)).convert("RGB")
    I = np.asarray(img).astype(np.float32) / 255
    H, W = I.shape[:2]
    if a_.alpha == "chung":
        import mat_na_chu
        A = np.asarray(mat_na_chu.chung(a_.anh, (W, H)), np.float32) / 255
    elif a_.alpha.lower().endswith(".npy"):
        A = np.clip(np.load(a_.alpha).astype(np.float32), 0, 1)
    else:                                                   # _mat_na.png / .png RGBA tu tach_nen.py
        m = np.asarray(Image.open(a_.alpha))
        A = (m[..., 3] if m.ndim == 3 and m.shape[2] == 4 else (m if m.ndim == 2 else m[..., 0])).astype(np.float32) / 255
        if A.shape != (H, W):
            A = cv2.resize(A, (W, H), interpolation=cv2.INTER_LINEAR)
    tam = None
    if a_.vung_file:
        import json, xem_cc
        V = json.load(open(a_.vung_file, encoding="utf-8")); A = xem_cc.sua_mat_na(A, V)[0]; tam = xem_cc.diem_den(V)
    out = lam(I, A, a_.mo, a_.toi, them.get("den", a_.den), a_.goc_den, a_.sang, a_.bong, a_.net, a_.khu_nhieu, a_.chan, tam)
    out = CT.ca_anh(CT.tren_anh(out, A, them) * 255, them)
    Image.fromarray(np.clip(out + (0.5 if out.dtype != np.uint8 else 0), 0, 255).astype(np.uint8)).save(a_.ra, quality=95, subsampling=0)
    print("xong", a_.ra)


if __name__ == "__main__":
    main()
