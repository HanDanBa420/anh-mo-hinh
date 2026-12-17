"""Mat na mo hinh do phan giai goc: BiRefNet chay 1 lan toan anh (lay bo cuc) roi chay tung o 1024 px
(lay mep chi tiet: ngon toc, ngon tay, khe giua lon toc), ghep mem cac o.
- O nao ra toan nhieu, hoac bo sot ca mang mo hinh sau trong than (AI nhin thieu boi canh) thi bo.
- O lech bo cuc (nhin nham vat o nen, vd Gundam phia sau, la chu the) chi duoc dung de KHOET (bo quang mo,
  khe nen), khong duoc THEM vao mat na.
- Mep (trong ~150 px quanh vien) lay theo o chi tiet; ben trong than / ngoai xa theo mat na toan anh.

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
    acc = np.zeros((H, W), np.float32); wsum = np.zeros((H, W), np.float32)      # o "chuan": duoc them + khoet
    acc2 = np.zeros((H, W), np.float32); wsum2 = np.zeros((H, W), np.float32)    # moi o dung: chi duoc khoet
    ramp = np.minimum(np.arange(o) + 1, o - np.arange(o)).astype(np.float32)
    ramp = np.clip(ramp / 160, 0.02, 1)
    wt = (ramp[:, None] * ramp[None, :]) ** 4          # uu tien o nhin diem do gan tam nhat
    gb = (g > 0.5).astype(np.uint8)
    d_in = cv2.distanceTransform(gb, cv2.DIST_L2, 5)
    xs_ = sorted(set(min(v, W - o) for v in list(range(x0, max(x0 + 1, x1 - o + 1), buoc)) + [max(0, x1 - o)]))
    ys_ = sorted(set(min(v, H - o) for v in list(range(y0, max(y0 + 1, y1 - o + 1), buoc)) + [max(0, y1 - o)]))
    dung = bo = khoet = 0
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
            mb, gb_ = m > 0.5, gt > 0.5
            iou = (mb & gb_).sum() / max(1, (mb | gb_).sum())
            mo_ho = ((m > 0.15) & (m < 0.85)).mean()
            sau = (gt > 0.9) & (d_in[ty:ty + o, tx:tx + o] > 40)
            thieu_sau = ((m < 0.1) & sau).sum() / max(1, sau.sum())
            if mo_ho > 0.25 or thieu_sau > 0.2:        # ra toan nhieu / bo sot ca mang mo hinh -> bo han
                bo += 1
                log(f"  bo o ({tx},{ty}) thieu_sau={thieu_sau:.2f} mo_ho={mo_ho:.3f}")
                continue
            acc2[ty:ty + o, tx:tx + o] += m * wt; wsum2[ty:ty + o, tx:tx + o] += wt
            if iou >= 0.9 and mo_ho <= 0.03:           # o khop bo cuc -> tin ca phan them ra ngoai
                acc[ty:ty + o, tx:tx + o] += m * wt; wsum[ty:ty + o, tx:tx + o] += wt
                dung += 1
            else:                                       # o nhin nham vat o nen la chu the -> chi dung de khoet
                khoet += 1
                log(f"  o ({tx},{ty}) chi khoet: iou={iou:.2f} mo_ho={mo_ho:.3f}")
    log(f"{dung} o dung, {khoet} o chi khoet, {bo} o bo")
    # chi tin o chi tiet o gan vien (+-vien px); ben trong / ngoai xa theo toan anh
    d_out = cv2.distanceTransform(1 - gb, cv2.DIST_L2, 5)
    d = np.where(gb > 0, d_in, d_out)
    w = np.clip((vien - d) / 20, 0, 1)
    k = 0.03                                            # het o -> chuyen mem ve mat na toan anh (khong cat thang bac thang)
    t = (acc + k * g) / (wsum + k)
    a = t * w + g * (1 - w)
    t2 = (acc2 + k * a) / (wsum2 + k)
    khoet = np.clip(a - (t2 * w + a * (1 - w)), 0, 1)
    # o "long" chi khoet mang nho sat vien (quang mo, khe nen) nam tron trong vung o nhin ro. Bo qua mang:
    # - an sau vao than (cham gioi han vien) -> khong thi cat ra vet vong cung giua khoi giap
    # - lan ra ria o (o nhin thieu boi canh) -> khong thi cat ra duong thang / vet khuyet theo mep o
    nl, lab_, st, _ = cv2.connectedComponentsWithStats((khoet > 0.25).astype(np.uint8))
    if nl > 1:
        sau = np.zeros(nl, np.float32)
        np.maximum.at(sau, lab_.ravel(), (d_in * (gb > 0)).ravel())
        ria = np.bincount(lab_.ravel(), (wsum2 < 0.3).ravel().astype(np.float64), nl) / np.maximum(st[:, 4], 1)
        bo_ = (sau > vien - 30) | (ria > 0.05)
        bo_[0] = False
        if bo_.any():
            m_bo = cv2.dilate(bo_[lab_].astype(np.uint8), np.ones((15, 15), np.uint8))
            khoet = khoet * (1 - cv2.GaussianBlur(m_bo.astype(np.float32), (0, 0), 4))
            log(f"  bo {int(bo_.sum())} mang khoet an sau / lan ra ria o")
    a = a - khoet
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
