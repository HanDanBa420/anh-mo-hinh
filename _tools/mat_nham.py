"""VE MAT NHAM (kieu anime) - xoa mat thanh da roi ve lai duong mi nham + bong mi + nep mi.

Cach dung:
  python _tools/mat_nham.py <cau_hinh.json>
  -> _work/anh_dong_<ten>/demo_mat_nham.png (ca anh) + demo_mat_nham_zoom.png (mo / nham canh nhau)
Cau hinh moi mat (them vao 'mat' trong cau_hinh.json cua anh_dong.py):
  mi_tren, tren, duoi : duong cong mat mo (de biet vung can xoa)
  nham: {ngoai: [x,y] khoe duoi mat, trong: [x,y] khoe trong, vong: [x,y] diem keo cong (lom xuong),
         day: do day lon nhat (px), mau: [r,g,b] (mac dinh = mau long mi goc)}
Dung trong code: from mat_nham import chuan_bi, ve_nham
"""
import os, sys, json
import numpy as np
import cv2
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SS = 4  # ve sieu mau cho net muot


def mask_toc(img8):
    """Toc cam/vang (HSV). Tra ve uint8 0/255."""
    hsv = cv2.cvtColor(img8, cv2.COLOR_RGB2HSV)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    m = ((h <= 24) & (s > 140) & (v > 95) & (img8[..., 1] > 30)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    keep = np.zeros(n, bool); keep[1:] = st[1:, 4] >= 400        # chi giu lon toc that, bo dom le
    return (keep[lab] * 255).astype(np.uint8)


def _curve(e, key, xs):
    pts = e[key]
    return np.interp(xs, [p[0] for p in pts], [p[1] for p in pts]).astype(np.float32)


def bezier(p0, p1, p2, n=200):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * np.array(p0) + 2 * (1 - t) * t * np.array(p1) + t ** 2 * np.array(p2)


def chuan_bi(img8, eyes_cfg, hair=None):
    """Tinh truoc cho moi mat: vung xoa, da lap (khuech tan tu vien da), lop net mi nham + bong.
    Tra ve list dict, moi mat co: box, skin (anh da da lap trong box), a_erase, a_line, line_col, shade."""
    img = img8.astype(np.float32)
    H, W = img.shape[:2]
    if hair is None:
        hair = mask_toc(img8)
    hsv_s = cv2.cvtColor(img8, cv2.COLOR_RGB2HSV)[..., 1].astype(int)
    R, G, B = img[..., 0], img[..., 1], img[..., 2]
    skin_like = (R > 190) & (R - G > 25) & (G >= B - 5) & (R - B > 12) & (R - B < 90) & (hsv_s < 110) & (hair == 0)
    out = []
    for e in eyes_cfg:
        n = e["nham"]
        xa, xb = e["tren"][0][0], e["tren"][-1][0]
        xs = np.arange(xa, xb + 1, dtype=np.float32)
        L, Bt = _curve(e, "mi_tren", xs), _curve(e, "duoi", xs)
        # vung xoa: ca mat mo + day mi tren + duong mi duoi (mat nham khong con mi duoi)
        poly = np.array([(x, y - 1) for x, y in zip(xs, L)] + [(x, y + 8) for x, y in zip(xs[::-1], Bt[::-1])], np.int32)
        er = np.zeros((H, W), np.uint8)
        cv2.fillPoly(er, [poly], 255)
        er = cv2.dilate(er, np.ones((7, 7), np.uint8))
        # vung xoa them canh tay (manh mi / net sot) - o day khong tra toc lai
        extra = np.zeros((H, W), np.uint8)
        for pg in n.get("xoa_them", []):
            cv2.fillPoly(extra, [np.array(pg, np.int32)], 255)
        er = np.maximum(er, extra)
        # them pixel long trang con sot ngay sat vung xoa
        whiteish = ((R > 205) & (R - G < 25) & (G > 195)).astype(np.uint8) * 255
        er = np.maximum(er, cv2.dilate(whiteish & cv2.dilate(er, np.ones((15, 15), np.uint8)), np.ones((3, 3), np.uint8)))
        ys, xs_ = np.nonzero(er)
        x0, y0, x1, y1 = xs_.min() - 30, ys.min() - 30, xs_.max() + 31, ys.max() + 31
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        box = (x0, y0, x1, y1)
        lm = er[y0:y1, x0:x1]
        reg = img[y0:y1, x0:x1]

        # --- da lap: khuech tan tu cac pixel da sat vien ---
        sk = skin_like[y0:y1, x0:x1] & (lm == 0)
        pix = reg[sk]
        lum = pix @ np.array([0.3, 0.59, 0.11])
        col = np.median(pix[(lum >= np.percentile(lum, 30)) & (lum <= np.percentile(lum, 80))], 0)
        tmp = reg.copy()
        tmp[~sk & (lm == 0)] = col
        known = (lm == 0)[..., None]
        fill = np.where(known, tmp, col).astype(np.float32)
        for _ in range(400):
            fill = cv2.GaussianBlur(fill, (0, 0), 3)
            fill = np.where(known, tmp, fill)
        skin = fill

        # --- mau net: mau long mi goc (pixel toi nhat trong day mi tren) ---
        if "mau" in n:
            lc = np.array(n["mau"], np.float32)
        else:
            band = np.zeros((H, W), np.uint8)
            T = _curve(e, "tren", xs)
            cv2.fillPoly(band, [np.array([(x, y) for x, y in zip(xs, L)] + [(x, y) for x, y in zip(xs[::-1], T[::-1])], np.int32)], 255)
            bp = img[(band > 0) & (hair == 0)]
            bl = bp @ np.array([0.3, 0.59, 0.11])
            lc = np.median(bp[bl <= np.percentile(bl, 25)], 0)

        # --- duong mi nham: bezier lom xuong, day o giua-duoi mat, mong o khoe trong, moc o duoi mat ---
        pts = bezier(n["ngoai"], n["vong"], n["trong"])          # tu khoe ngoai -> khoe trong
        t = np.linspace(0, 1, len(pts))
        day = n.get("day", 5.0)
        width = day * (0.55 + 0.45 * np.sin(np.pi * np.clip(t * 1.25, 0, 1))) * np.clip((1 - t) / 0.18, 0, 1) ** 0.7
        width = np.maximum(width, 0.6)
        w_, h_ = (x1 - x0) * SS, (y1 - y0) * SS
        ml = Image.new("L", (w_, h_), 0)
        d = ImageDraw.Draw(ml)
        P = [((x - x0) * SS, (y - y0) * SS) for x, y in pts]
        for i in range(len(P) - 1):
            r = width[i] * SS / 2
            d.line([P[i], P[i + 1]], fill=255, width=max(1, int(2 * r)))
            d.ellipse([P[i][0] - r, P[i][1] - r, P[i][0] + r, P[i][1] + r], fill=255)
        # moc long mi o khoe ngoai: 2 net ngan cheo xuong-ra ngoai
        ox, oy = n["ngoai"]
        hx = np.sign(n["ngoai"][0] - n["trong"][0])               # huong ra ngoai
        tan = np.array(pts[3]) - np.array(pts[0]); tan /= np.linalg.norm(tan) + 1e-6
        for k, (ln, ang, wd) in enumerate([(9, 0.55, 2.6), (7, 1.0, 2.0)]):
            base = np.array(pts[int(len(pts) * (0.04 + 0.07 * k))])
            dirv = np.array([hx * np.cos(ang), np.sin(ang)])
            tip = base + dirv * ln
            for j in range(12):
                q = base + (tip - base) * j / 11
                r = wd * (1 - j / 12) * SS / 2 + 0.3 * SS
                qx, qy = (q[0] - x0) * SS, (q[1] - y0) * SS
                d.ellipse([qx - r, qy - r, qx + r, qy + r], fill=255)
        a_line = np.array(ml.resize((x1 - x0, y1 - y0), Image.LANCZOS)).astype(np.float32) / 255
        a_line = cv2.GaussianBlur(a_line, (0, 0), 0.6)            # mem nhu net goc

        # --- bong mi: toi nhe ngay tren duong mi, nhat dan len tren (khoi mi cong) ---
        dist_line = cv2.distanceTransform((a_line < 0.3).astype(np.uint8), cv2.DIST_L2, 5)
        cy = np.interp(np.arange(x0, x1), pts[::-1, 0] if pts[0, 0] > pts[-1, 0] else pts[:, 0],
                       pts[::-1, 1] if pts[0, 0] > pts[-1, 0] else pts[:, 1])
        Yg = np.arange(y0, y1)[:, None].astype(np.float32)
        above = Yg < cy[None, :]
        shade = np.exp(-dist_line / 9.0) * above * 0.13
        # nep mi: duong mo song song phia tren, theo duong mi tren cu ha xuong 30%
        T = _curve(e, "tren", xs)
        crease = L + 0.3 * (T - L) + 3
        u = (xs - xs[0]) / (xs[-1] - xs[0])
        cw = np.abs(np.sin(np.pi * u)) ** 1.5
        a_cr = np.zeros((y1 - y0, x1 - x0), np.float32)
        for x, yv, wv in zip(xs, crease, cw):
            xi = int(x) - x0
            if 0 <= xi < x1 - x0:
                a_cr[:, xi] = np.exp(-((Yg[:, 0] - yv) ** 2) / (2 * 1.0 ** 2)) * wv * 0.35
        a_cr = cv2.GaussianBlur(a_cr, (0, 0), 0.6)
        core = cv2.erode(lm, np.ones((7, 7), np.uint8)).astype(np.float32) / 255
        erase = np.maximum(cv2.GaussianBlur(lm.astype(np.float32) / 255, (0, 0), 3.5), core)
        shade *= erase
        out.append(dict(box=box, skin=skin, a_erase=erase, a_line=a_line, a_cr=a_cr * erase,
                        line_col=lc, shade=shade,
                        hair=(cv2.dilate(hair[y0:y1, x0:x1], np.ones((3, 3), np.uint8)) > 0) & (extra[y0:y1, x0:x1] == 0)))   # toc + net vien
        print("mat: mau da", np.round(col), "mau mi", np.round(lc))
    return out


def ve_nham(frame, prep, keep_hair_from=None):
    """Ve mat nham len frame (float RGB). Toc nam tren mat lay lai tu keep_hair_from (mac dinh = frame goc)."""
    out = frame.copy()
    src_h = frame if keep_hair_from is None else keep_hair_from
    for p in prep:
        x0, y0, x1, y1 = p["box"]
        reg = out[y0:y1, x0:x1]
        a = p["a_erase"][..., None]
        skin = p["skin"] * (1 - p["shade"][..., None])
        reg = reg * (1 - a) + skin * a
        crc = np.array([165, 105, 85], np.float32)
        reg = reg * (1 - p["a_cr"][..., None]) + crc * p["a_cr"][..., None]
        al = p["a_line"][..., None]
        reg = reg * (1 - al) + p["line_col"] * al
        hm = cv2.GaussianBlur(p["hair"].astype(np.float32), (0, 0), 1.2)[..., None]
        reg = reg * (1 - hm) + src_h[y0:y1, x0:x1] * hm
        out[y0:y1, x0:x1] = reg
    return out


if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1], encoding="utf8"))
    src = cfg["anh"] if os.path.isabs(cfg["anh"]) else os.path.join(ROOT, cfg["anh"])
    img8 = np.asarray(Image.open(src).convert("RGB")).copy()
    prep = chuan_bi(img8, cfg["mat"])
    res = ve_nham(img8.astype(np.float32), prep)
    wd = os.path.join(ROOT, "_work", "anh_dong_" + cfg["ten"])
    os.makedirs(wd, exist_ok=True)
    r8 = np.clip(res, 0, 255).astype(np.uint8)
    Image.fromarray(r8).save(os.path.join(wd, "demo_mat_nham.png"))
    x0 = min(p["box"][0] for p in prep); y0 = min(p["box"][1] for p in prep)
    x1 = max(p["box"][2] for p in prep); y1 = max(p["box"][3] for p in prep)
    z = lambda a: cv2.resize(a[y0:y1, x0:x1], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    Image.fromarray(np.vstack([z(img8), z(r8)])).save(os.path.join(wd, "demo_mat_nham_zoom.png"))
    print("xong:", os.path.join(wd, "demo_mat_nham_zoom.png"))
