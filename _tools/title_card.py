"""Title card (khung hinh dau) co chu tieng Nhat.
    render(kieu, en, jp, phu="") -> (rgb float32 HxWx3, alpha float32 HxWx1)
Kieu:
  anh_nhat    : chu Anh to o giua + chu Nhat nho gian chu ben duoi, 2 vach mong 2 ben
  nhat_anh    : chu Nhat to (Mincho) o giua + chu Anh nho gian chu ben duoi   <- mac dinh khi co chu Nhat
  nhat_gothic : chu Nhat to (Gothic dam) + vach do + chu Anh nho
  nhat_doc    : chu Nhat to xep doc ben phai + chu Anh nho xoay doc canh ben
  nhat_khung  : chu Nhat trong khung vien trang mong + chu Anh nho ben duoi
  anh         : chi chu Anh to (kieu cu)
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FD = r"C:\Windows\Fonts"
F = {
    "impact": FD + r"\impact.ttf",
    "mincho": FD + r"\yumindb.ttf",
    "gothic": FD + r"\YuGothB.ttc",
    "bahn": FD + r"\bahnschrift.ttf",
}
DICH = {"TACTICAL MAID": "戦術メイド", "NEKO MAID": "猫メイド", "MAID": "メイド", "GUNDAM": "ガンダム"}
KIEU = ["nhat_anh", "anh_nhat", "nhat_gothic", "nhat_doc", "nhat_khung", "anh"]


def font(name, size, weight=None):
    f = ImageFont.truetype(F[name], int(size))
    if name == "bahn":
        try:
            f.set_variation_by_name(weight or "SemiBold")
        except Exception:
            pass
    return f


def _fit(name, text, max_w, start, step=4):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    s = start
    while s > 20 and d.textlength(text, font=font(name, s)) > max_w:
        s -= step
    return s


def _spaced(d, text, f, cx, y, track, fill, stroke=0, sfill=None):  # stroke=0: kieu toi gian
    widths = [d.textlength(c, font=f) for c in text]
    tot = sum(widths) + track * (len(text) - 1)
    x = cx - tot / 2
    for c, cw in zip(text, widths):
        d.text((x, y), c, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)
        x += cw + track
    return tot


def _finish(ov):
    """Them bong mo toi phia sau chu de doc ro tren moi nen."""
    a = np.asarray(ov).astype(np.float32)
    alpha = a[..., 3]
    sh = Image.fromarray(alpha.astype(np.uint8)).filter(ImageFilter.GaussianBlur(18))
    sh = np.asarray(sh).astype(np.float32) / 255 * 0.38                 # toi gian: chi mot quang toi rat mo
    al = alpha / 255
    rgb = a[..., :3] * al[..., None]
    out_a = al + sh * (1 - al)
    rgb = rgb / np.maximum(out_a[..., None], 1e-6)
    return rgb, out_a[..., None]


def chan(tai_khoan="", goc=""):
    """Dong chu nho o mep duoi (trong vien mong): @tai khoan ben trai, goc/nguon ben phai.
    Tra ve (rgb, alpha) giong render(); None neu ca 2 trong. Chu Han dung Microsoft YaHei, con lai Segoe UI (co dau tieng Viet)."""
    tai_khoan, goc = (tai_khoan or "").strip(), (goc or "").strip()
    if not tai_khoan and not goc:
        return None
    if tai_khoan and not tai_khoan.startswith("@"):
        tai_khoan = "@" + tai_khoan
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    def doan(text):                       # tach thanh cac doan: chu Han/Nhat/Han Quoc -> YaHei, con lai -> Segoe UI (co dau tieng Viet)
        out = []
        for c in text:
            han = "\u3000" <= c <= "\u9fff" or "\uac00" <= c <= "\ud7af" or "\uff00" <= c <= "\uffef"
            if out and out[-1][0] == han:
                out[-1][1] += c
            else:
                out.append([han, c])
        return out

    def rong(text, size):
        return sum(d.textlength(t, font=ImageFont.truetype(FD + ("\\msyhbd.ttc" if h else "\\segoeuib.ttf"), size)) for h, t in doan(text))

    le, y, max_w = 78, H - 118, (W - 2 * 78) * (0.48 if (tai_khoan and goc) else 1.0)
    for text, ben in ((tai_khoan, "trai"), (goc, "phai")):
        if not text:
            continue
        sz = 40
        while sz > 22 and rong(text, sz) > max_w:
            sz -= 2
        tw = rong(text, sz)
        if not (tai_khoan and goc):
            x = (W - tw) / 2                  # chi 1 dong -> canh giua
        else:
            x = le if ben == "trai" else W - le - tw
        for h, t in doan(text):
            f = ImageFont.truetype(FD + ("\\msyhbd.ttc" if h else "\\segoeuib.ttf"), sz)
            d.text((x, y + (-2 if h else 0)), t, font=f, fill=(255, 255, 255, 235))
            x += d.textlength(t, font=f)
    return _finish(ov)


WHITE = (255, 255, 255, 255)
DARK = (20, 22, 30, 220)


def render(kieu, en, jp="", phu=""):
    jp = jp or DICH.get(en.upper().strip(), "")
    if not jp and kieu != "anh":
        kieu = "anh"
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cy = int(H * 0.50)
    if kieu == "anh":
        s = _fit("impact", en, W * 0.9, 220)
        f = font("impact", s)
        tw = d.textlength(en, font=f)
        d.text(((W - tw) / 2, cy - s * 0.6), en, font=f, fill=WHITE, stroke_width=0)
        if phu:
            _spaced(d, phu, font("bahn", 44), W / 2, cy + s * 0.55, 10, WHITE)
    elif kieu == "anh_nhat":
        s = _fit("impact", en, W * 0.88, 210)
        f = font("impact", s)
        tw = d.textlength(en, font=f)
        y = cy - s * 0.7
        d.text(((W - tw) / 2, y), en, font=f, fill=WHITE, stroke_width=0)
        fj = font("gothic", 64)
        yj = y + s * 1.08
        tot = _spaced(d, jp, fj, W / 2, yj, 26, WHITE)
        ly = yj + 40
        for x0, x1 in ((W / 2 - tot / 2 - 150, W / 2 - tot / 2 - 30), (W / 2 + tot / 2 + 30, W / 2 + tot / 2 + 150)):
            d.line([(x0, ly), (x1, ly)], fill=WHITE, width=4)
    elif kieu in ("nhat_anh", "nhat_khung"):
        s = _fit("mincho", jp, W * 0.86, 250)
        f = font("mincho", s)
        tw = d.textlength(jp, font=f)
        y = cy - s * 0.75
        d.text(((W - tw) / 2, y), jp, font=f, fill=WHITE, stroke_width=0)
        fe = font("bahn", 50)
        ye = y + s * 1.22
        tot = _spaced(d, en, fe, W / 2, ye, 16, WHITE)
        if kieu == "nhat_khung":
            pad = 50
            x0, x1 = (W - tw) / 2 - pad, (W + tw) / 2 + pad
            d.rectangle([x0, y - pad * 0.6, x1, ye + 80], outline=WHITE, width=2)
            pass
        else:
            d.line([(W / 2 - tot / 2, ye - 18), (W / 2 + tot / 2, ye - 18)], fill=WHITE, width=3)
    elif kieu == "nhat_gothic":
        s = _fit("gothic", jp, W * 0.86, 240)
        f = font("gothic", s)
        tw = d.textlength(jp, font=f)
        y = cy - s * 0.8
        d.text(((W - tw) / 2, y), jp, font=f, fill=WHITE, stroke_width=0)
        bar_y = y + s * 1.2
        d.rectangle([W / 2 - 70, bar_y, W / 2 + 70, bar_y + 12], fill=(220, 30, 45, 255))
        _spaced(d, en, font("bahn", 52, "Bold"), W / 2, bar_y + 34, 14, WHITE)
    elif kieu == "nhat_doc":
        n = len(jp)
        s = int(min(230, H * 0.62 / max(n, 1)))
        f = font("mincho", s)
        x = W * 0.80 - s / 2
        y0 = H * 0.5 - n * s * 1.02 / 2
        for i, c in enumerate(jp):
            cw = d.textlength(c, font=f)
            d.text((x + (s - cw) / 2, y0 + i * s * 1.02), c, font=f, fill=WHITE)
        # chu Anh nho xoay doc sat ben trai cot chu Nhat
        fe = font("bahn", 46)
        tmp = Image.new("RGBA", (int(H * 0.7), 70), (0, 0, 0, 0))
        td = ImageDraw.Draw(tmp)
        _spaced(td, en, fe, tmp.width / 2, 6, 14, WHITE)
        rot = tmp.rotate(90, expand=True)
        ov.alpha_composite(rot, (int(x - 80), int(H / 2 - rot.height / 2)))
        d.line([(x - 20, y0), (x - 20, y0 + n * s * 1.02)], fill=(255, 255, 255, 180), width=3)
    return _finish(ov)


if __name__ == "__main__":
    import sys
    bg = np.asarray(Image.open(sys.argv[1]).convert("RGB").resize((W, H))).astype(np.float32) if len(sys.argv) > 1 \
        else np.full((H, W, 3), 200, np.float32)
    tiles = []
    for k in KIEU:
        rgb, a = render(k, "TACTICAL MAID")
        out = bg * (1 - a) + rgb * a
        t = Image.fromarray(out.astype(np.uint8)).resize((270, 480))
        ImageDraw.Draw(t).text((6, 6), k, fill=(255, 40, 40))
        tiles.append(t)
    sheet = Image.new("RGB", (270 * len(tiles), 480))
    for i, t in enumerate(tiles):
        sheet.paste(t, (i * 270, 0))
    sheet.save(sys.argv[2] if len(sys.argv) > 2 else "title_kieu.jpg")
