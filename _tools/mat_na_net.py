"""Mat na mo hinh do phan giai goc: BiRefNet chay 1 lan toan anh (lay bo cuc) roi chay tung o 1024 px
(lay mep chi tiet: ngon toc, ngon tay, khe giua lon toc), ghep mem cac o.
- O nao lech nhieu so voi mat na toan anh (AI nhin thieu boi canh -> bo sot ca mang) thi bo.
- Mep (trong ~150 px quanh vien) lay theo o chi tiet; ben trong than lay theo mat na toan anh.

    python mat_na_net.py <anh> <ra.npy> [thu muc luu/doc lai cac o]
"""
import sys, os, time
import numpy as np, cv2
from PIL import Image, ImageOps


def _remove(img, s):
    from rembg import remove
    return np.asarray(remove(img, session=s, only_mask=True)).astype(np.float32) / 255


def _fill(I, w, sigmas=(4, 10, 25, 60)):
    """Mau trung binh lan can lay tu cac diem co trong so w (lay sigma nho nhat du du lieu)."""
    out = np.zeros_like(I); done = np.zeros(w.shape, bool)
    for sg in sigmas:
        num = cv2.GaussianBlur(I * w[..., None], (0, 0), sg)
        den = cv2.GaussianBlur(w, (0, 0), sg)
        ok = (den > 0.08) & ~done
        out[ok] = num[ok] / den[ok][:, None]; done |= ok
    if (~done).any():
        out[~done] = (num / np.maximum(den, 1e-6)[..., None])[~done]
    return out


def tinh_vien(img, a, rong=12):
    """Tinh lai alpha o vung mep theo mau: I = a*F + (1-a)*B, F/B uoc luong tu diem chac chan lan can.
    Cat duoc khe nen lot giua cac lon toc, giu ngon toc mem."""
    I = np.asarray(img).astype(np.float32) / 255
    fg = cv2.erode((a > 0.97).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
    bg = cv2.erode((a < 0.03).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
    band = cv2.dilate(((a > 0.03) & (a < 0.97)).astype(np.uint8), np.ones((2 * rong + 1, 2 * rong + 1), np.uint8)) > 0
    band &= ~(fg > 0) | (a < 0.97)
    F = _fill(I, fg); B = _fill(I, bg)
    d = F - B
    n2 = (d * d).sum(-1)
    est = np.clip(((I - B) * d).sum(-1) / np.maximum(n2, 1e-4), 0, 1)
    conf = np.clip((np.sqrt(n2) - 0.04) / 0.10, 0, 1)
    out = a.copy()
    m = band & (a > 0.03) & (a < 0.97)
    out[m] = (a + conf * (est - a))[m]
    return out


def mat_na(img, o=1024, buoc=768, log=print, luu=None, vien=150):
    s = None
    W, H = img.size
    gp = os.path.join(luu, "toan_anh.png") if luu else None
    if gp and os.path.exists(gp):
        g = cv2.imread(gp, 0).astype(np.float32) / 255
    else:
        from rembg import new_session
        s = new_session("birefnet-general")
        g = _remove(img, s)
        if gp: cv2.imwrite(gp, (g * 255).astype(np.uint8))
    ys, xs = np.where(g > 0.3)
    pad = 120
    x0, x1 = max(0, xs.min() - pad), min(W, xs.max() + pad)
    y0, y1 = max(0, ys.min() - pad), min(H, ys.max() + pad)
    acc = np.zeros((H, W), np.float32); wsum = np.zeros((H, W), np.float32)
    ramp = np.minimum(np.arange(o) + 1, o - np.arange(o)).astype(np.float32)
    ramp = np.clip(ramp / 160, 0.02, 1)
    wt = (ramp[:, None] * ramp[None, :]) ** 4          # uu tien o nhin diem do gan tam nhat
    xs_ = sorted(set(min(v, W - o) for v in list(range(x0, max(x0 + 1, x1 - o + 1), buoc)) + [max(0, x1 - o)]))
    ys_ = sorted(set(min(v, H - o) for v in list(range(y0, max(y0 + 1, y1 - o + 1), buoc)) + [max(0, y1 - o)]))
    dung = bo = 0
    for ty in ys_:
        for tx in xs_:
            gt = g[ty:ty + o, tx:tx + o]
            if (gt > 0.5).mean() < 0.02:
                continue
            p = os.path.join(luu, f"o_{tx}_{ty}.png") if luu else None
            if p and os.path.exists(p):
                m = cv2.imread(p, 0).astype(np.float32) / 255
            else:
                if s is None:
                    from rembg import new_session
                    s = new_session("birefnet-general")
                m = _remove(img.crop((tx, ty, tx + o, ty + o)), s)
                if p: cv2.imwrite(p, (m * 255).astype(np.uint8))
            mb, gb = m > 0.5, gt > 0.5
            iou = (mb & gb).sum() / max(1, (mb | gb).sum())
            mo_ho = ((m > 0.15) & (m < 0.85)).mean()
            if iou < 0.9 or mo_ho > 0.03:
                bo += 1
                log(f"  bo o ({tx},{ty}) iou={iou:.2f} mo_ho={mo_ho:.3f}")
                continue
            acc[ty:ty + o, tx:tx + o] += m * wt; wsum[ty:ty + o, tx:tx + o] += wt
            dung += 1
    log(f"{dung} o dung, {bo} o bo")
    t = np.where(wsum > 0.05, acc / np.maximum(wsum, 1e-6), g)
    # chi tin o chi tiet o gan vien; ben trong / ngoai xa theo toan anh
    gb = (g > 0.5).astype(np.uint8)
    d_in = cv2.distanceTransform(gb, cv2.DIST_L2, 5)
    d_out = cv2.distanceTransform(1 - gb, cv2.DIST_L2, 5)
    d = np.where(gb > 0, d_in, d_out)
    w = np.clip((vien - d) / 20, 0, 1)
    a = t * w + g * (1 - w)
    # bo dom roi rac xa than chinh
    nlab, lab, st, _ = cv2.connectedComponentsWithStats((a > 0.5).astype(np.uint8))
    if nlab > 2:
        big = st[1:, cv2.CC_STAT_AREA].max()
        keep = np.r_[False, st[1:, cv2.CC_STAT_AREA] > big * 0.01]
        a = a * (cv2.dilate(keep[lab].astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
    a = tinh_vien(img, np.clip(a, 0, 1))
    return np.clip(a, 0, 1)


if __name__ == "__main__":
    t = time.time()
    img = ImageOps.exif_transpose(Image.open(sys.argv[1])).convert("RGB")
    luu = sys.argv[3] if len(sys.argv) > 3 else None
    if luu: os.makedirs(luu, exist_ok=True)
    a = mat_na(img, luu=luu)
    np.save(sys.argv[2], a.astype(np.float16))
    print("xong", round(time.time() - t), "giay")
