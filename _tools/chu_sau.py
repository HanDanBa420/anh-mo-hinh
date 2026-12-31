"""Chen chu lon SAU mo hinh (kieu poster Douyin): chu nam sau mo hinh, chu nao de len nguoi mo hinh
thi chi con vien trang (outline) - giong anh mau TOKIWA KAZUNE.

Cach dung:
    python chu_sau.py <anh> "TOKIWA|KAZUNE" [--phu "RA-02"] [--bo_cuc tu_dong|cheo|tren|giua|doc] [--mau #1e88e5|tu_dong]
                      [--font bodoni|bodoni_dam|times|impact|bahn|elephant|<duong dan .ttf>] [--ra <file>]
    Dau | de ngat dong.

Trong code:  render(img_rgb, mask, lines, phu, bo_cuc, mau, font) -> PIL.Image
             cutout(img) -> mask 0..1 (rembg isnet-anime, chay tren may)
"""
import os, sys, argparse, colorsys
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

FD = r"C:\Windows\Fonts"
FONTS = {
    "bodoni": "BOD_BLAR.TTF",      # Bodoni MT Black - giong anh mau nhat
    "bodoni_dam": "BOD_B.TTF",
    "times": "timesbd.ttf",        # co dau tieng Viet
    "impact": "impact.ttf",
    "bahn": "bahnschrift.ttf",
    "elephant": "ELEPHNT.TTF",
}
VN_FALLBACK = "timesbd.ttf"
_sess = None


def cutout(img):
    """Mask mo hinh (float 0..1) bang rembg isnet-anime."""
    global _sess
    from rembg import new_session, remove
    if _sess is None:
        _sess = new_session("isnet-anime")
    m = np.asarray(remove(img.convert("RGB"), session=_sess, only_mask=True)).astype(np.float32) / 255
    return np.clip((m - 0.25) / 0.5, 0, 1)          # lam mep gon hon


def font_path(name, text):
    if any(ord(c) > 127 for c in text) and name in ("bodoni", "bodoni_dam", "elephant", "impact"):
        return os.path.join(FD, VN_FALLBACK)        # font khong co dau tieng Viet
    if name in FONTS:
        return os.path.join(FD, FONTS[name])
    return name


