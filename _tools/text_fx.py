"""Chu dong + canh ket cho video 9:16.
Moi kieu la ham(spec, t_local, dur, beats_local) -> (rgb float32 HxWx3, alpha float32 HxWx1) hoac None.

    TEXT[kieu] = (ham, mo ta)
      the_thong_so : the HUD kieu game (ten, grade, ti le...) - khung goc, thanh quet, chu go tung ky tu
      go_chu       : chu go tung ky tu co con tro (dong 1 hoac nhieu dong)
      chu_dap      : tung tu dap vao theo nhip (to, giua man hinh)
      tieu_de      : tieu de lon truot len + phu de gian chu
      ket_thuc     : canh ket - logo/ten kenh bat vao + nut FOLLOW nhap nhay
    render(spec_list, t, beats) -> ap toan bo chu len khung (goi tu clip_edit)
    sfx_events(spec_list)       -> [(giay, ten_sfx)] de clip_edit tron tieng go phim/click/hit
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
F_TECH = r"C:\Windows\Fonts\bahnschrift.ttf"      # co dau tieng Viet, dang ky thuat
F_BIG = r"C:\Windows\Fonts\impact.ttf"
F_VN_BOLD = r"C:\Windows\Fonts\seguibl.ttf"        # Segoe UI Black - co dau tieng Viet
_fonts = {}


def font(path, size, weight=None):
    k = (path, int(size), weight)
    if k not in _fonts:
        f = ImageFont.truetype(path, max(1, int(size)))
        if weight and path == F_TECH:
            try:
                f.set_variation_by_name(weight)   # Bahnschrift la font bien the: "Bold", "SemiBold"...
            except Exception:
                pass
        _fonts[k] = f
    return _fonts[k]


def _has_vn(s):
    return any(ord(ch) > 127 for ch in s)


def big_font(s):
    """Impact khong co dau tieng Viet -> doi sang Segoe UI Black khi can."""
    return F_VN_BOLD if _has_vn(s) else F_BIG


def hexcol(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def ease_out(p):
    p = min(max(p, 0), 1)
    return 1 - (1 - p) ** 3


def back_out(p, s=1.8):
    p = min(max(p, 0), 1) - 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


def _to_arr(ov):
    a = np.asarray(ov).astype(np.float32)
    return a[..., :3], a[..., 3:] / 255


def _shadow_text(d, xy, s, f, fill, sh=(0, 0, 0, 160), off=4):
    d.text((xy[0] + off, xy[1] + off), s, font=f, fill=sh)
    d.text(xy, s, font=f, fill=fill)


def _env(t, dur, tin=0.35, tout=0.3):
    """He so hien/an: 0->1 khi vao, 1->0 khi ra."""
    return min(1.0, t / tin) if t < dur - tout else max(0.0, (dur - t) / tout)


# ------------------------------------------------------------------ the thong so
def the_thong_so(sp, t, dur, beats):
    """sp: dong = ["MGEX 1/100", "STRIKE FREEDOM", "GRADE MG  |  SCALE 1/100"], vi_tri "duoi_trai"/"tren_trai"."""
    lines = sp.get("dong", [])
    if not lines:
        return None
    acc = hexcol(sp.get("mau", "#39d5ff"))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    sizes = [38, 88] + [34] * (len(lines) - 2)
    fonts = [font(big_font(l), sizes[1]) if i == 1 else font(F_TECH, sizes[min(i, len(sizes) - 1)], "SemiBold")
             for i, l in enumerate(lines)]
    widths = [d.textlength(l, font=f) for l, f in zip(lines, fonts)]
    bw = int(min(max(widths) + 90, W - 80))
    bh = int(sum(sizes[min(i, len(sizes) - 1)] * 1.32 for i in range(len(lines))) + 70)
    x0 = 50
    y0 = 150 if sp.get("vi_tri") == "tren_trai" else H - bh - 330
    out = t > dur - 0.35
    po = 0 if not out else (t - (dur - 0.35)) / 0.35
    # 1) goc khung ve ra (0 -> 0.3s)
    p = ease_out(t / 0.3) * (1 - po)
    L = int(46 * p)
    lw = 5
    for (cx, cy, sx, sy) in [(x0, y0, 1, 1), (x0 + bw, y0, -1, 1), (x0, y0 + bh, 1, -1), (x0 + bw, y0 + bh, -1, -1)]:
        d.line([(cx, cy), (cx + sx * L, cy)], fill=acc, width=lw)
        d.line([(cx, cy), (cx, cy + sy * L)], fill=acc, width=lw)
    # 2) nen mo toi quet ngang (0.1 -> 0.45s)
    pw = ease_out((t - 0.1) / 0.35) * (1 - ease_out(po * 1.3))
    if pw > 0:
        d.rectangle([x0 + 8, y0 + 8, x0 + 8 + int((bw - 16) * pw), y0 + bh - 8], fill=(8, 12, 18, 150))
        # thanh nhan mau ben trai
        d.rectangle([x0 + 8, y0 + 8, x0 + 16, y0 + 8 + int((bh - 16) * pw)], fill=acc)
    # 3) chu go tung ky tu (tu 0.3s), dong lon den sau
    y = y0 + 34
    cps = 60.0
    tt = t - 0.3
    for i, (l, f) in enumerate(zip(lines, fonts)):
        n = int(max(0, tt) * cps) if not out else len(l)
        shown = l[:n]
        tt -= len(l) / cps + 0.05
        col = acc if i == 0 else (255, 255, 255, 255) if i == 1 else (200, 215, 225, 255)
        if shown and not (out and po > 0.6 and (int(t * 30) % 2)):
            d.text((x0 + 40, y), shown, font=f, fill=col)
            if 0 < n < len(l):
                cw = d.textlength(shown, font=f)
                d.rectangle([x0 + 42 + cw, y + 6, x0 + 42 + cw + sizes[min(i, 2)] * 0.45, y + sizes[min(i, 2)]], fill=acc)
        y += int(sizes[min(i, len(sizes) - 1)] * 1.32)
    # 4) duong quet + chi so nho chay
    if pw > 0.95 and not out:
        sx = x0 + 8 + int((bw - 16) * ((t * 0.9) % 1))
        d.line([(sx, y0 + 10), (sx, y0 + bh - 10)], fill=acc[:3] + (90,), width=2)
        code = f"ID-{sum(map(ord, ''.join(lines))) % 9000 + 1000}  //  {t:05.2f}"
        d.text((x0 + 40, y0 + bh + 12), code, font=font(F_TECH, 26), fill=acc[:3] + (200,))
    return _to_arr(ov)


# ------------------------------------------------------------------ go chu
def go_chu(sp, t, dur, beats):
    txt = sp.get("noi_dung", "")
    if not txt:
        return None
    lines = txt.split("\n")
    size = sp.get("co", 64)
    f = font(F_TECH, size, "Bold")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cps = sp.get("toc_do", 22)
    n = int(t * cps)
    a = int(255 * _env(t, dur, 0.01, 0.35))
    y = int(H * sp.get("y", 0.72))
    used = 0
    for l in lines:
        k = max(0, min(len(l), n - used))
        used += len(l) + 3
        lw = d.textlength(l, font=f)
        x = (W - lw) / 2
        if k:
            _shadow_text(d, (x, y), l[:k], f, (255, 255, 255, a), (0, 0, 0, int(a * 0.7)), 3)
        if 0 < k < len(l) or (k == len(l) and l is lines[-1] and int(t * 2.5) % 2 == 0 and a > 200):
            cx = x + d.textlength(l[:k], font=f) + 6
            d.rectangle([cx, y + 8, cx + size * 0.5, y + size * 1.05], fill=(255, 255, 255, a))
        y += int(size * 1.35)
    return _to_arr(ov)


# ------------------------------------------------------------------ chu dap theo nhip
def chu_dap(sp, t, dur, beats):
    words = sp.get("noi_dung", "").split()
    if not words:
        return None
    bl = [b for b in beats if 0 <= b < dur] or [i * dur / len(words) for i in range(len(words))]
    bl = bl[:len(words)]
    k = max([i for i, b in enumerate(bl) if b <= t] or [-1])
    if k < 0:
        return None
    w = words[min(k, len(words) - 1)] if k < len(bl) - 1 or t - bl[-1] < (dur - bl[-1]) else words[-1]
    since = t - bl[min(k, len(bl) - 1)]
    s = 1.35 - 0.35 * back_out(since / 0.18)
    fpath = big_font(w)
    size = 230
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    while size > 80 and tmp.textlength(w, font=font(fpath, size)) > W * 0.86:
        size -= 10
    size = int(size * s)
    f = font(fpath, size)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    tw = d.textlength(w, font=f)
    a = int(255 * min(1, since / 0.05) * _env(t, dur, 0.01, 0.25))
    x, y = (W - tw) / 2, H * sp.get("y", 0.42) - size / 2
    acc = hexcol(sp.get("mau", "#ffffff"))
    _shadow_text(d, (x, y), w, f, acc[:3] + (a,), (0, 0, 0, int(a * 0.6)), 7)
    return _to_arr(ov)


# ------------------------------------------------------------------ tieu de
def tieu_de(sp, t, dur, beats):
    big, small = sp.get("noi_dung", ""), sp.get("phu", "")
    if not big:
        return None
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    fp = big_font(big)
    size = 330
    while size > 60 and d.textlength(big, font=font(fp, size)) > W * 0.9:
        size -= 10
    f1 = font(fp, size)
    ngay = sp.get("ngay", False)               # title card: hien du ngay khung dau
    env = _env(t, dur, 0.001 if ngay else 0.3, 0.35)
    rise = 0 if ngay else (1 - ease_out(t / 0.45)) * 90
    a = int(255 * env)
    y = H * sp.get("y", 0.5) + rise
    bw = d.textlength(big, font=f1)
    _shadow_text(d, ((W - bw) / 2, y), big, f1, (255, 255, 255, a), (0, 0, 0, int(a * 0.55)), 6)
    if small:
        sp_ = 1.0 if ngay else 0.35 + 0.65 * ease_out((t - 0.15) / 0.6)    # gian chu dan ra
        f2 = font(F_TECH, 44, "SemiBold")
        gap = int(14 * sp_)
        chars = list(small)
        widths = [d.textlength(c, font=f2) for c in chars]
        tot = sum(widths) + gap * (len(chars) - 1)
        x = (W - tot) / 2
        for c, cw in zip(chars, widths):
            d.text((x, y + size * 1.08), c, font=f2, fill=(235, 235, 235, a))
            x += cw + gap
    return _to_arr(ov)


# ------------------------------------------------------------------ ket thuc
_logo_cache = {}


def ket_thuc(sp, t, dur, beats):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    acc = hexcol(sp.get("mau", "#ff2d55"))
    cy = H * 0.44
    p = back_out(t / 0.4)
    a = int(255 * min(1, t / 0.15))
    logo = sp.get("logo")
    if logo:
        if logo not in _logo_cache:
            im = Image.open(logo).convert("RGBA")
            im.thumbnail((440, 440), Image.LANCZOS)
            _logo_cache[logo] = im
        im = _logo_cache[logo]
        s = max(0.05, p)
        li = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
        if a < 255:
            li.putalpha(Image.eval(li.getchannel("A"), lambda v: v * a // 255))
        ov.alpha_composite(li, (int(W / 2 - li.width / 2), int(cy - li.height / 2 - 120)))
        ty = cy + 160
    else:
        ty = cy - 60
    name = sp.get("kenh", "")
    if name:
        fp = F_VN_BOLD
        size = int(96 * max(0.05, p))
        f = font(fp, size)
        tw = d.textlength(name, font=f)
        _shadow_text(d, ((W - tw) / 2, ty), name, f, (255, 255, 255, a), (0, 0, 0, int(a * 0.6)), 5)
    # nut follow bat vao sau 0.25s, nhap theo nhip
    q = back_out((t - 0.25) / 0.35)
    if t > 0.25:
        pulse = 1 + 0.06 * max(0.0, math.cos((t - 0.6) * 2 * math.pi * 1.6)) if t > 0.6 else 1
        label = sp.get("chu", "FOLLOW")
        f = font(F_VN_BOLD, int(54 * q * pulse))
        tw = d.textlength(label, font=f)
        bw_, bh_ = tw + 90, 54 * q * pulse * 1.75
        bx, by = W / 2 - bw_ / 2, ty + 170
        d.rounded_rectangle([bx, by, bx + bw_, by + bh_], radius=int(bh_ / 2), fill=acc[:3] + (int(255 * min(1, q)),))
        d.text((W / 2 - tw / 2, by + bh_ * 0.14), label, font=f, fill=(255, 255, 255, 255))
    return _to_arr(ov)


TEXT = {
    "the_thong_so": (the_thong_so, "The HUD kieu game: ten, grade, ti le (chu go tung ky tu)"),
    "go_chu": (go_chu, "Chu go tung ky tu co con tro"),
    "chu_dap": (chu_dap, "Tung tu dap vao theo nhip"),
    "tieu_de": (tieu_de, "Tieu de lon truot len + phu de gian chu"),
    "ket_thuc": (ket_thuc, "Canh ket: logo / ten kenh + nut FOLLOW"),
}


def render(frame, specs, t, beats):
    """Ap cac lop chu dang hien tai len khung (uint8 RGB)."""
    out = None
    for sp in specs:
        t0, t1 = sp["tu"], sp["den"]
        if not (t0 <= t < t1):
            continue
        if sp["kieu"] == "ket_thuc":
            # lam mo + toi nen dan dan cho chu noi bat
            k = min(1.0, (t - t0) / 0.35)
            im = Image.fromarray(frame if out is None else out.astype(np.uint8))
            bl = np.asarray(im.filter(ImageFilter.GaussianBlur(18 * k))).astype(np.float32) * (1 - 0.45 * k)
            out = bl
        r = TEXT[sp["kieu"]][0](sp, t - t0, t1 - t0, [b - t0 for b in beats])
        if r is None:
            continue
        rgb, a = r
        base = frame.astype(np.float32) if out is None else out
        out = base * (1 - a) + rgb * a
    return frame if out is None else np.clip(out, 0, 255).astype(np.uint8)


def sfx_events(specs, beats=()):
    ev = []
    for sp in specs:
        t0, k = sp["tu"], sp["kieu"]
        if k == "the_thong_so":
            ev.append((t0, "click"))
            n = sum(len(l) for l in sp.get("dong", []))
            ev += [(t0 + 0.3 + i / 60.0, "go_phim") for i in range(0, n, 2)]
        elif k == "go_chu":
            n = len(sp.get("noi_dung", ""))
            ev += [(t0 + i / sp.get("toc_do", 22), "go_phim") for i in range(0, n, 2)]
        elif k == "chu_dap":
            ws = sp.get("noi_dung", "").split()
            bl = [b for b in beats if t0 <= b < sp["den"]][:len(ws)]
            ev += [(b, "hit") for b in bl]
        elif k == "ket_thuc":
            ev += [(t0, "riser_end"), (t0 + 0.25, "click")]
    return ev