def auto_color(img, mask):
    """Mau noi bat nhat tren mo hinh (vd toc xanh -> chu xanh). Mo hinh xam/trang -> lay mau nhan nho (no, mat)."""
    a = np.asarray(img.convert("RGB").resize((200, int(200 * img.height / img.width)))).astype(np.float32) / 255
    m = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize((a.shape[1], a.shape[0]))) > 128
    px = a[m] if m.sum() > 50 else a.reshape(-1, 3)
    mx, mn = px.max(1), px.min(1)
    sat = (mx - mn) / (mx + 1e-6)
    ok = (sat > 0.35) & (mx > 0.25)
    if ok.sum() < 20:
        return (235, 235, 235)
    hsv = np.array([colorsys.rgb_to_hsv(*p) for p in px[ok][:: max(1, ok.sum() // 3000)]])
    hist, edges = np.histogram(hsv[:, 0], bins=24, range=(0, 1), weights=hsv[:, 1] * hsv[:, 2])
    h = (edges[hist.argmax()] + edges[hist.argmax() + 1]) / 2
    r, g, b = colorsys.hsv_to_rgb(h, 0.85, 0.92)
    return (int(r * 255), int(g * 255), int(b * 255))


def _layout_line(text, fnt, x, y, track):
    """Vi tri tung chu cai (co kerning gan dung)."""
    out = []
    for i, ch in enumerate(text):
        cx = x + fnt.getlength(text[:i]) + track * i
        out.append((ch, cx, y))
    return out, fnt.getlength(text) + track * (len(text) - 1)


def _fit(path, text, target_w, lo=20, hi=2000):
    for _ in range(14):
        mid = (lo + hi) // 2
        if ImageFont.truetype(path, mid).getlength(text) > target_w:
            hi = mid
        else:
            lo = mid
    return lo


def score_layout(lay):
    """Nhieu chu dac + co chu bi mo hinh che mot phan (chieu sau) = tot; nhieu chu vien = xau."""
    it = lay["items"]
    if not it:
        return -99
    dac = sum(1 for i in it if i["kieu"] == "dac")
    vien = len(it) - dac
    sau = sum(1 for i in it if i["kieu"] == "dac" and i["ov"] > 0.04)
    return (dac - 1.6 * vien + 1.2 * min(sau, 3) - (3 if sau == 0 else 0)) / len(it)


def render(img, mask, lines, phu="", bo_cuc="cheo", mau="tu_dong", font="bodoni", outline=None, nguong=0.45, tra_lop=False):
    img = img.convert("RGB")
    if bo_cuc == "tu_dong":
        best = None
        for bc in ("cheo", "tren", "giua"):
            lay = render(img, mask, lines, phu, bc, mau, font, outline, nguong, tra_lop=True)
            sc = score_layout(lay)
            if best is None or sc > best[0]:
                best = (sc, bc, lay)
        lay = best[2]
        lay["bo_cuc"] = best[1]
        if tra_lop:
            return lay
        res = compose(img, mask, lay)
        return res, lay["mau"], sum(1 for it in lay["items"] if it["kieu"] == "vien")
    Wd, Hd = img.size
    col = auto_color(img, mask) if mau in (None, "tu_dong") else tuple(int(mau.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    outline = outline or (255, 255, 255)
    fpath = font_path(font, "".join(lines) + phu)
    ys, xs = np.nonzero(mask > 0.5)
    if len(ys):
        sx0, sx1, sy0, sy1 = xs.min(), xs.max(), ys.min(), ys.max()
    else:
        sx0, sx1, sy0, sy1 = 0, Wd, 0, Hd
    s_cy = (sy0 + sy1) / 2
    letters = []          # (ch, x, y, font)
    rot = 0
    if bo_cuc == "cheo":
        # dong 1 can trai, dong 2 can phai, so le nhau quanh giua mo hinh
        tw = Wd * (0.76 if Wd > Hd else 0.80)
        size = min(_fit(fpath, l, tw / 1.0) for l in lines)
        size = min(size, int(Hd * (0.26 if Wd > Hd else 0.16)))
        f = ImageFont.truetype(fpath, size)
        asc, desc = f.getmetrics()
        lh = asc * 0.95
        total = lh * len(lines)
        y0 = np.clip(s_cy - total / 2 - lh * 0.15, Hd * 0.06, Hd - total - Hd * 0.06)
        for i, l in enumerate(lines):
            lw = f.getlength(l)
            if len(lines) == 1:
                x = (Wd - lw) / 2
            elif i == 0:
                x = Wd * 0.06
            elif i == len(lines) - 1:
                x = Wd - lw - Wd * 0.06
            else:
                x = (Wd - lw) / 2
            row, _ = _layout_line(l, f, x, y0 + i * lh, 0)
            letters += [(c, cx, cy, f) for c, cx, cy in row]
        phu_size = max(18, int(size * 0.2))
        last_x = letters[-1][1] + f.getlength(letters[-1][0])
        phu_xy = ("phai", last_x, y0 + len(lines) * lh + size * 0.08)   # duoi dong cuoi, can phai
    elif bo_cuc == "tren":
        size = min(min(_fit(fpath, l, Wd * 0.84) for l in lines), int(Hd * 0.17))
        f = ImageFont.truetype(fpath, size)
        asc, desc = f.getmetrics()
        lh = asc * 0.95
        head_y = sy0 + (sy1 - sy0) * 0.06
        y0 = max(Hd * 0.035, head_y - lh * 0.55)
        for i, l in enumerate(lines):
            lw = f.getlength(l)
            row, _ = _layout_line(l, f, (Wd - lw) / 2, y0 + i * lh, 0)
            letters += [(c, cx, cy, f) for c, cx, cy in row]
        phu_size = max(18, int(size * 0.2))
        phu_xy = ("giua", Wd / 2, y0 + len(lines) * lh + size * 0.06)
    elif bo_cuc == "giua":
        text = " ".join(lines)
        size = min(_fit(fpath, text, Wd * 0.84), int(Hd * 0.3))
        f = ImageFont.truetype(fpath, size)
        lw = f.getlength(text)
        y = max(Hd * 0.04, sy0 + (sy1 - sy0) * 0.08)       # chu ngang tam vai/dau -> dau mo hinh che chu
        row, _ = _layout_line(text, f, (Wd - lw) / 2, y, 0)
        letters += [(c, cx, cy, f) for c, cx, cy in row]
        phu_size = max(18, int(size * 0.18))
        phu_xy = ("giua", Wd / 2, y + size * 1.0)
    else:  # doc: chu xoay 90 do chay doc ben co nhieu khoang trong hon
        text = " ".join(lines)
        size = _fit(fpath, text, Hd * 0.9)
        size = min(size, int(Wd * 0.22))
        rot = 90
        f = ImageFont.truetype(fpath, size)
        left_space, right_space = sx0, Wd - sx1
        side_left = left_space >= right_space
        lw = f.getlength(text)
        # ve tren canvas xoay roi xoay lai: toa do trong he xoay (rong = Hd, cao = Wd)
        x_r = (Hd - lw) / 2
        y_r = Wd * 0.02 if side_left else Wd - size * 1.05 - Wd * 0.02
        row, _ = _layout_line(text, f, x_r, y_r, 0)
        letters += [(c, cx, cy, f) for c, cx, cy in row]
        phu_xy = None
        phu_size = max(18, int(size * 0.2))

    cw, chh = (Hd, Wd) if rot else (Wd, Hd)

    def letter_mask(ch, x, y, f):
        L = Image.new("L", (cw, chh), 0)
        ImageDraw.Draw(L).text((x, y), ch, font=f, fill=255)
        if rot:
            L = L.rotate(rot, expand=True)       # 90 do nguoc chieu kim dong ho -> chu doc tu duoi len
        return np.asarray(L).astype(np.float32) / 255

    # --- tung chu cai: mask dac + mask vien (cat theo khung bao), quyet dinh dac/vien
    sw = max(2, int(letters[0][3].size / 45)) if letters else 2
    items = []
    for idx, (ch, x, y, f) in enumerate(letters):
        if ch == " ":
            continue
        lm = letter_mask(ch, x, y, f)
        area = lm.sum()
        if area < 1:
            continue
        ov = (lm * mask).sum() / area
        if ov > nguong:
            S = Image.new("L", (cw, chh), 0)
            ImageDraw.Draw(S).text((x, y), ch, font=f, fill=0, stroke_width=sw, stroke_fill=255)
            if rot:
                S = S.rotate(rot, expand=True)
            m, kind = np.asarray(S).astype(np.float32) / 255, "vien"
        else:
            m, kind = lm, "dac"
        ys_, xs_ = np.nonzero(m > 0.01)
        y0_, y1_, x0_, x1_ = ys_.min(), ys_.max() + 1, xs_.min(), xs_.max() + 1
        items.append({"kieu": kind, "y": int(y0_), "x": int(x0_), "m": m[y0_:y1_, x0_:x1_], "thu_tu": idx,
                      "ov": float(ov)})
    lay = {"items": items, "mau": col, "vien": outline, "phu": phu, "phu_xy": phu_xy, "phu_size": phu_size,
           "size": (Wd, Hd), "bo_cuc": bo_cuc}
    if tra_lop:
        return lay
    res = compose(img, mask, lay)
    n_out = sum(1 for it in items if it["kieu"] == "vien")
    return res, col, n_out


def _paste(canvas, it, a=1.0, dx=0, dy=0):
    """Cong mask chu cai vao canvas (H,W) tai vi tri + do lech."""
    H, W = canvas.shape
    m = it["m"] * a
    y0, x0 = it["y"] + int(round(dy)), it["x"] + int(round(dx))
    y1, x1 = y0 + m.shape[0], x0 + m.shape[1]
    sy0, sx0 = max(0, -y0), max(0, -x0)
    y0c, x0c, y1c, x1c = max(y0, 0), max(x0, 0), min(y1, H), min(x1, W)
    if y1c <= y0c or x1c <= x0c:
        return
    sub = m[sy0:sy0 + (y1c - y0c), sx0:sx0 + (x1c - x0c)]
    np.maximum(canvas[y0c:y1c, x0c:x1c], sub, out=canvas[y0c:y1c, x0c:x1c])


def phu_layer(lay, prog=1.0):
    """Mask chu phu (gian chu theo prog 0..1). Tra ve (mask, mask bong) hoac None."""
    phu, xy, size = lay["phu"], lay["phu_xy"], lay["phu_size"]
    if not phu or xy is None:
        return None
    Wd, Hd = lay["size"]
    pf = ImageFont.truetype(os.path.join(FD, "bahnschrift.ttf"), size)
    try:
        pf.set_variation_by_name("SemiBold")
    except Exception:
        pass
    trk = size * (0.05 + 0.13 * prog)
    pw = pf.getlength(phu) + trk * (len(phu) - 1)
    mode, ax, py = xy
    px = ax - pw if mode == "phai" else ax - pw / 2
    px = min(max(px, Wd * 0.03), Wd - pw - Wd * 0.03)
    sh = Image.new("L", (Wd, Hd), 0)
    d = ImageDraw.Draw(sh)
    x = px
    for c in phu:
        d.text((x, py), c, font=pf, fill=255)
        x += pf.getlength(c) + trk
    blur = np.asarray(sh.filter(ImageFilter.GaussianBlur(size * 0.12))).astype(np.float32) / 255 * 0.55
    return np.asarray(sh).astype(np.float32) / 255, blur


def compose(img, mask, lay, fill_mask=None, stroke_mask=None, phu_prog=1.0, phu_a=1.0):
    """Ghep: anh -> chu dac (sau mo hinh) -> vien chu (tren cung) -> chu phu."""
    Wd, Hd = lay["size"]
    if fill_mask is None:
        fill_mask = np.zeros((Hd, Wd), np.float32)
        stroke_mask = np.zeros((Hd, Wd), np.float32)
        for it in lay["items"]:
            _paste(fill_mask if it["kieu"] == "dac" else stroke_mask, it)
    out = np.asarray(img).astype(np.float32)
    a1 = (fill_mask * (1 - mask))[..., None]
    out = out * (1 - a1) + np.array(lay["mau"], np.float32) * a1
    a2 = stroke_mask[..., None]
    out = out * (1 - a2) + np.array(lay["vien"], np.float32) * a2
    p = phu_layer(lay, phu_prog) if phu_a > 0 else None
    if p is not None:
        txt, blur = p
        out = out * (1 - blur[..., None] * phu_a)
        out = out * (1 - txt[..., None] * phu_a) + 255 * txt[..., None] * phu_a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("anh"); ap.add_argument("chu")
    ap.add_argument("--phu", default=""); ap.add_argument("--bo_cuc", default="tu_dong")
    ap.add_argument("--mau", default="tu_dong"); ap.add_argument("--font", default="bodoni")
    ap.add_argument("--ra", default=None)
    a = ap.parse_args()
    img = ImageOps.exif_transpose(Image.open(a.anh)).convert("RGB")
    mask = cutout(img)
    lay = render(img, mask, a.chu.split("|"), a.phu, a.bo_cuc, a.mau, a.font, tra_lop=True)
    res, col = compose(img, mask, lay), lay["mau"]
    n = sum(1 for it in lay["items"] if it["kieu"] == "vien")
    a.bo_cuc = lay["bo_cuc"]
    out = a.ra or os.path.join(os.path.join(_GOC, r"ket qua"), os.path.splitext(os.path.basename(a.anh))[0][:40] + f"_CHU_{a.bo_cuc}.jpg")
    res.save(out, quality=95)
    print(f"Xong: {out}  mau chu {'#%02x%02x%02x' % col}, {n} chu cai de len mo hinh -> vien")


if __name__ == "__main__":
    main()
